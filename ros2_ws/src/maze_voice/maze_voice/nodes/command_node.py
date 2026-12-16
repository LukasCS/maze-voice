"""ROS 2 node: voice text in, wheel speeds out.

Subscribes
  voice_text  std_msgs/String       what the voice node heard (or text typed with `ros2 topic pub`)
  odom        nav_msgs/Odometry     robot pose from Gazebo's diff-drive plugin
  scan        sensor_msgs/LaserScan 360 degree lidar, used for the front and back distance
Publishes
  cmd_vel       geometry_msgs/Twist at 20 Hz
  voice_events  std_msgs/String     "started forward 2", "blocked forward 3", ...

The decisions are made by maze_voice.controller.Driver, the same code the 2D
simulator and the tests use.
"""
import math

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String

from maze_voice.commands import parse
from maze_voice.controller import Driver
from maze_voice.maze import Maze


def yaw_from_quaternion(q) -> float:
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def sector_min(scan: LaserScan, centre: float, half_width: float) -> float:
    best = float("inf")
    for i, r in enumerate(scan.ranges):
        a = scan.angle_min + i * scan.angle_increment
        d = math.atan2(math.sin(a - centre), math.cos(a - centre))
        if abs(d) <= half_width and scan.range_min <= r <= scan.range_max:
            best = min(best, r)
    return best


class CommandNode(Node):
    def __init__(self):
        super().__init__("maze_voice_command")
        self.maze = Maze()
        # odometry starts at (0, 0) where the robot was spawned: the start cell
        self.origin = self.maze.cell_center(*self.maze.start)
        self.driver = Driver(self.maze)
        self.pose = None
        self.front = self.back = float("inf")
        self.cmd_pub = self.create_publisher(Twist, "cmd_vel", 10)
        self.event_pub = self.create_publisher(String, "voice_events", 10)
        self.create_subscription(String, "voice_text", self.on_text, 10)
        self.create_subscription(Odometry, "odom", self.on_odom, 10)
        self.create_subscription(LaserScan, "scan", self.on_scan, 10)
        self.create_timer(0.05, self.tick)

    def on_text(self, msg: String):
        cmd = parse(msg.data)
        if cmd is None:
            self.say(f"not understood: {msg.data!r}")
            return
        self.say(f"heard {cmd.label()}")
        self.driver.push(cmd)

    def on_odom(self, msg: Odometry):
        p = msg.pose.pose
        self.pose = (self.origin[0] + p.position.x, self.origin[1] + p.position.y,
                     yaw_from_quaternion(p.orientation))

    def on_scan(self, msg: LaserScan):
        self.front = sector_min(msg, 0.0, math.radians(10))
        self.back = sector_min(msg, math.pi, math.radians(10))

    def tick(self):
        if self.pose is None:
            return
        v, w = self.driver.update(self.pose, self.front, self.back)
        for kind, label in self.driver.take_events():
            self.say(f"{kind} {label}")
        t = Twist()
        t.linear.x = float(v)
        t.angular.z = float(w)
        self.cmd_pub.publish(t)

    def say(self, text: str):
        self.get_logger().info(text)
        self.event_pub.publish(String(data=text))


def main():
    rclpy.init()
    node = CommandNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.cmd_pub.publish(Twist())
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
