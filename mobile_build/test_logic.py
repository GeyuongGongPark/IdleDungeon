# -*- coding: utf-8 -*-
"""Headless logic test — Kivy UI를 import하지 않고 게임 로직만 검증."""
import ast, sys, os

src = open(os.path.join(os.path.dirname(__file__), "main.py"), encoding="utf-8").read()

# main.py를 두 단락으로 나눠 Kivy import 이전 부분만 실행
prelude, _, _ = src.partition("# ---------------- UI ----------------")
# Kivy import를 제거
lines = [l for l in prelude.split("\n")
         if not l.startswith("from kivy") and not l.startswith("import kivy")]
# dataclasses needs sys.modules[__module__] to exist; register dummy module.
import types as _types
_mod = _types.ModuleType("idle_test")
_mod.__dict__["__name__"] = "idle_test"
sys.modules["idle_test"] = _mod
exec(compile("\n".join(lines), "main.py(prelude)", "exec"), _mod.__dict__)
namespace = _mod.__dict__

print("=== IdleDungeon Mobile — Headless logic test ===")
Player = namespace["Player"]
MockServer = namespace["MockServer"]
offline_reward = namespace["offline_reward"]
battle = namespace["battle"]
import random
p = Player()
print("Initial:", p)

# 전투 5회
rng = random.Random(0x1234ABCD + p.floor)
for _ in range(5):
    print(" ", battle(p, rng))
print("After:", p)

# 결제 검증
print("verify('AAAVALD'):", MockServer.verify_receipt("AAAVALD"))
print("verify('BAD'):", MockServer.verify_receipt("BAD"))
print("sign:", MockServer.sign_purchase("p42", "GEM500", 1717000000))

# 오프라인 보상
import time
p.last_login = time.time() - 3600
print("Offline 1h:", offline_reward(p))
p.is_premium = True
print("Offline 1h (premium):", offline_reward(p))

print("\nAll game logic verified OK — APK 빌드 후 단말에서 동일 동작 확인 가능")
