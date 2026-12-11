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
    """Loop runs long enough to contain the password. Each step appends a slice of characters, reversed to the password.
    After step N the string holds `len(seed) + N * (N + 1) / 2` letters, so reaching a final position L
    takes O(sqrt(L)) steps; since every step re-copies the whole string, the total cost is O(L^1.5) character copies,
    which is fast for moderate positions.

    `generar_password_rapido` is an O(L) variant for very large positions. It never materialises
    the full string: it stores the string as the list of blocks appended so far (`bloques`, where `inicios[i]` is the
    0-indexed offset of block i). On each step it reads only the window
    [paso - 1, 2 * paso - 1) across the previous blocks -- located with
    `bisect_right` over `inicios` -- and reverses it. Reversing a
    concatenation reverses both the order of the pieces and each piece, so
    `ventana[::-1]` is exactly the block the algorithm must append. The
    password is finally assembled the same way, touching only the requested
    positions.
    """
    # Parse input
    input = {}
    for line in data:
        key, sep, value = line.partition(":")
        if sep:
            input[key.strip().lower()] = value.strip()

    char_sequence = input["seed"]
    end_idx = int(input["password start"]) + int(input["password length"]) - 1  # Last 1-indexed position needed
    step = 1
    while len(char_sequence) < end_idx:
        char_sequence += char_sequence[step - 1 : 2 * step - 1][::-1]
        step += 1

    return char_sequence[
        int(input["password start"]) - 1 : int(input["password start"]) - 1 + int(input["password length"])
    ]


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
