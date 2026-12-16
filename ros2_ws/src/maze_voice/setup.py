from glob import glob

from setuptools import find_packages, setup

package_name = "maze_voice"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
        ("share/" + package_name + "/worlds", glob("worlds/*.sdf")),
        ("share/" + package_name + "/config", glob("config/*.yaml")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="LukasCS",
    maintainer_email="212008074+LukasCS@users.noreply.github.com",
    description="Steer a simulated maze robot in Gazebo by voice, with local speech-to-text.",
    license="MIT",
    entry_points={
        "console_scripts": [
            "command_node = maze_voice.nodes.command_node:main",
            "voice_node = maze_voice.nodes.voice_node:main",
        ],
    },
)
