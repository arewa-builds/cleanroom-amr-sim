"""Facility layout: a simplified GMP (Good Manufacturing Practice) cleanroom suite.

Grid convention: grid[y, x]. One cell = 0.5 m. One simulation step = 1 s
(robot speed 0.5 m/s). These are illustrative assumptions, not site data.
"""
from dataclasses import dataclass, field
import numpy as np

WALL, GRADE_D, GRADE_C, GRADE_B, GRADE_A, MAL, PAL = range(7)

CELL_NAMES = {
    WALL: "Wall", GRADE_D: "Grade D", GRADE_C: "Grade C", GRADE_B: "Grade B",
    GRADE_A: "Grade A (isolator)", MAL: "MAL (Material Airlock)",
    PAL: "PAL (Personnel Airlock)",
}
GRADES = {GRADE_D: "D", GRADE_C: "C", GRADE_B: "B", GRADE_A: "A"}

WIDTH, HEIGHT = 48, 28


@dataclass
class Airlock:
    name: str
    kind: int            # MAL or PAL
    x: int               # passable column
    y0: int              # first row (inclusive)
    y1: int              # last row (inclusive)
    connects: tuple      # (lower grade, upper grade)

    @property
    def cells(self):
        return [(self.x, y) for y in range(self.y0, self.y1 + 1)]

    @property
    def center(self):
        return (self.x, (self.y0 + self.y1) // 2)


@dataclass
class Facility:
    grid: np.ndarray
    airlocks: dict = field(default_factory=dict)
    start: tuple = (21, 3)        # Grade D warehouse dispatch point
    goal: tuple = (16, 25)        # Grade B staging point next to the isolator

    def cell(self, xy):
        x, y = xy
        return int(self.grid[y, x])

    def in_bounds(self, xy):
        x, y = xy
        return 0 <= x < self.grid.shape[1] and 0 <= y < self.grid.shape[0]

    def airlock_at(self, xy):
        for al in self.airlocks.values():
            if xy in al.cells:
                return al
        return None


def build_facility() -> Facility:
    g = np.full((HEIGHT, WIDTH), WALL, dtype=int)
    g[0:9, 1:47] = GRADE_D            # warehouse / corridor
    g[12:20, 1:47] = GRADE_C          # compounding and prep
    g[23:27, 6:44] = GRADE_B          # fill-finish background zone
    g[24:27, 28:37] = GRADE_A         # isolator, never entered by the robot

    airlocks = {
        "MAL-1": Airlock("MAL-1", MAL, 9, 9, 11, (GRADE_D, GRADE_C)),
        "PAL-1": Airlock("PAL-1", PAL, 20, 9, 11, (GRADE_D, GRADE_C)),
        "MAL-2": Airlock("MAL-2", MAL, 40, 9, 11, (GRADE_D, GRADE_C)),
        "PAL-2": Airlock("PAL-2", PAL, 18, 20, 22, (GRADE_C, GRADE_B)),
        "MAL-3": Airlock("MAL-3", MAL, 7, 20, 22, (GRADE_C, GRADE_B)),
    }
    for al in airlocks.values():
        for (x, y) in al.cells:
            g[y, x] = al.kind
    return Facility(grid=g, airlocks=airlocks)
