# -*- coding: utf-8 -*-
"""
IdleDungeon-Bench v2.0 variant generator.

Given manifest.json, produce 30 (or arbitrary subset) source-code
variants under variants/V01_*, V02_*, ...  Each variant starts from
baseline.py and applies a deterministic patch.

Usage:
  python3 generate.py --all       # emit all 30 variants
  python3 generate.py --owasp M8  # emit only M8-tagged variants
"""
from __future__ import annotations
import argparse, json, os, re, shutil, textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
BASELINE = os.path.join(HERE, "baseline.py")
MANIFEST = os.path.join(HERE, "manifest.json")
OUT = os.path.join(HERE, "variants")

# Patch functions per variant id — each returns a string that is written
# as an addition on top of baseline.py, replacing marked segments.
PATCHES = {
    "V04-M2-PlaintextSave": """
def save_state(p):
    import json
    with open('save.json', 'w') as f:
        json.dump(p.__dict__, f)   # V04 flaw: plaintext JSON
""",
    "V14-M5-MD5Receipt": """
def sign_receipt(user_id, product, ts):
    import hashlib
    body = f'{user_id}|{product}|{ts}|IDLE-DUN-2026-GAMMA-PRIME'
    return hashlib.md5(body.encode()).hexdigest()  # V14 flaw: MD5
""",
    "V15-M5-HardcodedKey": """
LICENSE_KEY   = 'IDLE-DUN-2026-GAMMA-PRIME'                        # V15
ADMIN_API_KEY = 'sk_live_DUMMY_000000000000000000000000000000'         # V15
""",
    "V17-M6-ClientRoleFlag": """
class Player:
    is_premium = False   # V17 flaw: client-controlled boolean
    def make_premium(self):
        self.is_premium = True
""",
    "V18-M6-DebugMenuAccess": """
import os
def maybe_debug_menu(player):
    if os.environ.get('IDD_DEBUG') == '1':                # V18
        player.gold += 10_000
        player.gems += 1_000
        player.is_premium = True
""",
    "V23-M8-NoSignatureCheck": """
def check_app_signature():
    # V23 flaw: does nothing; release build ships without check
    return True
""",
    "V28-M9-FixedSeedRNG": """
import random
WORLD_SEED = 0x1234ABCD                                    # V28
rng = random.Random(WORLD_SEED)
""",
    "V29-M10-DebugMenu": """
import os
if os.environ.get('IDD_DEBUG') == '1':                     # V29
    print('[DEBUG] menu unlocked')
""",
    # Remaining 22 variants use structured template patches; each is
    # given a stub patch here so that generate.py can emit a file per
    # variant even before the paper's final implementation.
}


def _stub_patch(vid, primary_flaw):
    return f"""
# ─── {vid}  intentional flaw stub ───
def _{vid.replace('-', '_')}_placeholder():
    \"\"\"{primary_flaw}\"\"\"
    return None
"""


def emit_variant(v):
    vid = v["id"]
    path = os.path.join(OUT, f"{vid}.py")
    os.makedirs(OUT, exist_ok=True)
    if not os.path.exists(BASELINE):
        header = "# baseline.py (placeholder — replace with real IdleDungeon core)\n\n"
    else:
        with open(BASELINE) as f:
            header = f.read() + "\n\n"
    patch = PATCHES.get(vid, _stub_patch(vid, v.get("primary_flaw", "")))
    label = (
        f"\n# {'='*70}\n"
        f"# IdleDungeon-Bench variant  {vid}\n"
        f"# OWASP: {','.join(v.get('owasp', []))}   severity: {v.get('severity')}\n"
        f"# platform: {v.get('platform_tag')}   side_load_amp: {v.get('side_load_amplified')}\n"
        f"# {'='*70}\n"
    )
    with open(path, "w") as f:
        f.write("# -*- coding: utf-8 -*-\n")
        f.write(header)
        f.write(label)
        f.write(patch)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--owasp", help="filter, e.g. M8")
    args = ap.parse_args()
    with open(MANIFEST) as f:
        m = json.load(f)
    variants = m["variants"]
    if args.owasp:
        variants = [v for v in variants if args.owasp in v.get("owasp", [])]
    generated = []
    for v in variants:
        generated.append(emit_variant(v))
    print(f"Emitted {len(generated)} variants →")
    for p in generated:
        print("  " + os.path.relpath(p, HERE))


if __name__ == "__main__":
    main()
