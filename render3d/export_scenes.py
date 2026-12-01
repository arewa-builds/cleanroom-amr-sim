"""Export simulation timelines + geometry to JSON for the Blender renderer."""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from cleanroom_amr.experiment import setup, BLOCK_AIRLOCK, policy_table, mission_audit
from cleanroom_amr.sim import run_mission
from cleanroom_amr.planner import astar, naive_passable
from cleanroom_amr.compliance import check_path

fac, extra, Q, pol = setup()
def tl(*a):
    return [{"t": f["t"], "pos": f["pos"], "status": f["status"], "waited": f["waited"],
             "blocked": bool(f["blocked"]), "log": f["log"][-8:], "path": f["path"]} for f in run_mission(fac, *a)]
naive = astar(fac, fac.start, fac.goal, passable=naive_passable)
comp = astar(fac, fac.start, fac.goal)
out = {
    "grid": fac.grid.tolist(), "start": fac.start, "goal": fac.goal,
    "airlocks": {k: {"kind": a.kind, "x": a.x, "y0": a.y0, "y1": a.y1} for k, a in fac.airlocks.items()},
    "threshold": pol.threshold, "extra": extra,
    "scenes": {"nominal": tl(), "short": tl(pol, BLOCK_AIRLOCK, 6), "long": tl(pol, BLOCK_AIRLOCK, 120)},
    "naive": naive, "compliant": comp, "naive_violations": check_path(fac, naive),
    "results": policy_table(pol, extra), "audit": mission_audit(fac, pol),
}
pathlib.Path("render3d/scenes.json").write_text(json.dumps(out))
occ = set()
for s in out["scenes"].values():
    for f in s:
        occ.add(tuple(f["pos"]))
print("ok", len(occ), {k: len(v) for k, v in out["scenes"].items()})
