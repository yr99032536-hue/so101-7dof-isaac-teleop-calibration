#!/usr/bin/env python3
"""텔레오퍼레이션 프로세스가 공유한 모터 각도를 별도 터미널에 표시한다."""

from pathlib import Path

import json
import os
import time
import tempfile

STATUS_PATH = Path(
    os.environ.get("SO101_STATUS_PATH") or Path(tempfile.gettempdir()) / "so101_7dof_motor_status.json"
).expanduser().resolve()
REFRESH_SECONDS = 0.2
observed_ranges = {}
DISPLAY_ORDER = [(1, "1"), (2, "2"), (3, "3"), (4, "4"), (5, "6"), (6, "5")]


def fmt(value, pattern):
    return "   ---" if value is None else format(value, pattern)


while True:
    os.system("clear")
    print("SO-ARM 실시간 모터 각도 (Ctrl+C: 모니터만 종료)")
    print("시리얼 포트는 Isaac Sim 텔레오퍼레이션 프로세스만 사용합니다.\n")

    try:
        with open(STATUS_PATH, encoding="utf-8") as status_file:
            status = json.load(status_file)
        age = time.time() - status["timestamp"]
        state = "정상" if age < 1.0 else f"갱신 중단 ({age:.1f}초 전)"
        print(f"상태: {state}\n")
        print(" 관절#  Servo ID  관절             raw값    raw각도     관측 최소~최대       반전  배율   offset   최종명령")
        print("─────  ────────  ───────────────  ──────  ───────  ───────────────────  ────  ────  ───────  ────────")
        for joint_number, motor_id in DISPLAY_ORDER:
            motor = status["motors"][motor_id]
            raw_steps = motor["raw_steps"]
            raw_deg = motor["raw_deg"]
            if raw_deg is not None:
                saved_min = motor.get("observed_min_deg", raw_deg)
                saved_max = motor.get("observed_max_deg", raw_deg)
                bounds = observed_ranges.setdefault(motor_id, [saved_min, saved_max])
                bounds[0] = min(bounds[0], saved_min, raw_deg)
                bounds[1] = max(bounds[1], saved_max, raw_deg)
            else:
                bounds = [None, None]
            command_deg = motor["command_deg"]
            offset = motor["offset_deg"]
            connected = "" if motor["connected"] else " [응답없음]"
            print(
                f"  {joint_number:>2}       {int(motor_id):>2}    {motor['joint']:<15}  "
                f"{fmt(raw_steps, '6d')}  {fmt(raw_deg, '+7.2f')}  "
                f"{fmt(bounds[0], '+7.2f')}~{fmt(bounds[1], '+7.2f')}  "
                f"{'YES' if motor['invert'] else ' NO':>4}  {motor['scale']:>4.2f}  "
                f"{offset:>+7.2f}  {fmt(command_deg, '+8.2f')}{connected}"
            )
        print("\n관절#: 팔의 관절 순서 | Servo ID: 실제 통신 ID")
        print("5번 관절 wrist_flex는 Servo ID 6, 6번 관절 wrist_roll은 Servo ID 5입니다.")
    except FileNotFoundError:
        print("상태 파일 대기 중: Isaac Sim 텔레오퍼레이션이 아직 시작되지 않았습니다.")
    except (json.JSONDecodeError, KeyError, OSError) as error:
        print(f"상태 읽기 실패: {error}")

    try:
        time.sleep(REFRESH_SECONDS)
    except KeyboardInterrupt:
        break
