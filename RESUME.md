Maze Voice - voice-steered maze robot in ROS 2 Jazzy and Gazebo Harmonic with offline speech-to-text, plus a browser version | ROS 2, Gazebo, Python, PocketSphinx, Docker, JavaScript

- Built a ROS 2 package (voice node, command node, launch file, Gazebo world generated from the map) and ran it headless in Gazebo Harmonic: 19 of 19 synthesized spoken commands transcribed right by the voice node, and the robot reached the goal in 88.85 simulated seconds with 0 blocked moves.
- Measured offline speech recognition on 156 synthesized commands and raised accuracy from 76 to 128 right (82.1%) by adding a noise floor before decoding, at a median of 30.4 ms per phrase.
- Automated the Gazebo run in Docker with a scripted speaker that logs poses, lidar distances and transcripts, and built replay pages for the Gazebo run and the 2D simulator plus a live in-browser demo, with 66 automated tests on the robot logic and the recorded logs.

Skills proved: ROS 2 package structure (rclpy nodes, topics, parameters, launch arguments, ros_gz bridge), Gazebo SDF worlds and headless simulation, differential-drive control, path planning on a grid, offline speech-to-text, testing robot logic without hardware, Docker, static web deployment.
