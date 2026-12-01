"""Top-down robot body designs. Each body is a list of patches in local
coordinates (robot faces +x, units = grid cells) that can be posed with
RobotBody.set_pose(x, y, heading_rad)."""
import numpy as np
from matplotlib.patches import (FancyBboxPatch, Rectangle, Circle, Polygon, Wedge)
from matplotlib.transforms import Affine2D
from matplotlib.patches import Patch


def _tagged(self):
    self._tag = "status"
    return self


Patch._tagged = _tagged

STEEL, DARK, ACCENT, LIDAR, OK = "#d5dbe1", "#1f2933", "#0b6efd", "#111111", "#2ecc71"


def _rbox(x, y, w, h, r, **kw):
    return FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", **kw)


def tugger(s):        # MiR-style low-profile AMR towing a sealed cart
    return [
        _rbox(-1.55 * s, -0.42 * s, 0.85 * s, 0.84 * s, 0.08 * s, fc="#eef2f5", ec=DARK, lw=1.2, hatch="////"),
        Rectangle((-0.72 * s, -0.05 * s), 0.25 * s, 0.1 * s, fc=DARK, ec=DARK),
        _rbox(-0.5 * s, -0.48 * s, 1.0 * s, 0.96 * s, 0.18 * s, fc=STEEL, ec=DARK, lw=1.4),
        Rectangle((-0.42 * s, 0.36 * s), 0.84 * s, 0.07 * s, fc=ACCENT, ec="none"),
        Rectangle((-0.42 * s, -0.43 * s), 0.84 * s, 0.07 * s, fc=ACCENT, ec="none"),
        Wedge((0.36 * s, 0), 0.13 * s, -90, 90, fc=LIDAR, ec="none"),
        Circle((0.0, 0.0), 0.08 * s, fc=OK, ec="none")._tagged(),
    ]


def turtlebot(s):     # round differential-drive research base
    return [
        Rectangle((-0.18 * s, 0.42 * s), 0.36 * s, 0.12 * s, fc=DARK, ec="none"),
        Rectangle((-0.18 * s, -0.54 * s), 0.36 * s, 0.12 * s, fc=DARK, ec="none"),
        Circle((0, 0), 0.5 * s, fc="#3a4750", ec=DARK, lw=1.4),
        Circle((0, 0), 0.34 * s, fc="#5c6b75", ec="none"),
        Circle((0.05 * s, 0), 0.15 * s, fc=LIDAR, ec="#9aa5b1", lw=1),
        Polygon([[0.42 * s, 0], [0.26 * s, 0.1 * s], [0.26 * s, -0.1 * s]], fc=OK, ec="none")._tagged(),
    ]


def tote_carrier(s):  # square AMR with sealed GMP tote on top
    return [
        _rbox(-0.55 * s, -0.55 * s, 1.1 * s, 1.1 * s, 0.12 * s, fc="#4b5563", ec=DARK, lw=1.4),
        _rbox(-0.42 * s, -0.42 * s, 0.8 * s, 0.84 * s, 0.06 * s, fc="#fbbf24", ec="#92400e", lw=1.2),
        Rectangle((-0.3 * s, -0.04 * s), 0.56 * s, 0.08 * s, fc="#92400e", ec="none"),
        Rectangle((-0.04 * s, -0.3 * s), 0.08 * s, 0.6 * s, fc="#92400e", ec="none"),
        Wedge((0.47 * s, 0), 0.1 * s, -90, 90, fc=LIDAR, ec="none"),
        Circle((0.47 * s, 0.4 * s), 0.06 * s, fc=OK, ec="none")._tagged(),
        Circle((0.47 * s, -0.4 * s), 0.06 * s, fc=OK, ec="none")._tagged(),
    ]


def mecanum(s):       # omnidirectional platform, 4 mecanum wheels
    parts = [_rbox(-0.5 * s, -0.36 * s, 1.0 * s, 0.72 * s, 0.08 * s, fc="#e5e7eb", ec=DARK, lw=1.4)]
    for (wx, wy) in ((0.32, 0.42), (-0.32, 0.42), (0.32, -0.42), (-0.32, -0.42)):
        parts.append(Rectangle(((wx - 0.15) * s, (wy - 0.08) * s), 0.3 * s, 0.16 * s, fc=DARK, ec="none"))
        sign = 1 if wx * wy > 0 else -1
        for k in (-0.08, 0, 0.08):
            cx = (wx + k) * s
            parts.append(Polygon([[cx - 0.04 * s, (wy - 0.06 * sign) * s], [cx + 0.04 * s, (wy + 0.06 * sign) * s],
                                  [cx + 0.06 * s, (wy + 0.06 * sign) * s], [cx - 0.02 * s, (wy - 0.06 * sign) * s]],
                                 fc="#9ca3af", ec="none"))
    parts += [Rectangle((0.3 * s, -0.22 * s), 0.12 * s, 0.44 * s, fc=ACCENT, ec="none"),
              Circle((-0.1 * s, 0), 0.1 * s, fc=OK, ec="none")._tagged()]
    return parts


def manipulator(s):   # mobile manipulator: AMR base with folded arm
    return [
        _rbox(-0.55 * s, -0.45 * s, 1.1 * s, 0.9 * s, 0.14 * s, fc="#cbd5e1", ec=DARK, lw=1.4),
        Wedge((0.45 * s, 0), 0.11 * s, -90, 90, fc=LIDAR, ec="none"),
        Circle((-0.2 * s, 0), 0.18 * s, fc="#f97316", ec=DARK, lw=1.2),
        Polygon([[-0.2 * s, 0.07 * s], [0.25 * s, 0.2 * s], [0.25 * s, 0.08 * s], [-0.2 * s, -0.07 * s]], fc="#f97316", ec=DARK, lw=1),
        Circle((0.25 * s, 0.14 * s), 0.08 * s, fc="#f97316", ec=DARK, lw=1),
        Polygon([[0.25 * s, 0.2 * s], [-0.05 * s, 0.3 * s], [-0.05 * s, 0.2 * s], [0.25 * s, 0.08 * s]], fc="#fdba74", ec=DARK, lw=1),
        Rectangle((-0.12 * s, 0.18 * s), 0.08 * s, 0.16 * s, fc=DARK, ec="none"),
        Circle((-0.4 * s, -0.3 * s), 0.06 * s, fc=OK, ec="none")._tagged(),
    ]


def cleanroom_shuttle(s):  # enclosed stainless shuttle, HEPA vents, wipe-down shell
    parts = [
        Polygon([[-0.55 * s, -0.42 * s], [0.35 * s, -0.42 * s], [0.6 * s, -0.2 * s], [0.6 * s, 0.2 * s],
                 [0.35 * s, 0.42 * s], [-0.55 * s, 0.42 * s]], fc="#e2e8f0", ec="#475569", lw=1.6),
        Polygon([[-0.42 * s, -0.3 * s], [0.25 * s, -0.3 * s], [0.42 * s, -0.12 * s], [0.42 * s, 0.12 * s],
                 [0.25 * s, 0.3 * s], [-0.42 * s, 0.3 * s]], fc="#f8fafc", ec="#94a3b8", lw=1),
    ]
    for k in range(4):
        parts.append(Rectangle(((-0.34 + 0.1 * k) * s, -0.18 * s), 0.05 * s, 0.36 * s, fc="#94a3b8", ec="none"))
    parts += [Rectangle((0.52 * s, -0.16 * s), 0.06 * s, 0.32 * s, fc="#06b6d4", ec="none"),
              Circle((0.22 * s, 0), 0.08 * s, fc=OK, ec="none")._tagged()]
    return parts


DESIGNS = {
    "tugger": ("A. Tugger AMR with sealed cart", "Low-profile base towing a covered transfer cart", tugger),
    "turtlebot": ("B. Round research base", "TurtleBot-style differential drive, top lidar", turtlebot),
    "tote": ("C. Tote-carrier AMR", "Square base with a sealed, banded GMP tote on top", tote_carrier),
    "mecanum": ("D. Omnidirectional mecanum", "Four mecanum wheels, can strafe into airlocks", mecanum),
    "manipulator": ("E. Mobile manipulator", "AMR base with folded arm for door/tote handling", manipulator),
    "shuttle": ("F. Enclosed cleanroom shuttle", "Stainless wipe-down shell, HEPA vents, no exposed wheels", cleanroom_shuttle),
}


class RobotBody:
    def __init__(self, ax, design="tugger", size=1.8, zorder=6):
        self.ax = ax
        maker = DESIGNS[design][2]
        self.parts = maker(size)
        self.status = []
        for p in self.parts:
            p.set_zorder(zorder)
            ax.add_patch(p)
        self.status = [p for p in self.parts if getattr(p, "_tag", None)]
        self.set_pose(0, 0, 0)

    def set_pose(self, x, y, heading):
        tr = Affine2D().rotate(heading).translate(x, y) + self.ax.transData
        for p in self.parts:
            p.set_transform(tr)

    def set_status_color(self, c):
        for p in self.status:
            p.set_facecolor(c)
