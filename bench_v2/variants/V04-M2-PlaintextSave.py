# -*- coding: utf-8 -*-
# baseline.py (placeholder — replace with real IdleDungeon core)


# ======================================================================
# IdleDungeon-Bench variant  V04-M2-PlaintextSave
# OWASP: M2   severity: high
# platform: Cross   side_load_amp: True
# ======================================================================

def save_state(p):
    import json
    with open('save.json', 'w') as f:
        json.dump(p.__dict__, f)   # V04 flaw: plaintext JSON
