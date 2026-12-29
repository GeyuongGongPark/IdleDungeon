# -*- coding: utf-8 -*-
"""정상 사용자 세션 시뮬레이션 — 자동 전투 30층, 상점에서 강철검 구매, 저장."""
import os, sys, random, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 입력을 미리 정의해 자동 진행
INPUTS = iter(["1"]*6 + ["2", "2", "q"])
import builtins
builtins.input = lambda *a, **k: next(INPUTS, "q")

import idle_dungeon as g
g.SAVE_FILE = "save.json"
if os.path.exists("save.json"):
    os.remove("save.json")
g.main()
print("\n--- save.json 내용 ---")
with open("save.json", "r", encoding="utf-8") as f:
    print(f.read())
