#!/usr/bin/env bash
# IdleDungeon Android APK 빌드 스크립트 (macOS / Linux)
#
# 필요 환경:
#   - Python 3.10+ (권장 3.11)
#   - JDK 17 (Homebrew: `brew install --cask temurin@17`)
#   - Xcode Command Line Tools 또는 Linux build-essential
#
# 첫 빌드는 Android SDK/NDK 다운로드 때문에 30~60분이 걸릴 수 있습니다.
# 이후 빌드는 약 2~5분 내에 완료됩니다.

set -euo pipefail
cd "$(dirname "$0")"

echo "[1/5] Python 가상환경 준비"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate

echo "[2/5] Kivy + Buildozer 설치"
pip install --quiet --upgrade pip
pip install --quiet kivy==2.3.1 buildozer cython==0.29.36

echo "[3/5] JDK 확인"
if [ -z "${JAVA_HOME:-}" ]; then
  if [ "$(uname)" = "Darwin" ]; then
    export JAVA_HOME="$(/usr/libexec/java_home -v 17 2>/dev/null || true)"
  fi
fi
if [ -z "${JAVA_HOME:-}" ]; then
  echo "⚠️  JAVA_HOME이 설정되지 않았습니다. JDK 17을 설치 후 다시 시도하십시오."
  echo "    macOS: brew install --cask temurin@17"
  echo "    Linux: apt install -y openjdk-17-jdk"
  exit 1
fi
echo "    JAVA_HOME = $JAVA_HOME"

echo "[4/5] APK 빌드 (debug)"
buildozer android debug

echo "[5/5] 빌드 결과"
ls -lh bin/*.apk
echo ""
echo "✅ APK 생성 완료: bin/idledungeon-1.0.0-arm64-v8a_armeabi-v7a-debug.apk"
echo "📲 연결된 안드로이드 단말에 설치: adb install -r bin/*.apk"
echo "🐞 로그 확인: adb logcat | grep -i python"
