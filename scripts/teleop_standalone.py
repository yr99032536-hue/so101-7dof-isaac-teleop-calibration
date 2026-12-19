#!/usr/bin/env python3
"""
7DOF SO-Arm 단순 텔레오퍼레이션 스크립트 (Isaac Sim + Articulation Live Control)
go2_soarm.py 없이 URDF만 로드해서 리더 암으로 직접 제어.

★ 사용자 설정 표 ★
아래 MAPPING 표에서 각 관절의 id, invert(방향), scale(배율), offset(중심보정 도)을 조정할 수 있습니다.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
import tempfile
from pathlib import Path

from isaacsim import SimulationApp

app = SimulationApp({"headless": False})

import numpy as np
from isaacsim.core.api.simulation_context import SimulationContext
from isaacsim.core.prims import Articulation
from scservo_sdk import PacketHandler, PortHandler

# ═══════════════════════════════════════════════════════════
#  ★★ 사용자 설정 표 ★★
# ═══════════════════════════════════════════════════════════

REPO_ROOT = Path(__file__).resolve().parents[1]
URDF_PATH = str(REPO_ROOT / "urdf" / "so101_7motor_shapr.urdf")
SERIAL_PORT = os.environ.get("SO101_SERIAL_PORT", "/dev/ttyACM0")
BAUDRATE = int(os.environ.get("SO101_BAUDRATE", "1000000"))
FPS = int(os.environ.get("SO101_FPS", "30"))
STATUS_PATH = Path(
    os.environ.get("SO101_STATUS_PATH") or Path(tempfile.gettempdir()) / "so101_7dof_motor_status.json"
).expanduser().resolve()

STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)

# 관절별 매핑 설정: (motor_id, joint_name, invert, scale, offset_deg)
MAPPING = [
    (1, "shoulder_pan",  True,  1.0, 0.0),    # 베이스 좌우 (방향 반전)
    (2, "shoulder_lift", False, 1.0, 56.7),   # 어깨 상하 (오프셋 +56.7도 보정으로 반응성 확보)
    (3, "elbow_flex",    False, 1.94594, -92.64610),  # raw -2.15=-96.83도, +47.61=0도, +97.37=+96.83도
    (4, "elbow_rotate",  False, 1.8, 0.0),    # 모터 ±100도를 관절 ±180도로 확장
    (5, "wrist_roll",    False, 3.2, -20.625),  # raw +6.445도=중점, 좁은 실물 이동을 3.2배로 확대
    (6, "wrist_flex",    False, 1.65591, 1.12680),  # 표시용 평균값, 실제 제어는 중점 기준 좌우 개별 배율
]
PIECEWISE_MAPPING = {
    6: {
        "center_raw_deg": -0.68,
        "negative_scale": 1.70068,
        "positive_scale": 1.61345,
    },
}
JOINT_LIMITS_DEG = {
    "elbow_flex": (-180.0, 180.0),
    "wrist_roll": (-157.21102, 162.78934),
    "wrist_flex": (-94.99984, 94.99984),
}

GRIPPER_FIXED_DEG = 50.0  # 모터 없는 그리퍼 고정 각도 (도)

# ═══════════════════════════════════════════════════════════

# ── 시리얼 모터 통신 ──
ph = PortHandler(SERIAL_PORT)
pk = PacketHandler(0)
ph.openPort()
ph.setBaudRate(BAUDRATE)

motor_ids = [m[0] for m in MAPPING]
observed_ranges = {}
print(f"[teleop] 연결 모터 ID: {motor_ids}")
for mid in motor_ids:
    try:
        pos, res, _ = pk.read2ByteTxRx(ph, mid, 56)
        status = f"pos={pos}" if res == 0 else "응답없음"
        print(f"  ID {mid}: {status}")
    except Exception:
        print(f"  ID {mid}: 읽기 실패")
    time.sleep(0.03)

def read_motors() -> dict[int, dict[str, float | int]]:
    """모터 읽어서 {id: {raw_steps, raw_deg}} 반환."""
    res_dict = {}
    for mid in motor_ids:
        try:
            pos, res, _ = pk.read2ByteTxRx(ph, mid, 56)
            if res == 0:
                deg = ((pos - 2048) / 2048.0) * 100.0
                res_dict[mid] = {"raw_steps": int(pos), "raw_deg": deg}
        except Exception:
            pass
    return res_dict


def write_status(
    readings: dict[int, dict[str, float | int]],
    mapped: dict[int, float],
    effective_scales: dict[int, float],
    effective_offsets: dict[int, float],
) -> None:
    """별도 모니터가 시리얼 포트를 점유하지 않도록 현재 값을 공유 파일에 기록."""
    motors = {}
    for mid, joint_name, invert, scale, offset in MAPPING:
        sample = readings.get(mid)
        if sample:
            raw_deg = float(sample["raw_deg"])
            bounds = observed_ranges.setdefault(mid, [raw_deg, raw_deg])
            bounds[0] = min(bounds[0], raw_deg)
            bounds[1] = max(bounds[1], raw_deg)
        else:
            bounds = [None, None]
        motors[str(mid)] = {
            "joint": joint_name,
            "connected": sample is not None,
            "raw_steps": sample["raw_steps"] if sample else None,
            "raw_deg": sample["raw_deg"] if sample else None,
            "observed_min_deg": bounds[0],
            "observed_max_deg": bounds[1],
            "invert": invert,
            "scale": effective_scales.get(mid, scale),
            "offset_deg": effective_offsets.get(mid, offset),
            "command_deg": mapped.get(mid),
        }
    payload = {"timestamp": time.time(), "motors": motors}
    status_file = tempfile.NamedTemporaryFile(
        mode="w", dir=STATUS_PATH.parent, encoding="utf-8", delete=False
    )
    temp_path = Path(status_file.name)
    try:
        with status_file:
            json.dump(payload, status_file, ensure_ascii=False)
        os.replace(temp_path, STATUS_PATH)
    finally:
        temp_path.unlink(missing_ok=True)

# ── Isaac Sim URDF 로드 & Articulation 초기화 ──
import omni.kit.commands
import omni.usd
from pxr import Gf, PhysicsSchemaTools, Sdf, Usd, UsdGeom, UsdLux, UsdPhysics

stage = omni.usd.get_context().get_stage()
_, cfg = omni.kit.commands.execute("URDFCreateImportConfig")
cfg.set_fix_base(True)
cfg.set_merge_fixed_joints(False)
cfg.set_create_physics_scene(False)
cfg.set_self_collision(False)

ok, robot_path = omni.kit.commands.execute(
    "URDFParseAndImportFile",
    urdf_path=URDF_PATH,
    import_config=cfg,
    get_articulation_root=True,
)
if not ok:
    raise RuntimeError(f"URDF import 실패: {URDF_PATH}")

root_path = robot_path.rsplit("/", 1)[0]
print(f"[sim] URDF 로드: {root_path}")

physics_scene = UsdPhysics.Scene.Define(stage, Sdf.Path("/World/physicsScene"))
physics_scene.CreateGravityDirectionAttr().Set(Gf.Vec3f(0, 0, -1))
physics_scene.CreateGravityMagnitudeAttr().Set(9.81)
PhysicsSchemaTools.addGroundPlane(
    stage, "/World/groundPlane", "Z", 4.0,
    Gf.Vec3f(0, 0, 0), Gf.Vec3f(0.5, 0.5, 0.5),
)
light = UsdLux.DistantLight.Define(stage, Sdf.Path("/World/keyLight"))
light.CreateIntensityAttr().Set(2000.0)

# PhysicsContext & Articulation 초기화
simulation = SimulationContext(physics_dt=1.0 / 60.0, rendering_dt=1.0 / 60.0)
simulation.initialize_physics()

roots = [prim for prim in stage.Traverse() if prim.HasAPI(UsdPhysics.ArticulationRootAPI)]
if not roots:
    robot_prim = stage.GetPrimAtPath(root_path)
    UsdPhysics.ArticulationRootAPI.Apply(robot_prim)
    roots = [robot_prim]

robot_articulation = Articulation(str(roots[0].GetPath()))
robot_articulation.initialize()

dof_names = list(robot_articulation.dof_names)
print(f"[sim] Articulation DOF 순서: {dof_names}")

# 초기 0도 설정
zero_targets = np.zeros(len(dof_names), dtype=np.float32)
robot_articulation.set_joint_positions(zero_targets)
robot_articulation.set_joint_position_targets(zero_targets)

simulation.play()

print()
print("═" * 60)
print("  7DOF SO-Arm 텔레오퍼레이션 라이브 시작!")
print("  실시간으로 리더 암을 움직이면 Isaac Sim 내 로봇팔이 움직입니다.")
print("═" * 60)
print()

period = 1.0 / FPS
step = 0

try:
    while app.is_running():
        t0 = time.perf_counter()

        readings = read_motors()
        mapped = {}
        effective_scales = {}
        effective_offsets = {}
        command = np.zeros(len(dof_names), dtype=np.float32)

        # MAPPING 기반 관절 각도 계산
        for mid, joint_name, invert, scale, offset in MAPPING:
            if joint_name in dof_names and mid in readings:
                idx = dof_names.index(joint_name)
                raw_deg = float(readings[mid]["raw_deg"])
                if mid in PIECEWISE_MAPPING:
                    piecewise = PIECEWISE_MAPPING[mid]
                    center = piecewise["center_raw_deg"]
                    active_scale = (
                        piecewise["negative_scale"]
                        if raw_deg < center
                        else piecewise["positive_scale"]
                    )
                    active_offset = -center * active_scale
                    deg = raw_deg * active_scale + active_offset
                    effective_scales[mid] = active_scale
                    effective_offsets[mid] = active_offset
                else:
                    deg = (-raw_deg if invert else raw_deg) * scale + offset
                    effective_scales[mid] = scale
                    effective_offsets[mid] = offset
                if joint_name in JOINT_LIMITS_DEG:
                    lower, upper = JOINT_LIMITS_DEG[joint_name]
                    deg = max(lower, min(upper, deg))
                mapped[mid] = deg
                command[idx] = math.radians(deg)

        # 그리퍼 고정 각도
        if "gripper" in dof_names:
            g_idx = dof_names.index("gripper")
            command[g_idx] = math.radians(GRIPPER_FIXED_DEG)

        # PhysX Articulation 실시간 목표 설정
        robot_articulation.set_joint_position_targets(command)
        if step % 3 == 0:
            write_status(readings, mapped, effective_scales, effective_offsets)

        step += 1
        if step % 60 == 0:
            parts = []
            for mid, joint_name, _, _, _ in MAPPING:
                if mid in mapped:
                    parts.append(f"{joint_name}={mapped[mid]:+.1f}°")
            print(f"  [{step}] {' '.join(parts)}", flush=True)

        app.update()

        elapsed = time.perf_counter() - t0
        sleep_time = period - elapsed
        if sleep_time > 0:
            time.sleep(sleep_time)

except KeyboardInterrupt:
    print("\n종료 중...")
finally:
    ph.closePort()
    app.close()
