from pathlib import Path


def get_input(filename: str) -> str:
    """Read input file and returns a list of text clean lines (removes end of line characters)."""

    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        input_lines = []
        while line := f.readline():
            input_lines.append(line.strip())

    return input_lines[0]


def solve(data):
    """Use iterative fixed-point set exploration. It parses each
    raw button instruction into a lambda function. Starting from the initial
    state '0', it continuously applies all available operations to the current
    states. If an operation produces a value exceeding 4 digits (i.e., greater
    than 9999), the operation is ignored and the state remains unchanged.
    The process repeats until no new unique states are discovered, and returns
    the sum of their integer values."""
    # Filter brackets
    data = data.translate({ord("["): "", ord("]"): ""})

    # Parse buttons
    operations = []
    for b in data.split():
        if b.startswith("*"):
            factor = int(b[1:])
            operations.append(lambda s, f=factor: str(int(s) * f))
        elif b.startswith("/"):
            divisor = int(b[1:])
            operations.append(lambda s, d=divisor: str(int(s) // d))
        elif "->" in b:
            a, target = b.split("->")
            operations.append(lambda s, x=a, y=target: s.replace(x, y))
        elif b == "oct":
            operations.append(lambda s: oct(int(s))[2:])
        elif b == "bksp":
            operations.append(lambda s: "0" if len(s) <= 1 else s[:-1])
        else:  # Botón numérico [A]
            digit = b
            operations.append(lambda s, d=digit: d if s == "0" else s + d)

    current_states = {"0"}
    while True:
        next_states = set(current_states)
        for state in current_states:
            for op in operations:
                res = op(state)
                if int(res) > 9999:
                    res = state
                next_states.add(res)

        if next_states == current_states:
            break
        current_states = next_states

    return sum(int(s) for s in current_states)


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
