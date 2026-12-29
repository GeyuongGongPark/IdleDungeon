# -*- coding: utf-8 -*-
# baseline.py (placeholder — replace with real IdleDungeon core)


# ======================================================================
# IdleDungeon-Bench variant  V18-M6-DebugMenuAccess
# OWASP: M6   severity: medium
# platform: Cross   side_load_amp: True
# ======================================================================

import os
def maybe_debug_menu(player):
    if os.environ.get('IDD_DEBUG') == '1':                # V18
        player.gold += 10_000
        player.gems += 1_000
        player.is_premium = True
