import math

from maze_voice.commands import Command as C
from maze_voice.controller import Driver, heading_index, plan_home, wrap
from maze_voice.maze import Maze
from maze_voice.sim import run


def test_maze_has_a_route():
    m = Maze()
    path = m.shortest_path(m.start, m.goal)
    assert path[0] == m.start and path[-1] == m.goal
    assert len(path) == 29


def test_cell_coordinates_round_trip():
    m = Maze()
    for r in range(m.rows):
        for c in range(m.cols):
            assert m.cell_of(*m.cell_center(r, c)) == (r, c)


def test_planned_route_reaches_goal_without_bumps():
    m = Maze()
    r = run(plan_home(m, m.start, 0, m.goal), m)
    assert r["reached_goal"] and r["bumps"] == 0
    assert all(e["event"] != "blocked" for e in r["events"])


def test_robot_ends_centred_in_cells():
    m = Maze()
    r = run([C("forward", 2), C("right"), C("forward", 2)], m)
    x, y, th = r["end_pose"]
    cx, cy = m.cell_center(*r["end_cell"])
    assert abs(x - cx) < 0.01 and abs(y - cy) < 0.01
    assert abs(wrap(th + math.pi / 2)) < 0.005


def test_wall_stops_the_robot_and_clears_the_queue():
    m = Maze()
    r = run([C("forward", 5), C("right"), C("forward", 2)], m)
    kinds = [e["event"] for e in r["events"]]
    assert "blocked" in kinds
    assert r["end_cell"] == [1, 3] and r["bumps"] == 0
    assert kinds.count("started") == 1


def test_go_home_returns_to_start():
    m = Maze()
    to_goal = plan_home(m, m.start, 0, m.goal)
    r = run(to_goal + [C("home")], m)
    assert tuple(r["end_cell"]) == m.start
    assert any(e["event"] == "planned" for e in r["events"])


def test_stop_cancels_everything():
    d = Driver(Maze())
    d.push(C("forward", 3))
    d.push(C("left"))
    d.update((0.75, 3.75, 0.0), 3.0, 3.0)
    d.push(C("stop"))
    assert not d.busy()
    assert ("stopped", "forward 3") in d.take_events()


def test_heading_index():
    assert heading_index(0.01) == 0
    assert heading_index(math.pi / 2) == 1
    assert heading_index(math.pi) == 2
    assert heading_index(-math.pi / 2) == 3


def test_back_uses_the_rear_distance():
    m = Maze()
    r = run([C("forward", 2), C("back", 5)], m)
    assert any(e["event"] == "blocked" and e["command"] == "back 5" for e in r["events"])
    assert tuple(r["end_cell"]) == m.start
