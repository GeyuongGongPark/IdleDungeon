# -*- coding: utf-8 -*-
# baseline.py (placeholder — replace with real IdleDungeon core)


# ======================================================================
# IdleDungeon-Bench variant  V28-M9-FixedSeedRNG
# OWASP: M9   severity: high
# platform: Cross   side_load_amp: False
# ======================================================================

import random
WORLD_SEED = 0x1234ABCD                                    # V28
rng = random.Random(WORLD_SEED)
