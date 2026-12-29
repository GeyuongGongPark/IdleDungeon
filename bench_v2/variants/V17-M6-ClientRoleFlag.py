# -*- coding: utf-8 -*-
# baseline.py (placeholder — replace with real IdleDungeon core)


# ======================================================================
# IdleDungeon-Bench variant  V17-M6-ClientRoleFlag
# OWASP: M6   severity: high
# platform: Cross   side_load_amp: True
# ======================================================================

class Player:
    is_premium = False   # V17 flaw: client-controlled boolean
    def make_premium(self):
        self.is_premium = True
