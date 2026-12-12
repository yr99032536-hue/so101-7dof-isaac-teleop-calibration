# SO-101 7DOF Isaac Sim 텔레오퍼레이션 각도 보정

실물 SO-101 리더 암의 Feetech STS3215 위치를 읽어 Isaac Sim의 7DOF SO-101 URDF에 실시간으로 전달하는 예제입니다. 실물 그리퍼 모터는 현재 제외되어 있으며 시뮬레이션 그리퍼는 고정 각도로 유지됩니다.

## 데모

![SO-101 7DOF Isaac Sim 텔레오퍼레이션 및 각도 보정 데모](media/teleoperation-calibration-demo.gif)

위 미리보기는 GitHub README에서 바로 재생되는 40초 GIF입니다. 원본 WebM 영상도 `media/teleoperation-calibration-demo.webm`에 함께 포함되어 있습니다.

## 포함 파일

- `scripts/teleop_standalone.py`: Feetech 모터 위치 읽기, 각도 매핑, Isaac Sim Articulation 제어
- `scripts/monitor_motor_angles.py`: raw 각도, 관측 범위, 배율, 오프셋, 최종 명령의 실시간 터미널 표시
- `scripts/run_teleop.sh`: Isaac Sim 텔레오퍼레이션 실행
- `scripts/run_monitor.sh`: 별도 각도 모니터 실행
- `urdf/so101_7motor_shapr.urdf`: 현재 사용한 7DOF URDF
- `urdf/meshes/`: URDF가 참조하는 시각·충돌 메시
- `media/teleoperation-calibration-demo.gif`: GitHub README에서 바로 재생되는 데모
- `media/teleoperation-calibration-demo.webm`: 원본 화질 동작 영상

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

`wrist_flex`는 중점 기준 원본 좌우 폭이 다르므로 구간별 배율을 사용합니다.

- raw `-56.54°` → 명령 `-95°`
- raw `-0.68°` → 명령 `0°`
- raw `+58.20°` → 명령 `+95°`
- 음수 방향 scale: `1.70068`
- 양수 방향 scale: `1.61345`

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

라이브 상태는 기본적으로 `/tmp/so101_7dof_motor_status.json`에 저장됩니다. 모니터에는 관절 순서와 실제 Servo ID가 따로 표시됩니다.

## 주의 사항

- 별도 프로그램에서 같은 시리얼 포트를 동시에 열지 마십시오. 모니터는 시리얼 포트를 열지 않고 공유 JSON만 읽습니다.
- 처음 실행할 때는 로봇을 충돌 없는 자세에 놓고 저속으로 각 관절 방향을 확인하십시오.
- 이 저장소의 보정값은 현재 테스트한 개별 리더 암 기준입니다. 다른 암은 raw 최소·중점·최대값을 다시 측정해야 합니다.
