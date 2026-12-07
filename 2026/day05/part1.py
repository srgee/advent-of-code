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
    """Iterative set-based state exploration (similar to Breadth-First Search). It parses each raw button instruction
    into a lambda function representing its effect on the string representation of the screen. Starting from
    the initial state '0', it iteratively applies all available operations up to 'max_presses' times,
    accumulates all unique resulting states, and returns the sum of their integer values."""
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

    # Search of possible states
    current_states = {"0"}
    max_clics = 3
    for _ in range(max_clics):
        next_states = set(current_states)
        for state in current_states:
            for op in operations:
                next_states.add(op(state))
        current_states = next_states

    return sum(int(s) for s in current_states)


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
