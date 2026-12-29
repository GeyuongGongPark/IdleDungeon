# -*- coding: utf-8 -*-
# baseline.py (placeholder — replace with real IdleDungeon core)


# ======================================================================
# IdleDungeon-Bench variant  V14-M5-MD5Receipt
# OWASP: M5   severity: high
# platform: Cross   side_load_amp: False
# ======================================================================

def sign_receipt(user_id, product, ts):
    import hashlib
    body = f'{user_id}|{product}|{ts}|IDLE-DUN-2026-GAMMA-PRIME'
    return hashlib.md5(body.encode()).hexdigest()  # V14 flaw: MD5
