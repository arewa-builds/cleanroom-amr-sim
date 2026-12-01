import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from cleanroom_amr.facility import build_facility, PAL, GRADE_A, WALL
from cleanroom_amr.planner import astar, naive_passable
from cleanroom_amr.compliance import check_path, check_timeline
from cleanroom_amr.sim import run_mission
from cleanroom_amr.experiment import setup, policy_table

FAC = build_facility()


def test_compliant_path_has_no_violations():
    p = astar(FAC, FAC.start, FAC.goal)
    assert p[0] == FAC.start and p[-1] == FAC.goal
    assert check_path(FAC, p) == []
    assert all(FAC.cell(c) not in (PAL, GRADE_A, WALL) for c in p)


def test_naive_shortcut_is_flagged():
    n = astar(FAC, FAC.start, FAC.goal, passable=naive_passable)
    v = check_path(FAC, n)
    assert any("PAL-1" in x for x in v) and any("PAL-2" in x for x in v)
    assert len(n) < len(astar(FAC, FAC.start, FAC.goal))


def test_purge_dwell_enforced():
    tl = run_mission(FAC)
    assert check_timeline(FAC, tl) == []
    tampered = [f for i, f in enumerate(tl) if not (f["status"] == "Purge" and i % 2)]
    assert check_timeline(FAC, tampered) != []


def test_reroute_avoids_blocked_airlock():
    _, extra, _, pol = setup()
    tl = run_mission(FAC, pol, "MAL-1", 120)
    cells = {f["pos"] for f in tl}
    assert not cells & set(FAC.airlocks["MAL-1"].cells)
    assert tl[-1]["pos"] == FAC.goal
    assert check_path(FAC, [f["pos"] for f in tl]) == []


def test_learned_policy_beats_baselines():
    _, extra, _, pol = setup()
    r = policy_table(pol, extra, n=2000)
    q = r["Q-learning policy"]["mean"]
    assert q < r["Always wait"]["mean"] and q < r["Reroute immediately"]["mean"]
