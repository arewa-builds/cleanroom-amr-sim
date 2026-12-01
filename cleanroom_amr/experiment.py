"""Shared experiment setup so the demo, evaluation, and tests use the same numbers."""
import numpy as np
from .facility import build_facility
from .planner import astar
from .decision import (BlockageModel, train_q, QPolicy, always_wait, reroute_now,
                       evaluate)
from .sim import run_mission
from .compliance import check_path, check_timeline

BLOCK_AIRLOCK = "MAL-1"


def reroute_extra(fac):
    al = fac.airlocks[BLOCK_AIRLOCK]
    decision_point = (al.x, al.y0 - 1)
    nominal = astar(fac, decision_point, fac.goal)
    alt = astar(fac, decision_point, fac.goal, blocked=frozenset(al.cells))
    return len(alt) - len(nominal)


def setup(seed=7):
    fac = build_facility()
    extra = reroute_extra(fac)
    Q = train_q(extra, seed=seed)
    return fac, extra, Q, QPolicy(Q)


def policy_table(policy, extra, n=5000, seed=2026):
    return evaluate({"Always wait": always_wait, "Reroute immediately": reroute_now,
                     "Q-learning policy": policy}, extra, n=n, seed=seed)


def mission_audit(fac, policy, n=500, seed=11):
    """Run full missions under random blockages; audit every timeline."""
    rng = np.random.default_rng(seed)
    model = BlockageModel()
    violations, times = 0, []
    for i in range(n):
        blocked = rng.random() < 0.7
        d = model.sample(rng) if blocked else 0
        tl = run_mission(fac, policy, BLOCK_AIRLOCK if blocked else None, d)
        path = [f["pos"] for f in tl]
        v = check_path(fac, path) + check_timeline(fac, tl)
        violations += len(v)
        if path[-1] != fac.goal:
            violations += 1
        times.append(tl[-1]["t"])
    return {"runs": n, "violations": violations, "mean_time_s": float(np.mean(times))}
