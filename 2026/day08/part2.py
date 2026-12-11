from math import isqrt
from pathlib import Path


def get_input(filename: str) -> list[str]:
    """Read input file and returns a list of text clean lines (removes end of line characters)."""

    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        input_lines = []
        while line := f.readline():
            input_lines.append(line.strip())

    return input_lines


def solve(data):
    """It never builds any part of the string. The final string is the seed followed by chunks
    1, 2, 3, ..., where chunk k is the reversed window [k - 1, 2k - 1) of
    the previous string; any position is therefore traced back hop by hop
    until it lands inside the seed, and each hop shrinks the position from
    p to about 2 * sqrt(2 * p). Reading M letters costs
    O(M * log log start) time and O(1) memory -- a password starting at
    10**14 is answered in milliseconds (the O(L) variant would need about
    100 TB of memory for the same input).
    """
    # Parse input
    input = {}
    for line in data:
        key, sep, value = line.partition(":")
        if sep:
            input[key.strip().lower()] = value.strip()
    input["password start"] = int(input["password start"]) + 100_000_000_000_000
    input["password length"] = int(input["password length"])

    length = len(input["seed"])

    def get_letter_in(p: int) -> str:
        # Trace the position back block by block until it falls inside
        # the seed, then read the letter from the seed itself.
        while p >= length:
            m = p - length
            k = (isqrt(8 * m + 1) - 1) // 2 + 1  # smallest k with k*(k+1)/2 > m
            o = m - k * (k - 1) // 2  # offset inside chunk k
            p = 2 * k - 2 - o  # position in the previous string
        return input["seed"][p]

    start = input["password start"] - 1
    return "".join(get_letter_in(p) for p in range(start, start + input["password length"]))


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
