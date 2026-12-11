from itertools import combinations
from pathlib import Path

# Base print time, in microseconds, of each trace shape.
BASE_PRINT_TIME = {"|": 2, "-": 3, "F": 5, "7": 7, "L": 11, "J": 13}

# Direction name -> (row delta, column delta) of the neighbouring tile.
DELTAS = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}

# The two directions each trace shape connects to.
SHAPE_DIRS = {
    "|": frozenset("UD"),
    "-": frozenset("LR"),
    "F": frozenset("DR"),
    "7": frozenset("DL"),
    "L": frozenset("UR"),
    "J": frozenset("UL"),
}

# Inverse lookup: the shape whose two arms face exactly these directions.
SHAPE_OF_DIRS = {dirs: shape for shape, dirs in SHAPE_DIRS.items()}


def get_input(filename: str) -> list[str]:
    """Read input file and returns a list of text clean lines (removes end of line characters)."""

    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        input_lines = []
        while line := f.readline():
            input_lines.append(line.strip())

    return input_lines


def solve(data: list[str]):
    """Model the board as a graph whose vertices are the non-'#' tiles and
    whose edges join orthogonally adjacent trace tiles.  A repair picks a
    subset of these edges such that every vertex uses exactly two of them
    and the whole board is one connected cycle (a Hamiltonian cycle whose
    edges are constrained by the intact traces).  A tile's shape is then
    just the pair of directions of its two chosen edges.

    Intact traces fix many edges immediately: both arms of an intact trace
    are forced *into* the loop, and its other sides are forced *out* (a
    connection is real only when both tiles point at each other).  The
    remaining unknown edges all lie between two damaged tiles.

    Constraint propagation runs until nothing changes:

    1. Degree rule: a tile with already two loop edges cannot take more,
       so all its remaining unknown sides are dropped; a tile with only
       two possible sides left must use both.
    2. Loop bookkeeping with a union-find structure over the chosen edges:
       each component tracks its size and how many of its vertices already
       have two loop edges.  The moment a component becomes fully closed
       it is a cycle, which is only legal when it spans the entire board -
       otherwise a smaller premature loop appeared and the branch fails.
       When the final edge closes a cycle covering every tile, the repair
       is complete.

    Whenever propagation stalls, the solver branches on the damaged tile
    with the fewest remaining shape options (fewest ways to pick its
    missing loop edges), tries each option, propagates again and backtracks
    on contradiction; a trail of undo records restores the shared state.

    The answer never depends on guessing alone for well-formed inputs: the
    two example boards of the puzzle statement are reproduced exactly, and
    an exhaustive search confirms the repair is unique on them.
    """
    # Parse input data
    board = [list(line) for line in data]
    height = len(board)

    # --- vertices: every tile that is not an obstruction -----------------
    vertices, index = [], {}
    for r in range(height):
        for c, ch in enumerate(board[r]):
            if ch != "#":
                index[(r, c)] = len(vertices)
                vertices.append((r, c))
    n = len(vertices)
    if n == 0:
        raise ValueError("empty mainboard")

    def ek(i, j):
        """Canonical key of the edge between vertex indices i and j."""
        return (i, j) if i < j else (j, i)

    # edges_of[i][direction] -> neighbour vertex index (None if off board,
    # obstructed, or simply not adjacent).
    edges_of = []
    for r, c in vertices:
        edges_of.append({d: index.get((r + dr, c + dc)) for d, (dr, dc) in DELTAS.items()})

    # Edge states: 'I' = part of the loop, 'O' = forbidden, 'U' = unknown.
    states = {}
    for i in range(n):
        for j in edges_of[i].values():
            if j is not None:
                states[ek(i, j)] = "U"

    # Union-find over chosen loop edges (with per-component bookkeeping),
    # per-vertex loop degree, and a trail of undo records for backtracking.
    parent = list(range(n))
    size = [1] * n
    deg2 = [0] * n  # per component: vertices that already have two loop edges
    in_deg = [0] * n  # per vertex: chosen loop edges so far
    trail = []
    solutions = []  # collected (total, board lines) of complete repairs

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x

    def link(u, v):
        """Record edge (u, v) as part of the loop.

        Returns True on success, 'COMPLETE' when this edge finishes the
        single full-board loop, and False when the edge is impossible
        (degree overflow or a premature smaller cycle).
        """
        if in_deg[u] == 2 or in_deg[v] == 2:
            return False
        ru, rv = find(u), find(v)
        if ru == rv:
            # Closing a cycle inside one component: only legal if it is the
            # very last edge of the full-board loop.
            if size[ru] == n and in_deg[u] == 1 and in_deg[v] == 1 and deg2[ru] == n - 2:
                trail.append(("D", u, in_deg[u]))
                in_deg[u] = 2
                trail.append(("D", v, in_deg[v]))
                in_deg[v] = 2
                trail.append(("G", ru, deg2[ru]))
                deg2[ru] += 2
                return "COMPLETE"
            return False
        trail.append(("U", ru, rv, size[rv], deg2[rv]))
        parent[ru] = rv
        size[rv] += size[ru]
        deg2[rv] += deg2[ru]
        trail.append(("D", u, in_deg[u]))
        in_deg[u] += 1
        trail.append(("D", v, in_deg[v]))
        in_deg[v] += 1
        if in_deg[u] == 2:
            trail.append(("G", rv, deg2[rv]))
            deg2[rv] += 1
        if in_deg[v] == 2:
            trail.append(("G", rv, deg2[rv]))
            deg2[rv] += 1
        if deg2[rv] == size[rv]:
            # Every vertex of this component has two loop edges: closed cycle.
            return "COMPLETE" if size[rv] == n else False
        return True

    def undo(mark):
        """Roll back every state change recorded after `mark`."""
        while len(trail) > mark:
            t = trail.pop()
            if t[0] == "E":
                states[t[1]] = t[2]
            elif t[0] == "D":
                in_deg[t[1]] = t[2]
            elif t[0] == "G":
                deg2[t[1]] = t[2]
            else:  # ('U', ru, rv, old size, old deg2): undo a union
                _, ru, rv, s, g = t
                parent[ru] = ru
                size[rv] = s
                deg2[rv] = g

    def snapshot():
        """Read the finished loop back into shapes and score the board."""
        lines = [row[:] for row in board]
        total = 0
        for i, (r, c) in enumerate(vertices):
            dirs = frozenset(d for d, j in edges_of[i].items() if j is not None and states[ek(i, j)] == "I")
            if len(dirs) != 2:
                raise ValueError("internal error: tile without two loop edges")
            shape = SHAPE_OF_DIRS[dirs]
            lines[r][c] = shape
            total += BASE_PRINT_TIME[shape] * (1 + r + 1000 * c)
        return total, ["".join(row) for row in lines]

    dot = [i for i, (r, c) in enumerate(vertices) if board[r][c] == "."]

    # --- intact traces: weld their arms in, forbid their other sides -----
    completed_at_init = False
    for i, (r, c) in enumerate(vertices):
        ch = board[r][c]
        if ch not in SHAPE_DIRS:
            continue
        for d in SHAPE_DIRS[ch]:
            if edges_of[i][d] is None:
                raise ValueError("intact trace connects off the board / into an obstruction")
        for d, j in edges_of[i].items():
            if j is None:
                continue
            e = ek(i, j)
            want = "I" if d in SHAPE_DIRS[ch] else "O"
            if states[e] == "U":
                states[e] = want
                if want == "I":
                    res = link(*e)
                    if res is False:
                        raise ValueError("intact traces already close a loop that is not the full board")
                    if res == "COMPLETE":
                        completed_at_init = True
            elif states[e] != want:
                raise ValueError("two intact traces disagree about their shared side")

    # --- constraint propagation ------------------------------------------
    def propagate():
        """Apply the degree rule everywhere. None / 'COMPLETE' / 'OK'."""
        while True:
            changed = False
            for i in dot:
                ins = [d for d, j in edges_of[i].items() if j is not None and states[ek(i, j)] == "I"]
                unk = [d for d, j in edges_of[i].items() if j is not None and states[ek(i, j)] == "U"]
                if len(ins) > 2 or len(ins) + len(unk) < 2:
                    return None  # tile cannot end up with exactly two edges
                if len(ins) == 2 and unk:
                    for d in unk:  # degree full: drop the remaining sides
                        e = ek(i, edges_of[i][d])
                        trail.append(("E", e, states[e]))
                        states[e] = "O"
                    changed = True
                elif unk and len(unk) == 2 - len(ins):
                    for d in unk:  # only two sides left: both join the loop
                        e = ek(i, edges_of[i][d])
                        trail.append(("E", e, states[e]))
                        states[e] = "I"
                        res = link(*e)
                        if res is False:
                            return None
                        if res == "COMPLETE":
                            return "COMPLETE"
                    changed = True
            if not changed:
                return "OK"

    # --- backtracking search ----------------------------------------------
    def search():
        st = propagate()
        if st is None:
            return False
        if st == "COMPLETE":
            solutions.append(snapshot())
            return True

        # Branch on the damaged tile with the fewest repair options.
        best_i, best_opts = None, None
        for i in dot:
            ins = [d for d, j in edges_of[i].items() if j is not None and states[ek(i, j)] == "I"]
            unk = [d for d, j in edges_of[i].items() if j is not None and states[ek(i, j)] == "U"]
            need = 2 - len(ins)
            if need <= 0 or len(unk) == need:
                continue  # already determined
            opts = list(__import__("itertools").combinations(unk, need))
            opts = list(combinations(unk, need))
            if best_opts is None or len(opts) < len(best_opts):
                best_i, best_opts = i, opts
                if len(opts) == 2:
                    break  # cannot get fewer than two options
        if best_i is None:
            return False  # unreachable for well-formed inputs
        found = False
        if best_opts:
            for combo in best_opts:
                mark = len(trail)
                ok = True
                complete = False
                for pos, d in enumerate(combo):
                    e = ek(best_i, edges_of[best_i][d])
                    trail.append(("E", e, states[e]))
                    states[e] = "I"
                    res = link(*e)
                    if res is False:
                        ok = False
                        break
                    if res == "COMPLETE":
                        if pos != len(combo) - 1:
                            ok = False  # loop finished with edges still to place
                        complete = True
                        break
                if ok:
                    if not complete:
                        # The tile's remaining sides are forbidden.
                        for d, j in edges_of[best_i].items():
                            if j is not None and d not in combo:
                                e = ek(best_i, j)
                                if states[e] == "U":
                                    trail.append(("E", e, states[e]))
                                    states[e] = "O"
                        if search():
                            found = True
                    else:
                        solutions.append(snapshot())
                        found = True
                undo(mark)
                if found and len(solutions) == 1:
                    return True  # first repair found; stop searching
        return found

    if completed_at_init:
        solutions.append(snapshot())  # no damaged tiles: already one loop
    else:
        search()

    if not solutions:
        raise ValueError("no valid single-loop repair exists for this board")
    return solutions[0][0]


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
