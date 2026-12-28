<h1 align="center">SO-101 리더 암의 각도 보정</h1>
<p align="center"><strong>Feetech STS3215 · Isaac Sim 5.1 · 7 DOF</strong></p>

실물 리더 암의 모터 6개에서 위치를 읽어 시뮬레이션 관절 6개에 전달합니다. 일곱 번째 관절인 그리퍼는 50°로 고정합니다. 손목은 중점 양쪽의 실제 이동 범위가 달라 방향별로 다른 배율을 적용합니다.

![손목 굽힘의 세 기준점과 구간별 배율. 측정값 −0.68도를 목표 각도 0도로 변환합니다.](docs/figures/overview.svg)

[동작 영상](#데모) · [서보 ID와 보정값](#현재-하드웨어-매핑) · [실행](#실행) · [보정 방법](#각도-보정-방법)

## 데모

[![리더 암의 실시간 모터 값에 따라 자세를 바꾸는 Isaac Sim 속 SO-101](docs/media/so101-teleoperation.webp)](https://www.youtube.com/watch?v=55e3oxdlEeM)

**[YouTube에서 보기 · 40초](https://www.youtube.com/watch?v=55e3oxdlEeM)** · [MP4 내려받기](https://github.com/yr99032536-hue/so101-7dof-isaac-teleop-calibration/raw/refs/heads/main/docs/media/so101-teleoperation.mp4) · [원본 WebM](media/teleoperation-calibration-demo.webm) · [기존 GIF](media/teleoperation-calibration-demo.gif)

왼쪽은 시뮬레이션 관절의 움직임입니다. 오른쪽 표의 `raw각도`는 리더 암의 측정값이고 `최종명령`은 보정 후 시뮬레이터에 전달한 각도입니다. 영상은 촬영 당시 설정을 사용했습니다. 현재 보정값은 [하드웨어 매핑](#현재-하드웨어-매핑)에서 확인할 수 있습니다.

## 서보 입력과 관절 명령

[텔레오퍼레이션 프로세스](scripts/teleop_standalone.py)가 시리얼 포트를 열고 위치를 읽습니다. 각도를 보정해 [URDF의 관절](urdf/so101_7motor_shapr.urdf)에 전달한 뒤 측정값과 최종 명령을 JSON에 기록합니다. [모니터](scripts/monitor_motor_angles.py)는 이 JSON에서 각도를 읽습니다. 시리얼 포트는 텔레오퍼레이션 프로세스가 전용으로 사용합니다.

손목의 굽힘과 회전은 **관절 번호와 서보 ID가 서로 반대**입니다. 5번 관절의 굽힘은 ID 6, 6번 관절의 회전은 ID 5에 연결됩니다.

## 현재 하드웨어 매핑

`관절#`은 팔에서의 관절 순서이고 `Servo ID`는 Feetech 버스 통신 ID입니다.

| 관절# | 관절 | Servo ID | 보정 |
|---:|---|---:|---|
| 1 | `shoulder_pan` | 1 | 방향 반전, scale `1.0`, offset `0°` |
| 2 | `shoulder_lift` | 2 | scale `1.0`, offset `+56.7°` |
| 3 | `elbow_flex` | 3 | scale `1.94594`, offset `-92.64610°` |
| 4 | `elbow_rotate` | 4 | scale `1.8`, offset `0°` |
| 5 | `wrist_flex` | 6 | raw `-56.54 / -0.68 / +58.20°` → `-95 / 0 / +95°` |
| 6 | `wrist_roll` | 5 | scale `3.2`, offset `-20.625°` |
| 7 | `gripper` | 없음 | 시뮬레이션 `50°` 고정 |

손목 굽힘(`wrist_flex`)은 측정값에서 중점 −0.68°를 먼저 뺍니다. 그 차이가 음수이면 1.70068을, 양수이면 1.61345를 곱합니다.

## 요구 사항

- Linux와 GUI가 동작하는 Isaac Sim 5.1 Python 환경
- Python 패키지: `numpy`, `scservo_sdk`
- Feetech STS3215 버스, 기본 포트 `/dev/ttyACM0`
- 기본 baudrate `1,000,000`

Isaac Sim Python 환경을 활성화하고 필요한 패키지를 설치합니다. 별도 실행 파일을 쓰는 경우 `export ISAAC_PYTHON="/path/to/isaac/python.sh"`로 지정하세요.

```bash
"${ISAAC_PYTHON:-python}" -m pip install scservo-sdk numpy
```

## 실행

첫 번째 터미널에서 텔레오퍼레이션을 실행합니다.

```bash
./scripts/run_teleop.sh
```

두 번째 터미널에서 라이브 모니터를 실행합니다.

```bash
./scripts/run_monitor.sh
```

실행기는 `ISAAC_PYTHON`, `ISAAC_ENV/bin/python`, 활성화된 가상환경, `~/miniconda3/envs/isaacsim-5.1/bin/python`, `python3` 순으로 선택합니다. 현재 셸에서 한 번만 지정하려면 다음처럼 실행합니다.

```bash
ISAAC_PYTHON=/path/to/isaac/python ./scripts/run_teleop.sh
```

시리얼 포트 등도 환경변수로 바꿀 수 있습니다.

```bash
SO101_SERIAL_PORT=/dev/ttyUSB0 \
SO101_BAUDRATE=1000000 \
SO101_FPS=30 \
./scripts/run_teleop.sh
```

## 각도 보정 방법

모터마다 다음 세 자세의 `raw각도`를 기록합니다.

1. 물리적 최소 자세
2. 시뮬레이션 `0°`에 대응할 중점
3. 물리적 최대 자세

방향이 반대면 `MAPPING`의 `invert`를 변경합니다. 좌우 범위가 대칭이면 `scale`과 `offset`으로 선형 보정하고, 비대칭이면 `PIECEWISE_MAPPING`처럼 중점 양쪽에 다른 배율을 적용합니다.

라이브 상태는 시스템 임시 폴더의 `so101_7dof_motor_status.json`에 저장됩니다. 별도 위치를 쓰려면 두 터미널에서 `SO101_STATUS_PATH`를 같은 절대 경로로 설정하세요. 상위 폴더는 자동 생성됩니다. 모니터에는 관절 순서와 실제 Servo ID가 따로 표시됩니다.

## 주의 사항

- 시리얼 포트는 텔레오퍼레이션 프로세스 하나에서만 사용하십시오.
- 처음 실행할 때는 로봇을 충돌 없는 자세에 놓고 저속으로 각 관절 방향을 확인하십시오.
- 이 저장소의 보정값은 현재 테스트한 개별 리더 암 기준입니다. 다른 암은 raw 최소·중점·최대값을 다시 측정해야 합니다.
