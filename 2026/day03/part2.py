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
    """ "
    1. Parses the grid text and stores all tree coordinates in a set for O(1) lookups.
    2. Iterates over all unique pairs of trees (A and B) considering them as a
       directed side vector v = (dr, dc) of a square.
    3. Computes the two remaining corners (C and D) using a 90-degree vector rotation:
       C = B + (-dc, dr)
       D = A + (-dc, dr)
    4. Verifies if both C and D exist in the tree set.
    5. Divides the final count by 4 to account for each square being detected
       once for each of its four sides.
    """
    # Parse trees coordinates (row, col)
    trees = set()
    for row, line in enumerate(data):
        for col, c in enumerate(line):
            if c == "#":
                trees.add((row, col))

    result = 0
    for (r1, c1), (r2, c2) in combinations(list(trees), 2):
        dr, dc = r2 - r1, c2 - c1

        # First 90-degree rotation
        if (r1 - dc, c1 + dr) in trees and (r2 - dc, c2 + dr) in trees:
            result += 1

        # Second 90-degree rotation
        if (r1 + dc, c1 - dr) in trees and (r2 + dc, c2 - dr) in trees:
            result += 1

    return result // 4


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
