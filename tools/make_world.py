#!/usr/bin/env python3
"""Write ros2_ws/src/maze_voice/worlds/maze.sdf from the maze text in maze.py.

The world is for Gazebo Harmonic (gz sim 8): walls as boxes, plus a small
differential-drive robot with a 360 degree lidar, spawned at the start cell.

    python3 tools/make_world.py          # write the file
    python3 tools/make_world.py --check  # exit 1 if the file is out of date
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "ros2_ws", "src", "maze_voice")
sys.path.insert(0, PKG)

from maze_voice.maze import Maze  # noqa: E402

OUT = os.path.join(PKG, "worlds", "maze.sdf")
WALL_HEIGHT = 0.3


def wall_boxes(m: Maze):
    """Merge wall cells in each row into long boxes: (x, y, length_x, length_y)."""
    boxes = []
    for r in range(m.rows):
        c = 0
        while c < m.cols:
            if m.is_wall(r, c):
                start = c
                while c < m.cols and m.is_wall(r, c):
                    c += 1
                n = c - start
                x0, y0 = m.cell_center(r, start)
                boxes.append((x0 + (n - 1) * m.cell / 2, y0, n * m.cell, m.cell))
            else:
                c += 1
    return boxes


def robot_sdf(x, y):
    return f"""
    <model name="maze_bot">
      <pose>{x:.3f} {y:.3f} 0.05 0 0 0</pose>
      <link name="chassis">
        <inertial><mass>1.0</mass>
          <inertia><ixx>0.005</ixx><iyy>0.005</iyy><izz>0.008</izz><ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia>
        </inertial>
        <collision name="c"><geometry><cylinder><radius>0.13</radius><length>0.06</length></cylinder></geometry></collision>
        <visual name="v"><geometry><cylinder><radius>0.13</radius><length>0.06</length></cylinder></geometry>
          <material><ambient>0.1 0.4 0.8 1</ambient><diffuse>0.1 0.4 0.8 1</diffuse></material></visual>
        <sensor name="lidar" type="gpu_lidar">
          <pose>0 0 0.06 0 0 0</pose>
          <topic>scan</topic>
          <update_rate>10</update_rate>
          <always_on>true</always_on>
          <lidar>
            <scan><horizontal><samples>360</samples><resolution>1</resolution>
              <min_angle>-3.14159</min_angle><max_angle>3.14159</max_angle></horizontal></scan>
            <range><min>0.08</min><max>3.5</max><resolution>0.01</resolution></range>
          </lidar>
        </sensor>
      </link>
      <link name="caster">
        <pose>-0.09 0 -0.02 0 0 0</pose>
        <inertial><mass>0.05</mass>
          <inertia><ixx>1e-5</ixx><iyy>1e-5</iyy><izz>1e-5</izz><ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia>
        </inertial>
        <collision name="c"><geometry><sphere><radius>0.02</radius></sphere></geometry>
          <surface><friction><ode><mu>0</mu><mu2>0</mu2></ode></friction></surface></collision>
      </link>
      <joint name="caster_joint" type="fixed"><parent>chassis</parent><child>caster</child></joint>
      <link name="left_wheel">
        <pose>0.03 0.11 -0.01 -1.5708 0 0</pose>
        <inertial><mass>0.1</mass>
          <inertia><ixx>5e-5</ixx><iyy>5e-5</iyy><izz>8e-5</izz><ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia>
        </inertial>
        <collision name="c"><geometry><cylinder><radius>0.04</radius><length>0.02</length></cylinder></geometry></collision>
        <visual name="v"><geometry><cylinder><radius>0.04</radius><length>0.02</length></cylinder></geometry></visual>
      </link>
      <link name="right_wheel">
        <pose>0.03 -0.11 -0.01 -1.5708 0 0</pose>
        <inertial><mass>0.1</mass>
          <inertia><ixx>5e-5</ixx><iyy>5e-5</iyy><izz>8e-5</izz><ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia>
        </inertial>
        <collision name="c"><geometry><cylinder><radius>0.04</radius><length>0.02</length></cylinder></geometry></collision>
        <visual name="v"><geometry><cylinder><radius>0.04</radius><length>0.02</length></cylinder></geometry></visual>
      </link>
      <joint name="left_wheel_joint" type="revolute"><parent>chassis</parent><child>left_wheel</child>
        <axis><xyz>0 0 1</xyz><limit><lower>-1e16</lower><upper>1e16</upper></limit></axis></joint>
      <joint name="right_wheel_joint" type="revolute"><parent>chassis</parent><child>right_wheel</child>
        <axis><xyz>0 0 1</xyz><limit><lower>-1e16</lower><upper>1e16</upper></limit></axis></joint>
      <plugin filename="gz-sim-diff-drive-system" name="gz::sim::systems::DiffDrive">
        <left_joint>left_wheel_joint</left_joint>
        <right_joint>right_wheel_joint</right_joint>
        <wheel_separation>0.22</wheel_separation>
        <wheel_radius>0.04</wheel_radius>
        <odom_publish_frequency>20</odom_publish_frequency>
        <topic>/model/maze_bot/cmd_vel</topic>
        <odom_topic>/model/maze_bot/odometry</odom_topic>
      </plugin>
    </model>"""


def build(m: Maze) -> str:
    walls = []
    for i, (x, y, lx, ly) in enumerate(wall_boxes(m)):
        walls.append(f"""
      <link name="wall_{i}">
        <pose>{x:.3f} {y:.3f} {WALL_HEIGHT / 2:.3f} 0 0 0</pose>
        <collision name="c"><geometry><box><size>{lx:.3f} {ly:.3f} {WALL_HEIGHT}</size></box></geometry></collision>
        <visual name="v"><geometry><box><size>{lx:.3f} {ly:.3f} {WALL_HEIGHT}</size></box></geometry>
          <material><ambient>0.6 0.6 0.55 1</ambient><diffuse>0.6 0.6 0.55 1</diffuse></material></visual>
      </link>""")
    gx, gy = m.cell_center(*m.goal)
    sx, sy = m.cell_center(*m.start)
    return f"""<?xml version="1.0"?>
<!-- Written by tools/make_world.py from maze_voice/maze.py. Do not edit by hand. -->
<sdf version="1.9">
  <world name="maze">
    <physics name="1ms" type="ignored"><max_step_size>0.001</max_step_size><real_time_factor>1.0</real_time_factor></physics>
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
    <plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>ogre2</render_engine></plugin>
    <light type="directional" name="sun"><cast_shadows>true</cast_shadows><pose>0 0 10 0 0 0</pose>
      <diffuse>0.8 0.8 0.8 1</diffuse><direction>-0.5 0.1 -0.9</direction></light>
    <model name="ground"><static>true</static>
      <link name="link">
        <collision name="c"><geometry><plane><normal>0 0 1</normal><size>20 20</size></plane></geometry></collision>
        <visual name="v"><geometry><plane><normal>0 0 1</normal><size>20 20</size></plane></geometry>
          <material><ambient>0.85 0.85 0.85 1</ambient><diffuse>0.85 0.85 0.85 1</diffuse></material></visual>
      </link>
    </model>
    <model name="maze_walls"><static>true</static>{''.join(walls)}
    </model>
    <model name="goal_marker"><static>true</static>
      <link name="link"><pose>{gx:.3f} {gy:.3f} 0.001 0 0 0</pose>
        <visual name="v"><geometry><box><size>{m.cell * 0.8:.2f} {m.cell * 0.8:.2f} 0.002</size></box></geometry>
          <material><ambient>0.1 0.7 0.2 1</ambient><diffuse>0.1 0.7 0.2 1</diffuse></material></visual>
      </link>
    </model>{robot_sdf(sx, sy)}
  </world>
</sdf>
"""


def main():
    text = build(Maze())
    if "--check" in sys.argv:
        with open(OUT) as f:
            same = f.read() == text
        print("maze.sdf is up to date" if same else "maze.sdf is out of date: run tools/make_world.py")
        sys.exit(0 if same else 1)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        f.write(text)
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({len(wall_boxes(Maze()))} wall boxes)")


if __name__ == "__main__":
    main()
