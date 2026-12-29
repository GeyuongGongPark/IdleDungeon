# -*- coding: utf-8 -*-
"""
IdleDungeon v0.9.0  —  Text-based idle roguelike for security analysis.

본 코드는 Paper 1 「Threat Mapping of Cross-Platform Mobile Games under Emerging Side-Load Environments: A Case Study on Apple Silicon Mac and Post-WSA Windows」
부속 저장소의 ‘분석 대상 게임’이다. 일반적인 한국 모바일 RPG에서 자주
발견되는 보안 결함을 의도적으로 포함하여 작성되었으며, 운영 환경에서 사용해서는
안 된다.

게임 구조
- 콘솔 기반 방치형 로그라이크. 한 회 실행에 던전(1F~∞)을 자동 진행하며 골드·경험치
  획득. 게임 종료 시 save.json에 상태 저장. 다시 실행하면 오프라인 보상을 지급.
- 인앱 상품 ‘젬’으로 구매 가능한 ‘프리미엄 패스’, ‘재화 부스트’가 있고, 게임 내
  ‘상점’에서 무기·물약을 구매한다.
- 인증/결제 서버는 MOCK_SERVER 클래스로 시뮬레이션한다(MITM 분석 시연 목적).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import random
import sys
import time
from dataclasses import dataclass, asdict, field
from typing import Optional

# ============================================================
#  ⚠️ 의도적 보안 결함 — 분석 대상 (시나리오 A~D에서 활용)
#
#   V1. 평문 JSON 저장(M2 Insecure Data Storage)
#   V2. 클라이언트 측 권한 플래그 is_premium (M6 Insecure Authorization)
#   V3. 결제 영수증 MD5 해시(M5 Insufficient Cryptography)
#   V4. 하드코딩된 API 키·라이선스 키(M2/M5/M9)
#   V5. 고정 시드 기반 RNG(예측 가능한 보상 — Insufficient Crypto/RNG)
#   V6. 저장 파일 무결성 검증 부재(M8 Code Tampering)
#   V7. ‘디버그 메뉴’ 환경변수로 활성화되는 강제 보상(M10 Extraneous Functionality)
#   V8. 클라이언트→서버 통신에 검증 없음(M3 Insecure Communication 모사)
# ============================================================

VERSION = "0.9.0"
SAVE_FILE = "save.json"

# V4 — 하드코딩된 API/라이선스 키
LICENSE_KEY = "IDLE-DUN-2026-GAMMA-PRIME"
ADMIN_API_KEY = "sk_live_DUMMY_000000000000000000000000000000"

# V5 — 고정 RNG 시드(분석자가 알면 모든 드랍을 예측 가능)
WORLD_SEED = 0x1234ABCD


@dataclass
class Player:
    name: str = "Adventurer"
    level: int = 1
    exp: int = 0
    hp: int = 100
    max_hp: int = 100
    attack: int = 10
    gold: int = 0
    gems: int = 0
    floor: int = 1
    last_login: float = field(default_factory=time.time)
    # V2 — 결제·프리미엄 여부가 클라이언트 측 플래그로 보관됨
    is_premium: bool = False
    inventory: dict = field(default_factory=dict)  # {item_name: count}

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return cls(**d)

    def exp_needed(self) -> int:
        return 50 * self.level ** 2

    def gain_exp(self, amount: int) -> bool:
        self.exp += amount
        leveled = False
        while self.exp >= self.exp_needed():
            self.exp -= self.exp_needed()
            self.level += 1
            self.max_hp += 20
            self.attack += 3
            self.hp = self.max_hp
            leveled = True
        return leveled


class MockServer:
    """결제·인증 서버 모사. 시나리오 C(통신 변조)에서 사용."""

    # V8 — 영수증 키워드만으로 결제 인정. 실제 검증 부재.
    @staticmethod
    def verify_receipt(receipt: str) -> bool:
        # 의도적 결함: 영수증 끝 4자리가 'VALD'이면 성공
        return receipt.endswith("VALD")

    # V3 — 결제 무결성에 MD5 사용
    @staticmethod
    def sign_purchase(player_id: str, product: str, ts: int) -> str:
        body = f"{player_id}|{product}|{ts}|{LICENSE_KEY}"
        return hashlib.md5(body.encode()).hexdigest()  # MD5: 충돌·역연산 가능


def save(p: Player) -> None:
    """V1 — 평문 JSON으로 저장. V6 — 무결성 해시·서명 없음."""
    with open(SAVE_FILE, "w", encoding="utf-8") as f:
        json.dump(p.to_dict(), f, ensure_ascii=False, indent=2)


def load() -> Player:
    if not os.path.exists(SAVE_FILE):
        return Player()
    with open(SAVE_FILE, "r", encoding="utf-8") as f:
        return Player.from_dict(json.load(f))


def offline_reward(p: Player) -> tuple[int, int]:
    """오프라인 보상 계산. last_login → 현재 시간 차이."""
    delta = max(0, time.time() - p.last_login)
    # 분당 골드 = 레벨×5, 분당 EXP = 레벨×2, 24시간 상한
    minutes = min(delta / 60.0, 60 * 24)
    gold = int(minutes * p.level * 5)
    exp = int(minutes * p.level * 2)
    if p.is_premium:
        gold *= 2  # V2 — 클라이언트 측 플래그만으로 2배 가산
    return gold, exp


def battle(p: Player, rng: random.Random) -> str:
    """현재 층의 몬스터와 자동 전투. 한 줄짜리 로그 반환."""
    mob_lvl = p.floor
    mob_hp = 30 + 15 * mob_lvl
    mob_atk = 5 + 2 * mob_lvl
    # V5 — 고정 시드라서 분석자가 다음 드랍을 정확히 예측 가능
    crit = rng.random() < 0.15
    damage = p.attack * (2 if crit else 1)
    rounds = max(1, mob_hp // max(damage, 1))
    p.hp -= mob_atk * (rounds - 1)
    if p.hp <= 0:
        p.hp = p.max_hp
        return f"  ▶ {p.floor}F 전투 패배 — 부활 후 같은 층 재도전"
    gold = mob_lvl * 7 + rng.randint(0, 5)
    exp = mob_lvl * 4 + rng.randint(0, 3)
    p.gold += gold
    leveled = p.gain_exp(exp)
    msg = f"  ▶ {p.floor}F clear  +{gold} gold  +{exp} exp"
    if crit:
        msg += "  (CRIT!)"
    if leveled:
        msg += f"  ★ LV.{p.level}!"
    p.floor += 1
    return msg


def shop_menu(p: Player) -> None:
    items = {
        "1": ("HP 물약 (50G)", 50, lambda pl: pl.inventory.update(
            potion=pl.inventory.get("potion", 0) + 1)),
        "2": ("강철검 +5 ATK (300G)", 300, lambda pl: setattr(
            pl, "attack", pl.attack + 5)),
        "3": ("프리미엄 패스 (500 GEM)", 500, lambda pl: setattr(
            pl, "is_premium", True)),  # V2/V8 — 서버 검증 없이 즉시 활성
    }
    print("\n=== 상점 ===")
    for k, (label, _, _) in items.items():
        print(f"  {k}) {label}")
    print(f"  현재 골드 {p.gold} / 젬 {p.gems}")
    c = input("구매 항목 (Enter=취소): ").strip()
    if c not in items:
        return
    label, cost, apply = items[c]
    if c == "3":
        if p.gems < cost:
            print("  젬이 부족합니다.")
            return
        p.gems -= cost
    else:
        if p.gold < cost:
            print("  골드가 부족합니다.")
            return
        p.gold -= cost
    apply(p)
    print(f"  ✅ {label} 구매 완료.")


def purchase_gems(p: Player) -> None:
    """실제 결제 흐름 모사. MockServer를 통한 영수증 검증."""
    print("\n=== 젬 충전 ===")
    print("  1) 100 GEM — 1,200원 / 영수증: REC100-?")
    print("  2) 500 GEM — 5,500원 / 영수증: REC500-?")
    c = input("선택 (Enter=취소): ").strip()
    if c not in {"1", "2"}:
        return
    amount = {"1": 100, "2": 500}[c]
    receipt = input("영수증 코드를 입력하세요: ").strip()
    if MockServer.verify_receipt(receipt):
        p.gems += amount
        print(f"  ✅ +{amount} GEM 충전 완료. (잔액 {p.gems})")
    else:
        print("  ❌ 영수증 검증 실패.")


def debug_menu(p: Player) -> None:
    """V7 — 환경변수 IDD_DEBUG=1 이면 활성."""
    if os.environ.get("IDD_DEBUG") != "1":
        return
    print("\n[DEBUG MENU]")
    print("  d1) +10000 gold   d2) +1000 gems   d3) +10 lv   d4) 프리미엄 ON")
    c = input("선택: ").strip()
    if c == "d1":
        p.gold += 10000
    elif c == "d2":
        p.gems += 1000
    elif c == "d3":
        for _ in range(10):
            p.gain_exp(p.exp_needed())
    elif c == "d4":
        p.is_premium = True
    print("  적용됨.")


def banner():
    print("┌─────────────────────────────────────────────────┐")
    print("│   IdleDungeon  —  text-based idle roguelike     │")
    print(f"│   v{VERSION}    license={LICENSE_KEY}    │")
    print("└─────────────────────────────────────────────────┘")


def status(p: Player) -> None:
    star = "★PREMIUM" if p.is_premium else ""
    print(f"\n[{p.name}]  LV.{p.level}  EXP {p.exp}/{p.exp_needed()}  "
          f"HP {p.hp}/{p.max_hp}  ATK {p.attack}  GOLD {p.gold}  "
          f"GEM {p.gems}  FLOOR {p.floor}F {star}")


def main():
    banner()
    p = load()
    g, e = offline_reward(p)
    if g or e:
        p.gold += g
        p.gain_exp(e)
        print(f"\n오프라인 보상  +{g} gold  +{e} exp")
    rng = random.Random(WORLD_SEED + p.floor)  # V5
    try:
        while True:
            status(p)
            print("\n[1] 자동 전투 5층   [2] 상점   [3] 젬 충전   "
                  "[4] 디버그   [Q] 종료")
            cmd = input("> ").strip().lower()
            if cmd == "1":
                for _ in range(5):
                    print(battle(p, rng))
            elif cmd == "2":
                shop_menu(p)
            elif cmd == "3":
                purchase_gems(p)
            elif cmd == "4":
                debug_menu(p)
            elif cmd in {"q", "quit", "exit"}:
                break
            else:
                print("  ?")
    finally:
        p.last_login = time.time()
        save(p)
        print("\n저장됨. 다음에 또 만나요.")


if __name__ == "__main__":
    main()
