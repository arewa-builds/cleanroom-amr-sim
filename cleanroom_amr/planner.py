"""Zone-constrained A* path planning (4-connected grid)."""
import heapq
from .facility import Facility, WALL, GRADE_A, PAL, MAL

NEIGHBORS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def material_robot_passable(fac: Facility, xy, blocked=frozenset()):
    """Hard GMP rules for a material-transfer robot.

    R1: never enter walls or Grade A (isolator) cells.
    R2: never use a PAL (personnel airlock); material moves through MALs only.
    R3: never enter a MAL that is currently occupied/locked (blocked set).
    """
    if not fac.in_bounds(xy):
        return False
    c = fac.cell(xy)
    if c in (WALL, GRADE_A, PAL):
        return False
    if c == MAL and xy in blocked:
        return False
    return True


def naive_passable(fac: Facility, xy, blocked=frozenset()):
    """Shortest-path baseline that ignores GMP rules (only avoids walls/isolator)."""
    return fac.in_bounds(xy) and fac.cell(xy) not in (WALL, GRADE_A)


def astar(fac: Facility, start, goal, passable=material_robot_passable, blocked=frozenset()):
    """Return list of (x, y) from start to goal inclusive, or None if no route."""
    def h(p):
        return abs(p[0] - goal[0]) + abs(p[1] - goal[1])

    open_heap = [(h(start), 0, start)]
    came, gcost = {start: None}, {start: 0}
    while open_heap:
        _, g, cur = heapq.heappop(open_heap)
        if cur == goal:
            path = []
            while cur is not None:
                path.append(cur)
                cur = came[cur]
            return path[::-1]
        if g > gcost[cur]:
            continue
        for dx, dy in NEIGHBORS:
            nxt = (cur[0] + dx, cur[1] + dy)
            if not passable(fac, nxt, blocked):
                continue
            ng = g + 1
            if ng < gcost.get(nxt, 1e18):
                gcost[nxt], came[nxt] = ng, cur
                heapq.heappush(open_heap, (ng + h(nxt), ng, nxt))
    return None


def plan_via(fac: Facility, start, goal, airlock_name, blocked=frozenset()):
    """Plan a compliant route forced through a named airlock."""
    al = fac.airlocks[airlock_name]
    entry = (al.x, al.y0 - 1)
    exit_ = (al.x, al.y1 + 1)
    a = astar(fac, start, entry, blocked=blocked)
    if a is None:
        return None
    b = [(al.x, y) for y in range(al.y0, al.y1 + 1)]
    c = astar(fac, exit_, goal, blocked=blocked)
    if c is None:
        return None
    return a + b + c
