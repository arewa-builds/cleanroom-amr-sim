"""Reproduce the numbers shown in the demo video and README."""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from cleanroom_amr.experiment import setup, policy_table, mission_audit
from cleanroom_amr.planner import astar, naive_passable
from cleanroom_amr.compliance import check_path

fac, extra, Q, pol = setup()
naive = astar(fac, fac.start, fac.goal, passable=naive_passable)
compliant = astar(fac, fac.start, fac.goal)
res = {
    "reroute_extra_s": extra,
    "learned_wait_threshold_s": pol.threshold,
    "naive_path_cells": len(naive) - 1,
    "naive_violations": check_path(fac, naive),
    "compliant_path_cells": len(compliant) - 1,
    "compliant_violations": check_path(fac, compliant),
    "blocked_airlock_delay_s": policy_table(pol, extra),
    "mission_audit": mission_audit(fac, pol),
}
print(json.dumps(res, indent=2))
pathlib.Path("assets/results.json").write_text(json.dumps(res, indent=2))
