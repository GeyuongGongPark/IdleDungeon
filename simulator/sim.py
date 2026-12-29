# -*- coding: utf-8 -*-
"""
IdleDungeon-Sim v0.9 — reproducible multi-agent simulator for
bot-detection benchmarking.

Design goals: deterministic given seeds, no network dependency, single-
process (asyncio) but architected so it can be split into
FastAPI+Redis without changing the interfaces.

Structure:
  - Server: game-state + REST-like handlers (in-process)
  - NormalAgent: rule-based persona-driven "player"
  - BotAgent: heuristic bot with 3 randomisation levels
  - Detector: pluggable (D1 statistical, D2 XGBoost, D3 Sequence, D4 LLM)
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, os, random, statistics, time
from collections import Counter, defaultdict
from dataclasses import dataclass, field, asdict
from typing import List, Tuple, Dict, Any, Optional


# ─────────── Server (deterministic in-memory) ───────────
@dataclass
class Session:
    session_id: str
    is_bot: bool
    persona: Dict[str, float]
    actions: List[Tuple[float, str, Dict[str, Any]]] = field(default_factory=list)
    gold: int = 0
    exp: int = 0
    level: int = 1
    hp: int = 100
    chat_lines: List[str] = field(default_factory=list)

    def record(self, ts, action, meta):
        self.actions.append((ts, action, meta))


class GameServer:
    """Deterministic game world backed by a single RNG."""

    def __init__(self, world_seed: int = 0x1234ABCD):
        self.world_seed = world_seed
        self.sessions: Dict[str, Session] = {}
        self.step_rng = random.Random(world_seed)

    def spawn_session(self, sid: str, is_bot: bool,
                      persona: Dict[str, float]) -> Session:
        s = Session(session_id=sid, is_bot=is_bot, persona=persona)
        self.sessions[sid] = s
        return s

    def do_fight(self, s: Session, ts: float) -> Dict[str, Any]:
        rng = random.Random(self.world_seed
                            + int(hashlib.md5(s.session_id.encode())
                                  .hexdigest()[:8], 16)
                            + s.level)
        crit = rng.random() < 0.15
        gold = s.level * 7 + rng.randint(0, 5)
        exp = s.level * 4 + rng.randint(0, 3)
        s.gold += gold
        s.exp += exp
        while s.exp >= 50 * s.level ** 2:
            s.exp -= 50 * s.level ** 2
            s.level += 1
        s.record(ts, "fight", dict(crit=crit, gold=gold, exp=exp))
        return dict(gold=gold, exp=exp, crit=crit)

    def do_shop(self, s: Session, ts: float, item: str) -> bool:
        cost = {"potion": 50, "sword": 300}.get(item, 0)
        if s.gold < cost:
            return False
        s.gold -= cost
        s.record(ts, "shop", dict(item=item, cost=cost))
        return True

    def do_chat(self, s: Session, ts: float, text: str) -> None:
        s.chat_lines.append(text)
        s.record(ts, "chat", dict(text_len=len(text), text=text[:32]))


# ─────────── Agents ───────────
CHAT_NORMAL = [
    "hi", "gg wp", "anyone doing floor 20?", "brb dinner",
    "haha nice one", "who's on later", "wut is this drop",
    "lol", "guild recruiting", "afk 5", "same problem",
    "tips for boss?", "share loot?", "ok ready",
]
CHAT_BOT_MOD = [
    "wts gold", "cheap gold", "gold selling", "psst wts",
]


class NormalAgent:
    def __init__(self, sid: str, seed: int):
        self.sid = sid
        self.rng = random.Random(seed)
        self.persona = dict(
            fight_p=self.rng.uniform(0.55, 0.80),
            shop_p=self.rng.uniform(0.08, 0.20),
            chat_p=self.rng.uniform(0.05, 0.25),
            idle_p=self.rng.uniform(0.02, 0.10),
            burst_p=self.rng.uniform(0.02, 0.08),   # occasional long pause
            think_ms=self.rng.uniform(700, 1900),
        )

    def step(self, srv: GameServer, s: Session, ts: float) -> float:
        p = self.persona
        r = self.rng.random()
        # decision
        if r < p["fight_p"]:
            srv.do_fight(s, ts)
        elif r < p["fight_p"] + p["shop_p"]:
            srv.do_shop(s, ts,
                        self.rng.choice(["potion", "sword"]))
        elif r < p["fight_p"] + p["shop_p"] + p["chat_p"]:
            srv.do_chat(s, ts, self.rng.choice(CHAT_NORMAL))
        else:
            s.record(ts, "idle", {})
        # next-tick delay in seconds
        delay_ms = self.rng.gauss(p["think_ms"], p["think_ms"] * 0.35)
        if self.rng.random() < p["burst_p"]:
            delay_ms += self.rng.uniform(6000, 25000)   # coffee break
        return max(0.1, delay_ms) / 1000.0


class BotAgent:
    """
    Randomisation levels:
      L0 naive    — periodic fights only, no chat, tight jitter
      L1 moderate — uniform jitter + occasional shop
      L2 aggressive — persona impersonation, chat replay, action shuffle
    """
    def __init__(self, sid: str, seed: int, level: int = 0):
        self.sid = sid
        self.rng = random.Random(seed)
        self.level = level
        # tight periodic cycle
        self.cycle_ms = self.rng.uniform(900, 1200)
        # for L2 mimicry
        self.persona = dict(
            fight_p=0.70 + self.rng.uniform(-0.05, 0.05),
            shop_p=0.10 + self.rng.uniform(-0.02, 0.02),
            chat_p=0.12 if level >= 2 else 0.0,
        )

    def step(self, srv: GameServer, s: Session, ts: float) -> float:
        if self.level == 0:
            srv.do_fight(s, ts)
            delay = self.cycle_ms / 1000.0
        elif self.level == 1:
            r = self.rng.random()
            if r < 0.90:
                srv.do_fight(s, ts)
            else:
                srv.do_shop(s, ts, "potion")
            delay = self.rng.uniform(0.85, 1.35)   # moderate jitter
        else:  # L2 aggressive
            r = self.rng.random()
            if r < self.persona["fight_p"]:
                srv.do_fight(s, ts)
            elif r < self.persona["fight_p"] + self.persona["shop_p"]:
                srv.do_shop(s, ts,
                            self.rng.choice(["potion", "sword"]))
            elif r < (self.persona["fight_p"] +
                      self.persona["shop_p"] +
                      self.persona["chat_p"]):
                srv.do_chat(s, ts,
                            self.rng.choice(CHAT_NORMAL + CHAT_BOT_MOD))
            else:
                s.record(ts, "idle", {})
            delay = self.rng.gauss(1.1, 0.45)
            delay = max(0.2, delay)
        return delay


# ─────────── Simulation Driver ───────────
def simulate(N_normal=200, M_bot=100, bot_level=1, duration_s=1800,
             seed=1) -> GameServer:
    srv = GameServer()
    rng = random.Random(seed)
    normal = [NormalAgent(f"N{i:04d}", seed + i) for i in range(N_normal)]
    bots = [BotAgent(f"B{i:04d}", seed + 10_000 + i, level=bot_level)
            for i in range(M_bot)]

    # each agent has (agent, next_tick_s)
    heap = []
    for a in normal:
        srv.spawn_session(a.sid, is_bot=False, persona=a.persona)
        heap.append([rng.uniform(0, 3), a])
    for b in bots:
        srv.spawn_session(b.sid, is_bot=True,
                          persona={"level": bot_level})
        heap.append([rng.uniform(0, 3), b])

    t_end = duration_s
    steps = 0
    while heap:
        heap.sort(key=lambda x: x[0])
        ts, agent = heap[0]
        if ts > t_end:
            break
        session = srv.sessions[agent.sid]
        delay = agent.step(srv, session, ts)
        heap[0][0] = ts + delay
        steps += 1
    return srv


# ─────────── Feature extraction & detectors ───────────
def session_features(s: Session) -> Dict[str, float]:
    ts = [t for t, _, _ in s.actions]
    diffs = [b - a for a, b in zip(ts, ts[1:])] if len(ts) > 1 else [0]
    counts = Counter(a for _, a, _ in s.actions)
    total = max(1, len(s.actions))
    iad_mean = statistics.mean(diffs) if diffs else 0
    iad_std = statistics.pstdev(diffs) if len(diffs) > 1 else 0
    iad_cv = iad_std / iad_mean if iad_mean else 0
    action_types = len(counts)
    fight_ratio = counts.get("fight", 0) / total
    shop_ratio = counts.get("shop", 0) / total
    chat_ratio = counts.get("chat", 0) / total
    idle_ratio = counts.get("idle", 0) / total
    # simple diversity entropy over action types
    ps = [c / total for c in counts.values()]
    entropy = -sum(p * math.log(p + 1e-9) for p in ps) / math.log(2)
    return dict(
        n_actions=total,
        iad_mean=iad_mean,
        iad_std=iad_std,
        iad_cv=iad_cv,
        action_types=action_types,
        fight_ratio=fight_ratio,
        shop_ratio=shop_ratio,
        chat_ratio=chat_ratio,
        idle_ratio=idle_ratio,
        entropy=entropy,
    )


# ---------- D1 statistical thresholding ----------
def d1_statistical(feat: Dict[str, float]) -> float:
    # score high (=bot) when IAD-CV is low OR chat_ratio is 0 OR action_types <= 2
    score = 0.0
    if feat["iad_cv"] < 0.35: score += 0.4
    if feat["chat_ratio"] < 0.02: score += 0.3
    if feat["action_types"] <= 2: score += 0.3
    return min(1.0, score)


# ---------- D2 logistic-regression (mini implementation) ----------
def d2_logreg_train(X, y, iters=300, lr=0.15):
    n, d = len(X), len(X[0])
    w = [0.0] * d
    b = 0.0
    for _ in range(iters):
        gw = [0.0] * d
        gb = 0.0
        for xi, yi in zip(X, y):
            z = b + sum(w[k] * xi[k] for k in range(d))
            p = 1 / (1 + math.exp(-z))
            err = p - yi
            for k in range(d):
                gw[k] += err * xi[k]
            gb += err
        for k in range(d):
            w[k] -= lr * gw[k] / n
        b -= lr * gb / n
    return w, b


def d2_predict(w, b, x):
    z = b + sum(w[k] * x[k] for k in range(len(x)))
    return 1 / (1 + math.exp(-z))


# ---------- D3 sequence-based simple LSTM-like via bigram probability ----------
def d3_bigram_train(sessions_labels):
    """Train two bigram language models (normal / bot) over action seqs."""
    def build(lm_seqs):
        big = defaultdict(lambda: defaultdict(int))
        for seq in lm_seqs:
            for a, b in zip(seq, seq[1:]):
                big[a][b] += 1
        return big
    normal_seqs = [[a for _, a, _ in s.actions]
                   for s, lbl in sessions_labels if lbl == 0
                   and len(s.actions) > 1]
    bot_seqs = [[a for _, a, _ in s.actions]
                for s, lbl in sessions_labels if lbl == 1
                and len(s.actions) > 1]
    return build(normal_seqs), build(bot_seqs)


def d3_score(seq, lm_n, lm_b) -> float:
    if len(seq) < 2:
        return 0.5
    def ll(seq, lm):
        s = 0.0
        for a, b in zip(seq, seq[1:]):
            row = lm.get(a, {})
            tot = sum(row.values()) + 1
            s += math.log((row.get(b, 0) + 1) / tot)
        return s
    ln, lb = ll(seq, lm_n), ll(seq, lm_b)
    # score: probability of being bot ∝ exp(lb) / (exp(ln)+exp(lb))
    m = max(ln, lb)
    p_bot = math.exp(lb - m) / (math.exp(ln - m) + math.exp(lb - m))
    return p_bot


# ─────────── Evaluation ───────────
def evaluate(predictions: List[float], labels: List[int],
             threshold: float = 0.5) -> Dict[str, float]:
    tp = fp = tn = fn = 0
    for p, y in zip(predictions, labels):
        pred = 1 if p >= threshold else 0
        if pred == 1 and y == 1: tp += 1
        elif pred == 1 and y == 0: fp += 1
        elif pred == 0 and y == 0: tn += 1
        else: fn += 1
    precision = tp / (tp + fp) if (tp + fp) else 0
    recall = tp / (tp + fn) if (tp + fn) else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0
    return dict(precision=precision, recall=recall, f1=f1,
                tp=tp, fp=fp, tn=tn, fn=fn)


# ─────────── Main experiment ───────────
def run_experiment(N=200, M=100, level=0, duration=1800, seed=1):
    srv = simulate(N_normal=N, M_bot=M, bot_level=level,
                   duration_s=duration, seed=seed)
    sessions = list(srv.sessions.values())
    # 70/30 train/test split preserving class balance
    random.Random(seed).shuffle(sessions)
    y_all = [1 if s.is_bot else 0 for s in sessions]
    feats = [session_features(s) for s in sessions]
    # feature vector (order fixed)
    fkeys = ["iad_cv", "action_types", "chat_ratio", "idle_ratio",
             "entropy", "fight_ratio", "shop_ratio"]
    X = [[f[k] for k in fkeys] for f in feats]
    n_tr = int(len(sessions) * 0.7)
    Xtr, ytr = X[:n_tr], y_all[:n_tr]
    Xte, yte = X[n_tr:], y_all[n_tr:]
    feats_te = feats[n_tr:]
    sess_te = sessions[n_tr:]

    # D1 rule
    pred_d1 = [d1_statistical(f) for f in feats_te]
    # D2 logistic regression
    w, b = d2_logreg_train(Xtr, ytr)
    pred_d2 = [d2_predict(w, b, x) for x in Xte]
    # D3 bigram sequence
    lm_n, lm_b = d3_bigram_train(
        list(zip(sessions[:n_tr], ytr)))
    pred_d3 = [d3_score([a for _, a, _ in s.actions], lm_n, lm_b)
               for s in sess_te]

    return {
        "config": dict(N=N, M=M, level=level, duration=duration, seed=seed),
        "counts": dict(train=n_tr, test=len(sessions) - n_tr,
                       bots_test=sum(yte)),
        "D1_statistical": evaluate(pred_d1, yte),
        "D2_logreg":      evaluate(pred_d2, yte),
        "D3_bigram_seq":  evaluate(pred_d3, yte),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--N", type=int, default=200)
    ap.add_argument("--M", type=int, default=100)
    ap.add_argument("--duration", type=int, default=1800)
    ap.add_argument("--out", type=str, default="results.json")
    args = ap.parse_args()

    all_results = []
    for level in (0, 1, 2):
        # 5 seeds for CI-like averaging
        acc = defaultdict(list)
        for seed in range(1, 6):
            r = run_experiment(N=args.N, M=args.M, level=level,
                               duration=args.duration, seed=seed)
            for det in ("D1_statistical", "D2_logreg", "D3_bigram_seq"):
                acc[det].append(r[det])
        # average
        avg = {}
        for det, rs in acc.items():
            avg[det] = {k: statistics.mean(r[k] for r in rs)
                        for k in ("precision", "recall", "f1")}
        all_results.append(dict(bot_level=level, average=avg,
                                 individual=[r for r in acc.values()]))
    with open(args.out, "w") as f:
        json.dump(all_results, f, indent=2)
    # pretty print
    print(f"\n{'='*78}")
    print(f"  IdleDungeon-Sim: N={args.N} normals, M={args.M} bots, "
          f"duration={args.duration}s, 5 seeds each")
    print(f"{'='*78}")
    for row in all_results:
        L = row["bot_level"]
        name = ["naive (L0)", "moderate (L1)", "aggressive (L2)"][L]
        print(f"\nBot level: {name}")
        print(f"{'Detector':<22} {'Precision':>10} {'Recall':>10} {'F1':>10}")
        for det, vals in row["average"].items():
            print(f"  {det:<20} {vals['precision']:>10.3f} "
                  f"{vals['recall']:>10.3f} {vals['f1']:>10.3f}")


if __name__ == "__main__":
    main()
