# IdleDungeon — Supplementary Code for Paper 1

본 저장소는 Paper 1 「Threat Mapping of Cross-Platform Mobile Games under Emerging Side-Load Environments: A Case Study on Apple Silicon Mac and Post-WSA Windows」의 부속 코드입니다. 크로스 플랫폼 모바일 게임 보안 분석을 위한 IdleDungeon 콘솔·모바일 빌드, 실증 스크립트, 벤치마크(v2.0), 멀티에이전트 시뮬레이터를 포함합니다.

## 폴더 구조 (한눈에 보기)

```
IdleDungeon (Paper 1 supplementary code)/
├── README.md                      ← 본 문서 (전체 안내)
├── LICENSE                        ← MIT License
├── idle_dungeon.py                ← ⭐ 콘솔 버전 (v0.9.0, 275 LOC)
├── exploit_all.py                 ← ⭐ 8개 결함(V1~V8) 실증 공격 스크립트
├── exploit_output.txt             ← 공격 스크립트 실행 결과 로그
├── run_normal_session.py          ← 정상 사용자 세션 시뮬레이션
│
├── mobile_build/                  ← 📱 Android APK / iOS IPA 빌드 (v1.0.0)
│   ├── main.py                    ← Kivy 터치 UI 본체 (414 LOC)
│   ├── buildozer.spec             ← Android APK 빌드 설정
│   ├── build_android.sh           ← ./build_android.sh — APK 빌드 (Mac/Linux)
│   ├── build_ios.sh               ← ./build_ios.sh — Xcode 프로젝트 생성 (Mac)
│   ├── exploit_on_device.sh       ← adb/apktool/Frida로 단말 실증
│   ├── test_logic.py              ← 빌드 전 로직 헤드리스 검증
│   └── README.md                  ← 모바일 빌드 상세 안내
│
├── bench_v2/                      ← 🧪 IdleDungeon-Bench v2.0 (30개 변형 — 계획/스텁 단계)
│   ├── manifest.json              ← 30개 변형의 라벨링 매니페스트
│   ├── generate.py                ← patch 적용 → variants/ 생성
│   └── variants/                  ← 30개 변형 스텁 파일
│       ├── V01-M1-KeychainMisuse.py
│       ├── V02-M1-PermissionOverRequest.py
│       ├── ... (M1~M10 총 30개)
│       └── V30-M10-HiddenAdminEndpoint.py
│
└── simulator/                     ← 🤖 IdleDungeon-Sim (멀티에이전트)
    ├── sim.py                     ← ⭐ 실제 동작하는 시뮬레이터 본체
    ├── results.json               ← 소규모(N=40, M=25) 실측 결과
    └── results_medium.json        ← 중규모(N=80, M=50) 실측 결과
```

## 각 코드의 용도와 실행 방법

### 1. 콘솔 버전 (idle_dungeon.py)

데스크톱에서 즉시 실행 가능한 텍스트 UI 버전입니다.

```bash
python3 idle_dungeon.py
```

실행하면 `save.json`이 같은 폴더에 생성되고, 자동 전투·상점·젬 충전·디버그 메뉴를 선택할 수 있습니다. 이 파일 상단 주석 블록에 8개 결함(V1~V8)이 명시되어 있습니다.

### 2. 8개 결함 실증 (exploit_all.py)

8개 의도된 결함을 한 번에 실증합니다.

```bash
python3 exploit_all.py > exploit_output.txt
```

생성되는 로그에서 V1(평문 저장), V2(premium 플래그 우회), V3(MD5 서명 재생성), V4(하드코딩 키 grep), V5(RNG 예측), V6(파일 변조), V7(디버그 메뉴), V8(영수증 'VALD' 매칭 우회)이 모두 재현되는 것을 확인할 수 있습니다.

### 3. 모바일 빌드 (mobile_build/)

실제 안드로이드/iOS 단말에서 테스트 가능한 버전입니다.

```bash
cd mobile_build/
./build_android.sh   # Mac 또는 Linux에서 APK 빌드 (첫 빌드 30~60분)
./build_ios.sh       # macOS 전용: Xcode 프로젝트 생성
```

빌드 완료 후 `bin/*.apk`를 단말에 설치하고, `./exploit_on_device.sh`로 단말 내 결함 실증을 자동화할 수 있습니다.

### 4. 벤치마크 v2.0 (bench_v2/) — 계획/스텁 단계

OWASP Mobile Top 10 (M1~M10)을 목표로 라벨링한 30개 변형의 매니페스트와 생성기입니다. **현재 `variants/`의 V01~V30은 플레이스홀더 스텁(placeholder stubs)이며 개발 중(planned / under development)입니다.** 공통 기준이 되는 `baseline.py`(및 `variants/V00_baseline.py`)는 아직 포함되어 있지 않고, Python 콘솔 소스·Android APK·iOS IPA 형식의 완성된 변형 빌드도 아직 제공되지 않습니다.

```bash
cd bench_v2/
python3 generate.py --all           # 모든 30개 변형 스텁 재생성
python3 generate.py --owasp M8      # M8 카테고리만 필터링
cat manifest.json                   # 변형별 라벨 확인
ls variants/                        # 30개 변형 스텁 파일
```

각 변형은 (i) OWASP 카테고리, (ii) 심각도(low/medium/high), (iii) 플랫폼 태그(Android/iOS/Cross), (iv) Side Load 증폭 여부, (v) 예상 탐지 난이도의 다섯 필드로 라벨링되어 있습니다.

### 5. 멀티에이전트 시뮬레이터 (simulator/)

실제로 돌릴 수 있는 봇 탐지 벤치마킹 프레임워크입니다.

```bash
cd simulator/
python3 sim.py --N 80 --M 50 --duration 240 --out results.json
```

실행 후 D1(통계 규칙), D2(로지스틱 회귀), D3(바이그램 시퀀스) 세 탐지기의 정밀도·재현율·F1이 L0 naive, L1 moderate, L2 aggressive 세 봇 수준에서 출력됩니다. 예시 결과는 `results.json`(N=40, M=25)과 `results_medium.json`(N=80, M=50)에 있습니다.

## 라이선스

전체 코드는 MIT License로 배포됩니다(`LICENSE` 파일 참고). 의도된 결함을 포함하고 있으므로 운영 환경에서 사용해서는 안 됩니다.

## 저자

Gyeong-gong Park · Independent Researcher, Republic of Korea
