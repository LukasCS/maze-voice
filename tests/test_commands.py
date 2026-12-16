import pytest

from maze_voice.commands import Command, jsgf_grammar, parse, vosk_phrases


@pytest.mark.parametrize("text,kind,amount", [
    ("forward", "forward", 1),
    ("forward two", "forward", 2),
    ("Forward 3!", "forward", 3),
    ("please go forward four cells", "forward", 4),
    ("go", "forward", 1),
    ("go two", "forward", 2),
    ("back", "back", 1),
    ("go back one", "back", 1),
    ("reverse two", "back", 2),
    ("turn left", "left", 1),
    ("right", "right", 1),
    ("turn right two", "right", 2),
    ("left nine", "left", 3),
    ("stop", "stop", 1),
    ("halt", "stop", 1),
    ("go home", "home", 1),
    ("forward to", "forward", 2),
])
def test_parse(text, kind, amount):
    assert parse(text) == Command(kind, amount)


@pytest.mark.parametrize("text", ["", "hello there", "nothing to do", "turn", "ten"])
def test_not_understood(text):
    assert parse(text) is None


def test_numbers_outside_range_are_ignored():
    assert parse("forward 12") == Command("forward", 1)


def test_every_grammar_phrase_parses():
    for p in vosk_phrases():
        if p != "[unk]":
            assert parse(p) is not None, p
    g = jsgf_grammar()
    assert g.startswith("#JSGF V1.0;") and "go home" in g and "nine" in g


def test_labels():
    assert Command("forward", 3).label() == "forward 3"
    assert Command("left", 1).label() == "left"
    assert Command("left", 2).label() == "left x2"
