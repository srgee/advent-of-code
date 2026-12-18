import re
from pathlib import Path

# Matches "acc = acc + X" or "acc = X - acc", each with an optional
# trailing condition "if acc < Y" / "if acc > Y".
_INSTRUCTION_RE = re.compile(
    r"^acc\s*=\s*"
    r"(?:acc\s*\+\s*(?P<add>-?\d+)|(?P<sub>-?\d+)\s*-\s*acc)"
    r"(?:\s+if\s+acc\s*(?P<op>[<>])\s*(?P<threshold>-?\d+))?\s*$"
)

# An instruction is a tuple (kind, value, condition):
#   kind      -> "add" (acc = acc + value) or "reverse_subtract" (acc = value - acc)
#   condition -> None, or ("<" | ">", threshold)
Instruction = tuple[str, int, tuple[str, int] | None]

_INITIAL_ACC: int = 2026


def _condition_holds(condition: tuple[str, int] | None, acc: int) -> bool:
    """Return True when the (optional) condition passes for the current acc."""
    if condition is None:
        return True
    operator, threshold = condition
    return acc < threshold if operator == "<" else acc > threshold


def get_input(filename: str) -> list[str]:
    """Read input file and returns a list of text clean lines (removes end of line characters)."""

    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        input_lines = []
        while line := f.readline():
            input_lines.append(line.strip())

    return input_lines


def solve(data: list[str]):
    # ---- PARSE PROGRAM ----
    program: list[Instruction] = []
    for raw_line in data:
        line = raw_line.strip()
        if not line:
            continue
        match = _INSTRUCTION_RE.match(line)
        if match is None:
            raise ValueError(f"Cannot parse instruction line {raw_line!r}")
        if match.group("add") is not None:
            kind, value = "add", int(match.group("add"))
        else:
            kind, value = "reverse_subtract", int(match.group("sub"))
        condition = None
        if match.group("op") is not None:
            condition = (match.group("op"), int(match.group("threshold")))
        program.append((kind, value, condition))

    # ---- RUN PROGRAM ----
    acc = _INITIAL_ACC
    for kind, value, condition in program:
        if not _condition_holds(condition, acc):
            continue
        if kind == "add":
            acc += value
        else:  # reverse_subtract: acc = value - acc
            acc = value - acc

    return acc


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
