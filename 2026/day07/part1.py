import re
from pathlib import Path

_AT_RULE = re.compile(r"^(\w+)\s+is\s+at\s+(-?\d+)\s*,\s*(-?\d+)$")
_FROM_RULE = re.compile(r"^(\w+)\s+is\s+([+-]?\d+)\s*,\s*([+-]?\d+)\s+from\s+(\w+)$")
_BETWEEN_RULE = re.compile(r"^(\w+)\s+is\s+between\s+(\w+)\s+and\s+(\w+)$")


def get_input(filename: str) -> list[str]:
    """Read input file and returns a list of text clean lines (removes end of line characters)."""

    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        input_lines = []
        while line := f.readline():
            input_lines.append(line.strip())

    return input_lines


def solve(data):
    """
    The definitions form a dependency graph between location names, so the
    problem is solved with lazy, memoised, recursive resolution:

    1. PARSE. Every non-blank line is matched against the three instruction
       formats with regular expressions and stored in a dictionary `rules`
       that maps each location name to a small rule tuple: its kind
       ("at" / "from" / "between"), its numeric parameters, and the names of
       the locations it depends on. Lines that match none of the three
       formats cannot influence any well-formed definition, so they are
       treated as noise and skipped.

    2. RESOLVE. To obtain the coordinates of the target, `resolve(name)` is
       called recursively:
         * "at"      -> the stored pair is returned immediately.
         * "from"    -> the reference location is resolved first, then the
                        offset (DX, DY) is added component-wise.
         * "between" -> both endpoints are resolved first, and their exact
                        midpoint ((x1 + x2) // 2, (y1 + y2) // 2) is
                        returned.
       Only the locations that the target transitively depends on are ever
       resolved, which is exactly what makes the mass of unrelated
       instructions harmless (e.g. "G is +0,-0 from H" is never even looked
       at unless something on the target's dependency chain needs G). Every
       computed pair is cached in `memo`, so each location is evaluated
       exactly once and the whole computation is linear in the number of
       involved locations.
    """
    rules = {}
    for raw_line in data:
        line = raw_line.strip()
        if not line:
            continue
        if m := _AT_RULE.match(line):
            rules[m[1]] = ("at", (int(m[2]), int(m[3])), ())
        elif m := _FROM_RULE.match(line):
            rules[m[1]] = ("from", (int(m[2]), int(m[3])), (m[4],))
        elif m := _BETWEEN_RULE.match(line):
            rules[m[1]] = ("between", None, (m[2], m[3]))
        # Lines matching none of the three formats are unrelated noise and
        # are ignored: they can never affect a well-formed answer.

    memo = {}
    in_progress = set()  # names currently being resolved (cycle guard)

    def resolve(name: str) -> tuple[int, int]:
        """Return the coordinates of `name`, resolving its dependencies first."""
        if name in memo:
            return memo[name]
        if name not in rules:
            raise KeyError(f"location {name!r} is required but never defined")
        if name in in_progress:
            raise ValueError(f"circular definition involving {name!r}")
        in_progress.add(name)
        try:
            kind, value, deps = rules[name]
            dep_positions = [resolve(dep) for dep in deps]
            if kind == "at":
                pos = value
            elif kind == "from":
                x, y = dep_positions[0]
                pos = (x + value[0], y + value[1])
            else:  # kind == "between": exact midpoint of the two endpoints
                (ax, ay), (bx, by) = dep_positions
                if (ax + bx) % 2 or (ay + by) % 2:
                    raise ValueError(f"{name!r} is between two locations whose midpoint has non-integer coordinates")
                pos = ((ax + bx) // 2, (ay + by) // 2)
        finally:
            in_progress.discard(name)
        memo[name] = pos
        return pos

    return resolve("SHOVEL")


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
