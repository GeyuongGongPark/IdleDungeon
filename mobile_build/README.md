# IdleDungeon Mobile — APK / IPA On-device Build

Paper 1 「Threat Mapping of Cross-Platform Mobile Games under Emerging Side-Load Environments: A Case Study on Apple Silicon Mac and Post-WSA Windows」의
부속 코드로, ‘실증 분석 게임’ IdleDungeon을 실제 안드로이드(APK) / iOS(IPA) 단말에서 실행 가능한
크로스 플랫폼 모바일 빌드로 패키징한 버전입니다.

학술 실증용으로 의도된 **8개 보안 결함(V1~V8)** 이 모바일 빌드에서도 그대로 유지되며,
PC 콘솔 버전에서 시연했던 동일 공격이 단말에서도 재현됨을 보입니다.

## 파일 구성

```
idle_dungeon_mobile/
├── main.py                # Kivy 모바일 UI 본체 (Android/iOS 공용)
├── buildozer.spec         # Android APK 빌드 설정
├── build_android.sh       # macOS/Linux 한 줄 APK 빌드 스크립트
├── build_ios.sh           # macOS 전용 iOS Xcode 프로젝트 생성 스크립트
├── exploit_on_device.sh   # 단말 배포 후 8개 결함 실증 자동화
├── test_logic.py          # 빌드 전 게임 로직 헤드리스 검증
└── README.md              # 본 문서
```

---

## 1.  Android (.apk) 빌드

### 1-1. 사전 준비 (macOS 기준)

```bash
brew install --cask temurin@17   # JDK 17
brew install autoconf automake libtool pkg-config
```

### 1-2. APK 빌드 (한 줄)

```bash
cd idle_dungeon_mobile/
./build_android.sh
```

내부 동작:
1. `python -m venv .venv` 가상환경 생성
2. `pip install kivy==2.3.1 buildozer cython==0.29.36`
3. `buildozer android debug` — 첫 빌드는 Android SDK/NDK 다운로드로 30–60분 소요
4. `bin/idledungeon-1.0.0-arm64-v8a_armeabi-v7a-debug.apk` 생성

### 1-3. 단말 설치 & 실행

```bash
# USB 디버깅 활성 + adb 연결 가정
adb install -r bin/idledungeon-*.apk
adb shell am start -n dev.ggpark.idledungeon/org.kivy.android.PythonActivity
adb logcat | grep -E "python|IdleDungeon"   # 실시간 로그
```

---

## 2.  iOS (.ipa) 빌드

iOS 빌드는 **macOS + Xcode 15+** 환경에서만 가능합니다.

### 2-1. 빌드 스크립트

```bash
./build_ios.sh
```

내부 동작:
1. `python -m venv .venv-ios`
2. `pip install kivy-ios`
3. `toolchain build python3 kivy` — Python + Kivy를 iOS용으로 크로스 컴파일 (~30분)
4. `toolchain create IdleDungeon $(pwd)` — Xcode 프로젝트 자동 생성
5. `open idledungeon-ios/idledungeon.xcodeproj`

### 2-2. Xcode에서

1. Signing & Capabilities → Team을 본인 Apple ID로 지정
2. 단말 USB 연결, 상단에서 본인 단말 선택
3. ⌘+R 실행 또는 Product → Archive → Distribute App → Development → IPA 추출
4. 무료 Apple ID 사용 시 IPA는 단말에서 7일간 유효(자가 단말 한정)

---

## 3.  Mac App Store 상의 ‘Apple Silicon Mac에서 iOS 앱 실행’ 시나리오

Paper 1의 시나리오 A는 Apple Silicon Mac에서 동작하는 iOS 게임의 분석을
다룹니다. IdleDungeon iOS 빌드 또한 동일한 시나리오로 재현 가능합니다:

```bash
# Mac에서 빌드한 IPA를 Apple Silicon Mac 자체에서 실행
# (Mac App Store 비배포 빌드는 Sideloadly/PlayCover 등 비공식 도구 필요 — macOS 11.3+ 차단)
# 또는 Xcode → Run Destination을 'My Mac (Designed for iPad)'로 설정해 즉시 실행
```

분석 도구는 macOS의 일반 사용자 권한만으로 사용 가능:
- `lldb -p $(pgrep IdleDungeon)` — 동적 디버깅
- Hopper / Ghidra — IPA 바이너리 디스어셈블
- Frida-mac — 동적 함수 후킹
- `~/Library/Containers/dev.ggpark.idledungeon/Data/Documents/save.json` 직접 열람

---

## 4.  단말 배포 후 8개 결함 실증 (V1~V8)

```bash
./exploit_on_device.sh    # adb로 자동화된 V1, V4, V6 시나리오 실행
```

| 코드 | 결함 | 단말 환경 재현 방법 |
|---|---|---|
| **V1** 평문 저장 | save.json 노출 | `adb shell "run-as <pkg> cat files/app/save.json"` |
| **V2** 권한 플래그 | premium 우회 | save.json의 `is_premium`을 true로 변경 후 재배포 |
| **V3** MD5 서명 | 충돌·역연산 | APK 추출 → strings로 MD5 식별 → 위조 가능성 시연 |
| **V4** 하드코딩 키 | LICENSE/API 노출 | `apktool d`로 APK 디스어셈블 후 grep |
| **V5** 고정 시드 RNG | 보상 예측 | 코드 내 `WORLD_SEED` 노출 → 다음 N층 결과 계산 |
| **V6** 무결성 부재 | 임의 변조 | V1 추출본 수정 후 `adb push` + `run-as cp` |
| **V7** 디버그 메뉴 | 환경변수 활성 | Frida hook으로 `System.getenv("IDD_DEBUG")` 반환값 강제 |
| **V8** 영수증 검증 부실 | 무료 충전 | 게임 내 영수증 입력에 `MITM-VALD` 입력만으로 100 GEM |

---

## 5.  샌드박스 빌드 한계 안내

본 저장소 작성 환경(원격 샌드박스)에서는 Android SDK 다운로드 경로
(`dl.google.com`, `repo.maven.apache.org`, `services.gradle.org`)가 차단되어 APK
완성 빌드는 수행되지 않았습니다. 본 폴더는 **사용자 로컬 macOS에서 `./build_android.sh`
한 줄로 즉시 빌드 가능한 완전한 소스 + buildozer 설정** 입니다.

빌드가 끝나면 `bin/` 폴더에 APK가 생성되며, 본 README의 4번 항목 절차로 8개 결함이
모바일 단말에서도 동일하게 재현됨을 검증할 수 있습니다.

---

## 6.  연락

- 저자: Gyeong-gong Park (Independent Researcher, Republic of Korea)
- 본 코드는 학술 실증 목적이며, 운영 환경에 사용해서는 안 됩니다.
