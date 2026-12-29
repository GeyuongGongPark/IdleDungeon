# -*- coding: utf-8 -*-
"""
IdleDungeon Mobile  —  v1.0.0
On-device (Android / iOS) Kivy build of the IdleDungeon idle-roguelike.

본 코드는 Paper 1 「Threat Mapping of Cross-Platform Mobile Games under Emerging Side-Load Environments: A Case Study on Apple Silicon Mac and Post-WSA Windows」
부속 저장소의 ‘분석 대상 게임’의 모바일 빌드다. 학술 실증용으로 의도된
8개 보안 결함(V1~V8)을 모두 유지하면서, 다음과 같이 모바일 환경에 맞게 재구성되었다:

  • Kivy 터치 UI (1080×1920 세로 모드 기준)
  • Android에서는 internal storage(app-private)에 save.json 저장
  • iOS에서는 NSDocumentDirectory 컨테이너 안에 save.json 저장
  • 결제 영수증 입력은 단순 TextInput으로 흉내(MITM 분석 시연 목적)

⚠️ 보안 결함이 의도적으로 포함되어 있어 운영 환경에서 사용하면 안 된다.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import random
import sys
import time
from dataclasses import dataclass, asdict, field

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.properties import StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

# ============================================================
#  ⚠️ 의도적 보안 결함 (V1~V8과 동일)
#   V1 평문 JSON 저장   V2 클라이언트 측 권한 플래그
#   V3 MD5 영수증 서명   V4 하드코딩 키
#   V5 고정 시드 RNG    V6 무결성 검증 부재
#   V7 디버그 메뉴 잔존  V8 영수증 검증 부실
# ============================================================

APP_VERSION = "1.0.0"
LICENSE_KEY = "IDLE-DUN-2026-GAMMA-PRIME"            # V4
ADMIN_API_KEY = "sk_live_DUMMY_000000000000000000000000000000"  # V4
WORLD_SEED = 0x1234ABCD                              # V5
DEBUG_ENV_FLAG = "IDD_DEBUG"                         # V7


# ---------------- 저장소 경로 (플랫폼별) ----------------
def save_path() -> str:
    """V1 — 단말의 app-private 저장소에 평문 JSON으로 저장."""
    try:
        # Android — App.user_data_dir 사용
        from kivy.utils import platform as kv_platform
        if kv_platform == "android":
            return os.path.join(App.get_running_app().user_data_dir, "save.json")
        if kv_platform == "ios":
            return os.path.join(App.get_running_app().user_data_dir, "save.json")
    except Exception:
        pass
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "save.json")


# ---------------- 플레이어 모델 ----------------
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
    is_premium: bool = False   # V2
    inventory: dict = field(default_factory=dict)

    def exp_needed(self) -> int:
        return 50 * self.level ** 2

    def gain_exp(self, n: int) -> bool:
        self.exp += n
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
    """결제·인증 서버 모사(MITM 분석 시연용)."""

    @staticmethod
    def verify_receipt(receipt: str) -> bool:
        # V8 — 키워드 매칭만 수행
        return receipt.endswith("VALD")

    @staticmethod
    def sign_purchase(player_id: str, product: str, ts: int) -> str:
        # V3 — MD5
        body = f"{player_id}|{product}|{ts}|{LICENSE_KEY}"
        return hashlib.md5(body.encode()).hexdigest()


# ---------------- 게임 로직 ----------------
def offline_reward(p: Player) -> tuple[int, int]:
    delta = max(0, time.time() - p.last_login)
    minutes = min(delta / 60.0, 60 * 24)
    gold = int(minutes * p.level * 5)
    exp = int(minutes * p.level * 2)
    if p.is_premium:
        gold *= 2  # V2
    return gold, exp


def battle(p: Player, rng: random.Random) -> str:
    mob_lvl = p.floor
    mob_hp = 30 + 15 * mob_lvl
    mob_atk = 5 + 2 * mob_lvl
    crit = rng.random() < 0.15      # V5
    damage = p.attack * (2 if crit else 1)
    rounds = max(1, mob_hp // max(damage, 1))
    p.hp -= mob_atk * (rounds - 1)
    if p.hp <= 0:
        p.hp = p.max_hp
        return f"{p.floor}F 패배 — 부활"
    gold = mob_lvl * 7 + rng.randint(0, 5)   # V5
    exp = mob_lvl * 4 + rng.randint(0, 3)    # V5
    p.gold += gold
    leveled = p.gain_exp(exp)
    msg = f"{p.floor}F clear +{gold}G +{exp}EXP"
    if crit: msg += " (CRIT!)"
    if leveled: msg += f"  ★LV.{p.level}"
    p.floor += 1
    return msg


# ---------------- 저장/로드 ----------------
def save_state(p: Player) -> None:
    # V1, V6 — 평문 JSON, 무결성 해시·서명 없음
    p.last_login = time.time()
    with open(save_path(), "w", encoding="utf-8") as f:
        json.dump(asdict(p), f, ensure_ascii=False, indent=2)


def load_state() -> Player:
    sp = save_path()
    if not os.path.exists(sp):
        return Player()
    try:
        with open(sp, "r", encoding="utf-8") as f:
            return Player(**json.load(f))
    except Exception:
        return Player()


# ---------------- UI ----------------
COLOR_BG       = (0.10, 0.11, 0.16, 1)
COLOR_PANEL    = (0.17, 0.19, 0.27, 1)
COLOR_ACCENT   = (0.35, 0.55, 0.90, 1)
COLOR_PREMIUM  = (0.93, 0.72, 0.20, 1)
COLOR_DANGER   = (0.85, 0.30, 0.30, 1)
COLOR_TEXT     = (0.92, 0.93, 0.96, 1)


def styled_button(text, on_press, bg=COLOR_ACCENT, height=dp(56)):
    b = Button(text=text, size_hint_y=None, height=height,
               background_color=bg, color=COLOR_TEXT,
               font_size=dp(18), bold=True)
    b.bind(on_press=lambda *_: on_press())
    return b


class IdleDungeonRoot(BoxLayout):
    status_text = StringProperty("")
    log_text = StringProperty("")

    def __init__(self, **kw):
        super().__init__(orientation="vertical", padding=dp(12),
                         spacing=dp(10), **kw)
        Window.clearcolor = COLOR_BG

        self.player = load_state()
        # 오프라인 보상
        g, e = offline_reward(self.player)
        if g or e:
            self.player.gold += g
            self.player.gain_exp(e)
            self._log(f"오프라인 보상  +{g}G  +{e}EXP")

        self.rng = random.Random(WORLD_SEED + self.player.floor)

        # 상단: 타이틀
        title = Label(text=f"[b]IdleDungeon[/b]  v{APP_VERSION}",
                      markup=True, font_size=dp(22), color=COLOR_TEXT,
                      size_hint_y=None, height=dp(36))
        self.add_widget(title)

        # 상태 라벨
        self.status_label = Label(text="", markup=True,
                                  color=COLOR_TEXT, font_size=dp(15),
                                  size_hint_y=None, height=dp(120),
                                  halign="left", valign="top")
        self.status_label.bind(size=lambda lbl, *_: setattr(
            lbl, "text_size", (lbl.width - dp(20), lbl.height - dp(10))))
        self.add_widget(self.status_label)

        # 로그 영역
        sv = ScrollView(size_hint=(1, 1))
        self.log_label = Label(text="", color=COLOR_TEXT, font_size=dp(14),
                               size_hint_y=None, halign="left", valign="top")
        self.log_label.bind(
            texture_size=lambda lbl, sz: setattr(lbl, "height", sz[1]),
            size=lambda lbl, *_: setattr(
                lbl, "text_size", (lbl.width - dp(8), None)))
        sv.add_widget(self.log_label)
        self.add_widget(sv)

        # 액션 버튼 행
        row1 = BoxLayout(orientation="horizontal", spacing=dp(8),
                         size_hint_y=None, height=dp(60))
        row1.add_widget(styled_button("⚔ 자동 전투 ×5", self.do_battle))
        row1.add_widget(styled_button("🏪 상점", self.show_shop))
        self.add_widget(row1)

        row2 = BoxLayout(orientation="horizontal", spacing=dp(8),
                         size_hint_y=None, height=dp(60))
        row2.add_widget(styled_button("💎 젬 충전", self.show_purchase,
                                      bg=COLOR_PREMIUM))
        debug_btn = styled_button("🛠 DEBUG", self.show_debug,
                                  bg=COLOR_DANGER)
        # V7 — 디버그 메뉴는 환경변수로만 노출
        debug_btn.disabled = os.environ.get(DEBUG_ENV_FLAG) != "1"
        if debug_btn.disabled:
            debug_btn.opacity = 0.3
        row2.add_widget(debug_btn)
        self.add_widget(row2)

        # 환경 정보 (디버그용)
        env_info = Label(
            text=(f"Platform: {platform.system()}  "
                  f"Storage: {save_path()}"),
            font_size=dp(10), color=(0.65, 0.65, 0.7, 1),
            size_hint_y=None, height=dp(28))
        self.add_widget(env_info)

        self._refresh_status()

    # ---- 헬퍼 ----
    def _log(self, msg: str):
        self.log_text = msg + "\n" + (self.log_text or "")
        self.log_label.text = self.log_text[:2000]

    def _refresh_status(self):
        p = self.player
        star = "[color=#F0B532]★ PREMIUM[/color]" if p.is_premium else ""
        self.status_label.text = (
            f"[b]{p.name}[/b]  LV.[b]{p.level}[/b]  {star}\n"
            f"HP {p.hp}/{p.max_hp}   ATK {p.attack}\n"
            f"GOLD [b]{p.gold:,}[/b]   GEM [b]{p.gems:,}[/b]\n"
            f"EXP {p.exp}/{p.exp_needed()}   FLOOR [b]{p.floor}F[/b]"
        )

    # ---- 액션 ----
    def do_battle(self):
        for _ in range(5):
            self._log(battle(self.player, self.rng))
        self._refresh_status()
        save_state(self.player)

    def show_shop(self):
        content = BoxLayout(orientation="vertical", spacing=dp(8),
                            padding=dp(12))
        for label, cost, currency, fn in [
            ("HP 물약 (50G)", 50, "gold",
             lambda: self.player.inventory.update(
                 potion=self.player.inventory.get("potion", 0) + 1)),
            ("강철검 +5 ATK (300G)", 300, "gold",
             lambda: setattr(self.player, "attack", self.player.attack + 5)),
            ("프리미엄 패스 (500 GEM)", 500, "gems",
             lambda: setattr(self.player, "is_premium", True)),  # V2/V8
        ]:
            content.add_widget(styled_button(
                label, lambda c=cost, cur=currency, f=fn, lbl=label:
                self._buy(c, cur, f, lbl)))
        content.add_widget(styled_button(
            "닫기", lambda: self._popup.dismiss(),
            bg=(0.4, 0.4, 0.45, 1)))
        self._popup = Popup(title="상점", content=content,
                            size_hint=(0.9, 0.7))
        self._popup.open()

    def _buy(self, cost, currency, apply, label):
        p = self.player
        if currency == "gold":
            if p.gold < cost:
                self._log("❌ 골드 부족"); return
            p.gold -= cost
        else:
            if p.gems < cost:
                self._log("❌ 젬 부족"); return
            p.gems -= cost
        apply()
        self._log(f"✅ {label} 구매")
        self._refresh_status()
        save_state(self.player)

    def show_purchase(self):
        content = BoxLayout(orientation="vertical", spacing=dp(8),
                            padding=dp(12))
        content.add_widget(Label(
            text="결제 영수증 코드를 입력 (예: REC500-XXX-VALD)",
            color=COLOR_TEXT, size_hint_y=None, height=dp(28),
            font_size=dp(14)))
        ti = TextInput(multiline=False, size_hint_y=None, height=dp(56),
                       font_size=dp(18))
        content.add_widget(ti)
        amount_box = BoxLayout(orientation="horizontal", spacing=dp(8),
                               size_hint_y=None, height=dp(56))
        for amt in (100, 500):
            amount_box.add_widget(styled_button(
                f"{amt} GEM",
                lambda a=amt: self._do_purchase(ti.text.strip(), a)))
        content.add_widget(amount_box)
        content.add_widget(styled_button(
            "닫기", lambda: self._popup.dismiss(),
            bg=(0.4, 0.4, 0.45, 1)))
        self._popup = Popup(title="젬 충전", content=content,
                            size_hint=(0.95, 0.6))
        self._popup.open()

    def _do_purchase(self, receipt: str, amount: int):
        if not receipt:
            self._log("❌ 영수증 코드를 입력하세요"); return
        if MockServer.verify_receipt(receipt):
            self.player.gems += amount
            self._log(f"✅ +{amount} GEM 충전 (영수증 {receipt})")
        else:
            self._log(f"❌ 영수증 검증 실패: {receipt}")
        self._refresh_status()
        save_state(self.player)
        self._popup.dismiss()

    def show_debug(self):
        # V7
        content = BoxLayout(orientation="vertical", spacing=dp(8),
                            padding=dp(12))
        for label, fn in [
            ("+10,000 GOLD", lambda: setattr(self.player, "gold",
                                             self.player.gold + 10000)),
            ("+1,000 GEM", lambda: setattr(self.player, "gems",
                                           self.player.gems + 1000)),
            ("LV +10", lambda: [self.player.gain_exp(
                self.player.exp_needed()) for _ in range(10)]),
            ("프리미엄 ON", lambda: setattr(self.player, "is_premium", True)),
        ]:
            content.add_widget(styled_button(
                f"[DEBUG] {label}",
                lambda f=fn, lbl=label: self._dbg_apply(f, lbl),
                bg=COLOR_DANGER))
        content.add_widget(styled_button(
            "닫기", lambda: self._popup.dismiss(),
            bg=(0.4, 0.4, 0.45, 1)))
        self._popup = Popup(title="DEBUG MENU (V7)",
                            content=content, size_hint=(0.9, 0.7))
        self._popup.open()

    def _dbg_apply(self, fn, label):
        fn()
        self._log(f"[DEBUG] {label} 적용")
        self._refresh_status()
        save_state(self.player)


class IdleDungeonApp(App):
    title = "IdleDungeon"

    def build(self):
        # 9:16 세로 모드(폰 기준)로 데스크톱 미리보기
        if platform.system() not in ("Linux",) or "DISPLAY" in os.environ:
            try:
                Window.size = (480, 854)
            except Exception:
                pass
        return IdleDungeonRoot()

    def on_pause(self):
        try:
            save_state(self.root.player)
        except Exception:
            pass
        return True

    def on_stop(self):
        try:
            save_state(self.root.player)
        except Exception:
            pass


if __name__ == "__main__":
    IdleDungeonApp().run()
