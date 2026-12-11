from pathlib import Path

# Base print time, in microseconds, of each trace shape.
BASE_PRINT_TIME = {"|": 2, "-": 3, "F": 5, "7": 7, "L": 11, "J": 13}

# Direction name -> (row delta, column delta) of the neighbouring tile.
DELTAS = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}

# Opposite direction, i.e. the direction a neighbour needs in order to
# point back at us.
OPPOSITE = {"U": "D", "D": "U", "L": "R", "R": "L"}

# The two directions each trace shape connects to.
SHAPE_DIRS = {
    "|": frozenset("UD"),
    "-": frozenset("LR"),
    "F": frozenset("DR"),
    "7": frozenset("DL"),
    "L": frozenset("UR"),
    "J": frozenset("UL"),
}


def get_input(filename: str) -> list[str]:
    """Read input file and returns a list of text clean lines (removes end of line characters)."""

    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        input_lines = []
        while line := f.readline():
            input_lines.append(line.strip())

    return input_lines


def solve(data: list[str]):
    """Every trace, known or damaged, connects to exactly two of its four
    neighbours, and a connection is only real when both tiles point at each
    other.  Each damaged tile starts with all six shapes as candidates,
    which are then pruned with three local rules, re-evaluated over the
    whole board until a fixed point is reached:

    1. Edge / obstruction: a tile can never connect towards the board edge
       or towards a '#' tile, so shapes using such a direction are dropped.
    2. Forced connection: if an already-known neighbouring trace reaches
       this tile (its shape points back at it), the wire between them is
       mutual, so this tile is forced to connect towards that neighbour;
       shapes lacking that direction are dropped.
    3. Dead end: if an already-known neighbouring trace does *not* reach
       this tile, this tile cannot send a connection towards it either,
       because the two wire ends would not meet; shapes using that
       direction are dropped.

    Whenever a damaged tile is reduced to a single viable shape it is
    soldered in; it immediately becomes "known" and its own two connections
    constrain its neighbours again (rules 2 and 3), triggering further
    deductions on the next sweep.  Damaged tiles that still have several
    candidates when the loop stabilises are left untouched and add no cost.
    """
    # Parse input data
    board = [list(line) for line in data]
    height = len(board)

    # Tiles whose shape is already certain (intact traces, later also the
    # deduced ones) and damaged tiles with their current candidate shapes.
    known = {}  # (row, col) -> shape
    pending = {}  # (row, col) -> set of still-possible shapes
    for r in range(height):
        for c, ch in enumerate(board[r]):
            if ch in SHAPE_DIRS:
                known[(r, c)] = ch
            elif ch == ".":
                pending[(r, c)] = set(SHAPE_DIRS)
            # anything else ('#') is an obstruction and is simply ignored

    # Constraint propagation: keep sweeping until no candidate set changes.
    changed = True
    while changed:
        changed = False
        for tile in list(pending):
            r, c = tile
            forced = set()  # connections this tile cannot avoid making
            possible = set()  # directions a connection could still exist in
            for d, (dr, dc) in DELTAS.items():
                nr, nc = r + dr, c + dc
                if not (0 <= nr < height and 0 <= nc < len(board[nr])):
                    continue  # rule 1: off the board
                if board[nr][nc] == "#":
                    continue  # rule 1: obstruction
                reaches_back = OPPOSITE[d]
                neighbour = (nr, nc)
                if neighbour in known:
                    if reaches_back in SHAPE_DIRS[known[neighbour]]:
                        # rule 2: the neighbouring trace is joined to us.
                        forced.add(d)
                        possible.add(d)
                    # else rule 3: that known trace does not reach us, so
                    # we cannot send a connection towards it either.
                else:
                    # Damaged neighbour: its shape is unknown, so it might
                    # still point back at us.
                    possible.add(d)

            # A shape is viable when it uses every forced direction and
            # only possible directions.
            viable = {shape for shape, dirs in SHAPE_DIRS.items() if forced <= dirs <= possible}

            if len(viable) == 1:
                # Unique candidate: solder the trace in.  It now counts as
                # known and will constrain its neighbours on the next pass.
                shape = viable.pop()
                board[r][c] = shape
                known[tile] = shape
                del pending[tile]
                changed = True
            elif viable and viable != pending[tile]:
                # Candidates shrank without becoming unique: remember it so
                # neighbouring tiles can prune against the smaller set.
                pending[tile] = viable
                changed = True
            # An empty candidate set cannot occur in well-formed inputs.

    # Price every known trace: base time times its position factor, which
    # is 1 plus the tiles above it plus 1000 per tile to its left.
    return sum(BASE_PRINT_TIME[shape] * (1 + r + 1000 * c) for (r, c), shape in known.items())


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    assert solve(["F-7", "|#|", "L-J"]) == 50104
    print(f"Solution: {solve(get_input('input.txt'))}")
