"""Mission executor: produces a per-second timeline with an audit log."""
from .facility import Facility, MAL
from .planner import astar
from .compliance import PURGE_STEPS


def run_mission(fac: Facility, policy=None, block_airlock=None, block_duration=0,
                max_steps=2000):
    """Simulate one material transfer from fac.start to fac.goal.

    If block_airlock is set, that airlock becomes occupied the moment the robot
    arrives at its entry and stays occupied for block_duration seconds.
    """
    path = astar(fac, fac.start, fac.goal)
    timeline, log = [], []
    t, idx, pos = 0, 0, fac.start
    blocked = frozenset()
    block_cells = set(fac.airlocks[block_airlock].cells) if block_airlock else set()
    block_started, waited, rerouted, purged = None, 0, False, set()

    def emit(status, msg=None):
        if msg:
            log.append(f"t={t:>3}s  {msg}")
        timeline.append({"t": t, "pos": pos, "status": status, "path": path[idx:],
                         "waited": waited, "blocked": block_cells_active(),
                         "log": list(log), "rerouted": rerouted})

    def block_cells_active():
        if block_started is None:
            return frozenset()
        return frozenset(block_cells) if (t - block_started) < block_duration else frozenset()

    emit("Planned", f"Planned compliant route, {len(path) - 1} cells")
    while pos != fac.goal and t < max_steps:
        nxt = path[idx + 1]
        # Blockage check before entering the airlock
        if nxt in block_cells and not rerouted:
            if block_started is None:
                block_started = t
                emit("Blocked", f"{block_airlock} occupied, holding at entry")
            if block_cells_active():
                decision = policy(waited) if policy else "wait"
                if decision == "reroute":
                    blocked = frozenset(block_cells)
                    new = astar(fac, pos, fac.goal, blocked=blocked)
                    path, idx, rerouted = new, 0, True
                    emit("Rerouting", f"Policy: REROUTE via MAL-2 after {waited}s")
                    continue
                t += 1
                waited += 1
                emit("Waiting")
                continue
            else:
                if waited:
                    log.append(f"t={t:>3}s  {block_airlock} cleared after {waited}s, proceeding")
        idx += 1
        pos = path[idx]
        t += 1
        al = fac.airlock_at(pos)
        if al and al.kind == MAL and pos == al.center and al.name not in purged:
            emit("Purge", f"Entered {al.name}, interlock purge {PURGE_STEPS}s")
            for _ in range(PURGE_STEPS):
                t += 1
                emit("Purge")
            purged.add(al.name)
            log.append(f"t={t:>3}s  {al.name} purge complete, far door released")
            continue
        emit("Moving")
    emit("Delivered", f"Delivered to Grade B, mission time {t}s")
    return timeline
