"""Independent compliance checker. Audits any path, from any planner."""
from .facility import Facility, WALL, GRADE_A, PAL, MAL, GRADES, CELL_NAMES

PURGE_STEPS = 4   # dwell inside a MAL while the interlock purges (illustrative)


def check_path(fac: Facility, path):
    """Return a list of human-readable violations (empty list = compliant)."""
    # collapse dwell/wait repeats so timelines can be audited directly
    path = [p for i, p in enumerate(path) if i == 0 or p != path[i - 1]]
    violations = []
    for i, xy in enumerate(path):
        c = fac.cell(xy)
        if c in (WALL, GRADE_A, PAL):
            al = fac.airlock_at(xy)
            label = al.name if al else CELL_NAMES[c]
            violations.append(f"step {i}: enters {label} ({CELL_NAMES[c]}), forbidden for material robot")
    for i in range(1, len(path)):
        a, b = fac.cell(path[i - 1]), fac.cell(path[i])
        if a in GRADES and b in GRADES and a != b:
            violations.append(f"step {i}: direct grade change {GRADES[a]}->{GRADES[b]} without a MAL")
        if abs(path[i][0] - path[i - 1][0]) + abs(path[i][1] - path[i - 1][1]) != 1:
            violations.append(f"step {i}: non-adjacent jump")
    # de-duplicate consecutive airlock-cell messages for readability
    seen, out = set(), []
    for v in violations:
        key = v.split(": ", 1)[1]
        if key not in seen:
            seen.add(key)
            out.append(v)
    return out


def check_timeline(fac: Facility, timeline):
    """Verify every MAL transit includes the purge dwell at the airlock center."""
    issues = []
    centers = {al.center: al.name for al in fac.airlocks.values() if al.kind == MAL}
    positions = [f["pos"] for f in timeline]
    i = 0
    while i < len(positions):
        p = positions[i]
        if p in centers:
            j = i
            while j < len(positions) and positions[j] == p:
                j += 1
            if j - i < PURGE_STEPS + 1:
                issues.append(f"{centers[p]}: dwell {j - i - 1} s < required {PURGE_STEPS} s")
            i = j
        else:
            i += 1
    return issues
