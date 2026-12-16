Maze Voice - voice-steered maze robot for ROS 2 and Gazebo with offline speech-to-text and a browser version | ROS 2, Gazebo, Python, PocketSphinx, JavaScript

- Built a ROS 2 package (voice node, command node, launch file, Gazebo world generated from the map) whose robot logic lives in a plain Python core covered by 57 automated tests, including a test that the browser copy of the simulator gives the same events and end pose as the Python one.
- Measured offline speech recognition on 156 synthesized commands and raised accuracy from 76 to 128 right (82.1%) by adding a noise floor before decoding, at a median of 30.4 ms per phrase.
- Recorded a voice-driven run of the 2D simulator (19 of 19 spoken commands transcribed right, goal reached with 0 wall bumps) and built a replay page and a live in-browser demo with typed or spoken commands.

Skills proved: ROS 2 package structure (rclpy nodes, topics, launch, ros_gz bridge), Gazebo SDF worlds, differential-drive control, path planning on a grid, offline speech-to-text, testing robot logic without hardware, static web deployment.
