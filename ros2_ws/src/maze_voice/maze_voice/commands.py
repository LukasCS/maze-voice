"""Turn a spoken or typed phrase into a robot command.

Pure Python, no ROS. The same rules are written again in site/sim.js for the
browser, and tests/test_parity.py checks that both give the same answers.
"""
from dataclasses import dataclass
from typing import Optional

NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9,
    # common mis-hearings of short number words
    "to": 2, "too": 2, "for": 4, "won": 1,
}

KINDS = ("forward", "back", "left", "right", "stop", "home")

# words a recognizer may return for each command
SYNONYMS = {
    "forward": "forward", "forwards": "forward", "ahead": "forward", "go": "forward",
    "back": "back", "backward": "back", "backwards": "back", "reverse": "back",
    "left": "left",
    "right": "right",
    "stop": "stop", "halt": "stop", "wait": "stop",
    "home": "home",
}

MAX_CELLS = 9


@dataclass(frozen=True)
class Command:
    kind: str          # one of KINDS
    amount: int = 1    # cells for forward/back, quarter turns for left/right

    def to_dict(self):
        return {"kind": self.kind, "amount": self.amount}

    def label(self):
        if self.kind in ("forward", "back"):
            return f"{self.kind} {self.amount}"
        if self.kind in ("left", "right") and self.amount != 1:
            return f"{self.kind} x{self.amount}"
        return self.kind


def _number(word: str) -> Optional[int]:
    if word.isdigit():
        n = int(word)
        return n if 1 <= n <= MAX_CELLS else None
    return NUMBER_WORDS.get(word)


def parse(text: str) -> Optional[Command]:
    """Return the first command found in the phrase, or None.

    "forward two" -> forward 2, "turn left" -> left 1, "go home" -> home,
    "please go forward 3 cells" -> forward 3. "go" alone means forward.
    """
    words = [w.strip(".,!?;:") for w in text.lower().split()]
    words = [w for w in words if w]
    for i, w in enumerate(words):
        kind = SYNONYMS.get(w)
        if kind is None:
            continue
        if w == "go":
            # "go home", "go back", "go left" -> let the next word decide
            if i + 1 < len(words) and words[i + 1] in SYNONYMS and words[i + 1] != "go":
                continue
            kind = "forward"
        amount = 1
        if kind in ("forward", "back", "left", "right"):
            for nxt in words[i + 1:i + 3]:
                n = _number(nxt)
                if n is not None:
                    amount = n
                    break
            if kind in ("left", "right"):
                amount = min(amount, 3)
        return Command(kind, amount)
    return None


def jsgf_grammar() -> str:
    """A JSGF grammar with exactly the phrases the robot understands.

    Used by PocketSphinx so it only chooses between valid commands.
    """
    nums = " | ".join(["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"])
    return (
        "#JSGF V1.0;\n"
        "grammar robot;\n"
        "public <cmd> = [go] forward [<num>] | [go] back [<num>] | [turn] left | [turn] right"
        " | stop | go home;\n"
        f"<num> = {nums};\n"
    )


def vosk_phrases() -> list:
    """The phrase list Vosk takes as its restricted vocabulary."""
    nums = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
    phrases = ["forward", "back", "left", "right", "turn left", "turn right", "stop", "go home"]
    phrases += [f"forward {n}" for n in nums] + [f"back {n}" for n in nums]
    return phrases + ["[unk]"]
