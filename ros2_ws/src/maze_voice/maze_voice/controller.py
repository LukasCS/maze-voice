"""Turn a queue of commands into wheel speeds, one tick at a time.

The Driver never touches ROS or a simulator directly. Each tick it is given the
robot pose and the distance to the nearest wall in front and behind, and it
returns a forward speed v (m/s) and a turn rate w (rad/s). The ROS node feeds
it from /odom and /scan; the 2D simulator in sim.py feeds it from maze.py.
"""
from collections import deque
import math

from .commands import Command
from .maze import CELL

HEADINGS = ("east", "north", "west", "south")  # heading index 0..3, theta = index * pi/2


def wrap(a: float) -> float:
    """Angle into (-pi, pi]."""
    while a <= -math.pi:
        a += 2 * math.pi
    while a > math.pi:
        a -= 2 * math.pi
    return a


def heading_index(theta: float) -> int:
    return int(round(wrap(theta) / (math.pi / 2))) % 4


def plan_home(maze, cell, heading: int, target=None):
    """Commands that drive from cell, facing heading, to target (default: the start)."""
    target = target or maze.start
    path = maze.shortest_path(cell, target)
    if path is None or len(path) < 2:
        return []
    deltas = {(0, 1): 0, (-1, 0): 1, (0, -1): 2, (1, 0): 3}  # (drow, dcol) -> heading
    cmds = []
    h = heading
    i = 0
    while i < len(path) - 1:
        step = (path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1])
        want = deltas[step]
        n = 1
        while i + n < len(path) - 1:
            nxt = (path[i + n + 1][0] - path[i + n][0], path[i + n + 1][1] - path[i + n][1])
            if nxt != step:
                break
            n += 1
        turn = (want - h) % 4
        if turn == 1:
            cmds.append(Command("left", 1))
        elif turn == 3:
            cmds.append(Command("right", 1))
        elif turn == 2:
            cmds.append(Command("left", 2))
        cmds.append(Command("forward", n))
        h = want
        i += n
    return cmds


class Driver:
    def __init__(self, maze=None, cell: float = CELL, vmax: float = 0.3, wmax: float = 1.2,
                 stop_distance: float = 0.2):
        self.maze = maze
        self.cell = cell
        self.vmax = vmax
        self.wmax = wmax
        self.stop_distance = stop_distance
        self.queue = deque()
        self.active = None
        self.events = []  # (kind, command label) since the last call to take_events()

    def push(self, cmd: Command, pose=None):
        if cmd.kind == "stop":
            self.queue.clear()
            if self.active is not None:
                self.events.append(("stopped", self.active["cmd"].label()))
            self.active = None
            return
        self.queue.append(cmd)

    def busy(self) -> bool:
        return self.active is not None or bool(self.queue)

    def take_events(self):
        ev, self.events = self.events, []
        return ev

    def _activate(self, pose):
        x, y, th = pose
        while self.queue:
            cmd = self.queue.popleft()
            if cmd.kind == "home":
                if self.maze is None:
                    self.events.append(("ignored", "home (no map)"))
                    continue
                cell = self.maze.cell_of(x, y)
                plan = plan_home(self.maze, cell, heading_index(th))
                self.events.append(("planned", "home: " + ", ".join(c.label() for c in plan) if plan else "home: already there"))
                for c in reversed(plan):
                    self.queue.appendleft(c)
                continue
            base = heading_index(th) * math.pi / 2
            if cmd.kind in ("left", "right"):
                sign = 1 if cmd.kind == "left" else -1
                target = wrap(base + sign * cmd.amount * math.pi / 2)
                self.active = {"cmd": cmd, "heading": target}
            else:
                sign = 1 if cmd.kind == "forward" else -1
                self.active = {"cmd": cmd, "heading": wrap(base), "start": (x, y),
                               "dist": cmd.amount * self.cell, "sign": sign}
            self.events.append(("started", cmd.label()))
            return

    def update(self, pose, front: float, back: float):
        """Return (v, w) for this tick."""
        if self.active is None:
            self._activate(pose)
            if self.active is None:
                return 0.0, 0.0
        x, y, th = pose
        a = self.active
        kind = a["cmd"].kind
        err = wrap(a["heading"] - th)
        if kind in ("left", "right"):
            if abs(err) < 0.003:
                self._finish("done")
                return 0.0, 0.0
            w = max(-self.wmax, min(self.wmax, 3.0 * err))
            if abs(w) < 0.15:
                w = math.copysign(0.15, err)
            return 0.0, w
        sx, sy = a["start"]
        hx, hy = math.cos(a["heading"]), math.sin(a["heading"])
        travelled = ((x - sx) * hx + (y - sy) * hy) * a["sign"]
        remaining = a["dist"] - travelled
        if remaining < 0.002:
            self._finish("done")
            return 0.0, 0.0
        ahead = front if a["sign"] > 0 else back
        if ahead < self.stop_distance:
            self._finish("blocked")
            self.queue.clear()
            return 0.0, 0.0
        v = max(0.05, min(self.vmax, 1.5 * remaining)) * a["sign"]
        w = max(-self.wmax, min(self.wmax, 2.0 * err))
        return v, w

    def _finish(self, how):
        self.events.append((how, self.active["cmd"].label()))
        self.active = None
