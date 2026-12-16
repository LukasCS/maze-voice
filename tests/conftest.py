import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ros2_ws", "src", "maze_voice"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
