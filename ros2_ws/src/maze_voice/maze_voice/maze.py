"""The maze: a grid of square cells, walls are '#'.

World coordinates are in metres with y pointing up (the same as Gazebo):
cell (row 0, col 0) is the top-left of the map text, and its centre is at
x = CELL/2, y = (rows - 1) * CELL + CELL/2.
"""
from collections import deque
import math

CELL = 0.5  # metres per cell

# S = start, G = goal. The same map is in site/sim.js and in worlds/maze.sdf
# (tools/make_world.py writes the SDF from this text).
MAZE_TEXT = """\
#########
#S..#...#
###.#.#.#
#...#.#.#
#.###.#.#
#...#.#.#
#.#.#.#.#
#.#...#G#
#########
"""


class Maze:
    def __init__(self, text: str = MAZE_TEXT, cell: float = CELL):
        rows = [r for r in text.splitlines() if r.strip()]
        width = max(len(r) for r in rows)
        self.grid = [r.ljust(width, "#") for r in rows]
        self.rows = len(self.grid)
        self.cols = width
        self.cell = cell
        self.start = self._find("S")
        self.goal = self._find("G")

    def _find(self, ch):
        for r, line in enumerate(self.grid):
            c = line.find(ch)
            if c >= 0:
                return (r, c)
        raise ValueError(f"no {ch} in maze")

    def is_wall(self, r: int, c: int) -> bool:
        if r < 0 or c < 0 or r >= self.rows or c >= self.cols:
            return True
        return self.grid[r][c] == "#"

    def cell_center(self, r: int, c: int):
        return (c * self.cell + self.cell / 2, (self.rows - 1 - r) * self.cell + self.cell / 2)

    def cell_of(self, x: float, y: float):
        c = int(math.floor(x / self.cell))
        r = self.rows - 1 - int(math.floor(y / self.cell))
        return (r, c)

    def walls(self):
        """Every wall cell as (row, col)."""
        return [(r, c) for r in range(self.rows) for c in range(self.cols) if self.grid[r][c] == "#"]

    def circle_hits_wall(self, x: float, y: float, radius: float) -> bool:
        r0, c0 = self.cell_of(x, y)
        for r in range(r0 - 1, r0 + 2):
            for c in range(c0 - 1, c0 + 2):
                if not self.is_wall(r, c):
                    continue
                # the wall square in world coordinates
                x0 = c * self.cell
                y0 = (self.rows - 1 - r) * self.cell
                nx = min(max(x, x0), x0 + self.cell)
                ny = min(max(y, y0), y0 + self.cell)
                if (x - nx) ** 2 + (y - ny) ** 2 < radius * radius:
                    return True
        return False

    def ray(self, x: float, y: float, theta: float, max_range: float = 3.0, step: float = 0.005) -> float:
        """Distance to the nearest wall along a direction, by small steps."""
        dx, dy = math.cos(theta), math.sin(theta)
        n = int(max_range / step)
        for i in range(1, n + 1):
            d = i * step
            r, c = self.cell_of(x + dx * d, y + dy * d)
            if self.is_wall(r, c):
                return d
        return max_range

    def shortest_path(self, a, b):
        """Cells from a to b (both included) by breadth-first search, or None."""
        prev = {a: None}
        q = deque([a])
        while q:
            cur = q.popleft()
            if cur == b:
                break
            r, c = cur
            for nb in ((r - 1, c), (r, c + 1), (r + 1, c), (r, c - 1)):
                if nb not in prev and not self.is_wall(*nb):
                    prev[nb] = cur
                    q.append(nb)
        if b not in prev:
            return None
        path = [b]
        while path[-1] != a:
            path.append(prev[path[-1]])
        return path[::-1]
