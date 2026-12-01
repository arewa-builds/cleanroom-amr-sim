"""RL (Reinforcement Learning) wait-or-reroute decision for a blocked airlock.

Problem: the robot reaches MAL-1 and finds it occupied (another pallet, a
cleaning cycle, or a door interlock fault). It cannot see how long the
blockage will last. Each second it can WAIT, or it can REROUTE through MAL-2
at a known extra cost. This is an optimal-stopping problem; we learn the
policy with tabular Q-learning.

State  : seconds already waited (0..cap)
Actions: 0 = WAIT one second, 1 = REROUTE now
Reward : -1 per second waited, -reroute_extra on reroute, 0 when the airlock clears
"""
from dataclasses import dataclass
import numpy as np

WAIT, REROUTE = 0, 1


@dataclass
class BlockageModel:
    """Mixture of short holds and long occupations (illustrative, not site data)."""
    p_short: float = 0.5
    short: tuple = (3, 10)      # seconds: door cycle, another robot passing
    long: tuple = (60, 150)     # seconds: pallet staging, cleaning, interlock fault

    def sample(self, rng):
        lo, hi = self.short if rng.random() < self.p_short else self.long
        return int(rng.integers(lo, hi + 1))


def train_q(reroute_extra, model=BlockageModel(), cap=60, episodes=100000,
            alpha=0.02, eps=0.3, seed=7):
    rng = np.random.default_rng(seed)
    Q = np.zeros((cap + 1, 2))
    for ep in range(episodes):
        # Exploring starts: begin at a random wait count, conditioned on the
        # airlock still being blocked, so deep wait states get visited.
        w = int(rng.integers(0, cap))
        d = model.sample(rng)
        while d <= w:
            d = model.sample(rng)
        e = max(0.02, eps * (1 - ep / episodes))
        while True:
            if w >= cap:
                a = REROUTE
            elif rng.random() < e:
                a = int(rng.integers(2))
            else:
                a = int(np.argmax(Q[w]))
            if a == REROUTE:
                Q[w, a] += alpha * (-reroute_extra - Q[w, a])
                break
            w2 = w + 1
            if w2 >= d:                       # airlock clears, proceed on nominal route
                Q[w, a] += alpha * (-1 - Q[w, a])
                break
            target = -1 + Q[w2].max() if w2 < cap else -1 - reroute_extra
            Q[w, a] += alpha * (target - Q[w, a])
            w = w2
    return Q


class QPolicy:
    def __init__(self, Q):
        self.Q = Q
        self.cap = Q.shape[0] - 1

    def __call__(self, waited):
        if waited >= self.cap:
            return "reroute"
        return "reroute" if self.Q[waited, REROUTE] > self.Q[waited, WAIT] else "wait"

    @property
    def threshold(self):
        for w in range(self.cap + 1):
            if self(w) == "reroute":
                return w
        return self.cap


def always_wait(_):
    return "wait"


def reroute_now(_):
    return "reroute"


def delay_cost(policy, d, reroute_extra, cap=10_000):
    """Extra seconds versus an unblocked mission, for blockage duration d."""
    for w in range(cap):
        if w >= d:
            return w
        if policy(w) == "reroute":
            return w + reroute_extra
    return cap


def evaluate(policies, reroute_extra, model=BlockageModel(), n=5000, seed=2026):
    rng = np.random.default_rng(seed)
    ds = [model.sample(rng) for _ in range(n)]
    out = {}
    for name, pol in policies.items():
        c = np.array([delay_cost(pol, d, reroute_extra) for d in ds])
        out[name] = {"mean": float(c.mean()), "p95": float(np.percentile(c, 95)),
                     "max": float(c.max())}
    oracle = np.array([min(d, reroute_extra) for d in ds])
    out["Oracle (knows duration)"] = {"mean": float(oracle.mean()),
                                      "p95": float(np.percentile(oracle, 95)),
                                      "max": float(oracle.max())}
    return out
