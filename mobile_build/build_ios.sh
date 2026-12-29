#!/usr/bin/env bash
# IdleDungeon iOS IPA 빌드 스크립트 (macOS 전용)
#
# 필요 환경:
#   - macOS 13+ (Apple Silicon 권장)
#   - Xcode 15+ + Command Line Tools
#   - Python 3.11
#   - Homebrew 패키지: autoconf automake libtool pkg-config
#
# IPA 서명·App Store 배포는 Apple Developer Program 가입($99/년)이 필요합니다.
# 학술 실증·자가 단말 설치 목적이라면 무료 Apple ID로 7일짜리 임시 빌드가 가능합니다.

set -euo pipefail
cd "$(dirname "$0")"

if [ "$(uname)" != "Darwin" ]; then
  echo "❌ iOS 빌드는 macOS에서만 가능합니다."
  exit 1
fi

echo "[1/6] Homebrew 의존성 설치"
brew install autoconf automake libtool pkg-config 2>/dev/null || true

echo "[2/6] Python 가상환경 + kivy-ios"
if [ ! -d ".venv-ios" ]; then
  python3 -m venv .venv-ios
fi
source .venv-ios/bin/activate
pip install --quiet --upgrade pip
pip install --quiet kivy-ios

echo "[3/6] iOS toolchain 빌드 (Python + Kivy + 의존성)"
toolchain build python3 kivy

echo "[4/6] Xcode 프로젝트 생성"
if [ ! -d "idledungeon-ios" ]; then
  toolchain create IdleDungeon "$(pwd)"
fi

echo "[5/6] Xcode 프로젝트 열기"
open idledungeon-ios/idledungeon.xcodeproj

cat <<EOF

[6/6] Xcode 안내
  1. 'IdleDungeon' 프로젝트의 Signing & Capabilities 탭에서
     Team을 본인 Apple ID로 지정
  2. 단말을 USB로 연결
  3. 상단 디바이스 선택에서 본인 단말 선택
  4. ⌘+R (Run) 또는 ⌘+B (Build) 실행
  5. 첫 설치 시 단말에서 설정 → 일반 → VPN 및 기기 관리에서 개발자 신뢰

또는 IPA 파일로 추출하려면 Xcode > Product > Archive 후
Distribute App → Development → Export → IPA 선택.

EOF
