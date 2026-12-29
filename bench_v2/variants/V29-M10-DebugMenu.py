# -*- coding: utf-8 -*-
# baseline.py (placeholder — replace with real IdleDungeon core)


# ======================================================================
# IdleDungeon-Bench variant  V29-M10-DebugMenu
# OWASP: M10   severity: medium
# platform: Cross   side_load_amp: True
# ======================================================================

import os
if os.environ.get('IDD_DEBUG') == '1':                     # V29
    print('[DEBUG] menu unlocked')
