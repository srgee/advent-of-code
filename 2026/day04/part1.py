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
    """
    1. Iterates through each barcode line, stripping any whitespace.
    2. Tests pattern lengths `k` in ascending order (from 1 up to the barcode's length).
    3. For each `k`, checks if the barcode can be formed by repeating a pattern
       of length `k` without contradictions (treating '?' as a wildcard).
       - Each character index `i` maps to position `i % k` in the pattern.
       - If a known color conflicts with a previously assigned color at the same pattern position,
         that `k` is invalid.
    4. As soon as the first valid `k` (which is the minimum due to ascending order)
       is found, adds it to the result and immediately breaks to the next line.
    """
    result = 0
    for line in data:
        line = line.strip()
        if not line:
            continue
        for k in range(1, len(line) + 1):
            rem_map = {}
            possible = True
            for i, char in enumerate(line):
                r = i % k
                if char != "?":
                    if r in rem_map and rem_map[r] != char:
                        possible = False
                        break
                    rem_map[r] = char
            if possible:
                result += k
                break
    return result


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
