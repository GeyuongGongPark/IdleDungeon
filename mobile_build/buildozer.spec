[app]
# Application title (사용자에게 표시)
title = IdleDungeon

# Package identifiers
package.name = idledungeon
package.domain = dev.ggpark

# Source code
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf
source.exclude_dirs = tests, bin, .buildozer, __pycache__
source.include_patterns = assets/*

version = 1.0.0

# Python and Kivy version pin
requirements = python3,kivy==2.3.1

# Window orientation — phone portrait
orientation = portrait
fullscreen = 0

# Android-specific
android.api = 33
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = True

# 학술 실증 목적의 결함 V1(평문 저장)을 노출하기 위해 외부 저장 권한은 요구하지 않는다.
# save.json은 app-private 디렉터리(/data/data/<pkg>/files)에 저장된다.
android.permissions = INTERNET

# Logcat 필터 (디버깅용)
android.logcat_filters = *:S python:D

# 디버그 키스토어는 buildozer가 자동 생성하므로 별도 설정 불필요

# Icon / presplash — 기본 Kivy 로고 사용. 별도 아이콘 필요 시 assets/icon.png 추가
# icon.filename = %(source.dir)s/assets/icon.png
# presplash.filename = %(source.dir)s/assets/presplash.png

[buildozer]
log_level = 2
warn_on_root = 1
