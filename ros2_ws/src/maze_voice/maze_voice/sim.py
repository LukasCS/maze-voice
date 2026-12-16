"""A small 2D simulator for the maze robot (no ROS, no Gazebo).

It moves a round differential-drive robot with the speeds the Driver asks for,
measures distances to walls with rays, and refuses moves into a wall. It is a
stand-in for Gazebo when ROS 2 is not installed; it is not a physics engine.
"""
import math

from .controller import Driver
from .maze import Maze

DT = 0.05          # seconds per tick (20 Hz, the same rate the ROS node uses)
RADIUS = 0.15      # robot radius in metres


class SimRobot:
    def __init__(self, maze: Maze, heading: float = 0.0):
        self.maze = maze
        self.x, self.y = maze.cell_center(*maze.start)
        self.th = heading
        self.bumps = 0

    @property
    def pose(self):
        return (self.x, self.y, self.th)

    def sense(self):
        front = self.maze.ray(self.x, self.y, self.th)
        back = self.maze.ray(self.x, self.y, self.th + math.pi)
        left = self.maze.ray(self.x, self.y, self.th + math.pi / 2)
        right = self.maze.ray(self.x, self.y, self.th - math.pi / 2)
        return front, back, left, right

    def step(self, v: float, w: float, dt: float = DT):
        nx = self.x + v * math.cos(self.th) * dt
        ny = self.y + v * math.sin(self.th) * dt
        if self.maze.circle_hits_wall(nx, ny, RADIUS):
            self.bumps += 1
        else:
            self.x, self.y = nx, ny
        self.th = math.atan2(math.sin(self.th + w * dt), math.cos(self.th + w * dt))


def run(commands, maze: Maze = None, max_seconds: float = 300.0, record_every: int = 1):
    """Run a list of commands to completion. Returns a dict with the trajectory and events."""
    maze = maze or Maze()
    robot = SimRobot(maze)
    driver = Driver(maze)
    for c in commands:
        driver.push(c)
    traj = []
    events = []
    t = 0.0
    tick = 0
    while driver.busy() and t < max_seconds:
        front, back, left, right = robot.sense()
        v, w = driver.update(robot.pose, front, back)
        for kind, label in driver.take_events():
            events.append({"t": round(t, 2), "event": kind, "command": label})
        robot.step(v, w)
        if tick % record_every == 0:
            traj.append({"t": round(t, 2), "x": round(robot.x, 4), "y": round(robot.y, 4),
                         "th": round(robot.th, 4), "front": round(front, 3)})
        t += DT
        tick += 1
    for kind, label in driver.take_events():
        events.append({"t": round(t, 2), "event": kind, "command": label})
    end_cell = maze.cell_of(robot.x, robot.y)
    return {
        "trajectory": traj,
        "events": events,
        "seconds": round(t, 2),
        "end_pose": [round(robot.x, 4), round(robot.y, 4), round(robot.th, 4)],
        "end_cell": list(end_cell),
        "reached_goal": tuple(end_cell) == maze.goal,
        "bumps": robot.bumps,
    }
