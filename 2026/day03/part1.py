from itertools import combinations
from pathlib import Path


def get_input(filename: str) -> list[str]:
    """Read input file and returns a list of text clean lines (removes end of line characters)."""

    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        input_lines = []
        while line := f.readline():
            input_lines.append(line.strip())

    return input_lines


def solve(data: list[str]) -> int:
    # Parse trees coordinates (row, col)
    trees = set()
    for row, line in enumerate(data):
        for col, c in enumerate(line):
            if c == "#":
                trees.add((row, col))

    # Count squares by exploring all possible pair of coordinates
    result = 0
    for (r1, c1), (r2, c2) in combinations(sorted(list(trees)), 2):
        if all((abs(r2 - r1) == abs(c2 - c1), r1 < r2, c1 < c2, (r1, c2) in trees, (r2, c1) in trees)):
            result += 1

    return result


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
