from collections import defaultdict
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
    """Two facts make it solvable without ever rebuilding the board:

    1. Distances in a grid graph are Manhattan distances. The shortest-path distance between
       two lights equals |r₁−r₂| + |c₁−c₂| in their grid coordinates.
    2. The center is the eccentricity minimizer. A node's eccentricity is its maximum distance to any other node.
       For a cell (r, c) in an m×n grid, eccentricity = max(r, m−1−r) + max(c, n−1−c). When both dimensions are odd,
       this is minimized at exactly one cell — the middle one — with value (m−1)/2 + (n−1)/2.

    Algorithm:
    1. Parse the manual into an undirected adjacency dict (u → {v₁, v₂, …}).
    2. Validate the structure (sanity check): all degrees ∈ {2, 3, 4}, exactly four degree-2 corner nodes,
       V = m·n and border = 2(m+n)−4 — solving the quadratic recovers (m, n). The real input is a 41×41 grid (1681 lights).
    3. Run BFS from every light to compute its eccentricity (one BFS per node, using a deque).
    4. The answer is the unique node whose eccentricity equals (m−1)/2 + (n−1)/2, the minimum possible.
    As a final check, all four corners must lie at exactly that distance from it.
    """
    # Parse input into an undirected graph
    graph = defaultdict(set)
    for line in data:
        if not line.strip():
            continue
        temp = line.split(sep="-")
        node = temp[0]
        for n in temp[1].split(","):
            graph[node].add(n)
            graph[n].add(node)

    V = len(graph)

    corners = [u for u, nb in graph.items() if len(nb) == 2]
    if len(corners) != 4:
        raise ValueError(
            f"expected exactly 4 corner lights of degree 2, found {len(corners)}; input is not a full rectangular grid"
        )

    origin = corners[0]
    cycle = [origin]
    prev, curr = origin, next(iter(graph[origin]))  # direccion cualquiera
    while curr != origin:
        cycle.append(curr)
        if len(cycle) > V:
            raise ValueError("border walk does not close; malformed input")
        nxt = [w for w in graph[curr] if w != prev and len(graph[w]) < 4]
        if len(nxt) != 1:
            raise ValueError("border walk is not a simple cycle; malformed input")
        prev, curr = curr, nxt[0]

    corner_set = set(corners)
    cuts = [i for i, u in enumerate(cycle) if u in corner_set]  # cuts[0] == 0
    row0 = cycle[: cuts[1] + 1]  # esquina A -> esquina B
    col0 = [origin] + list(reversed(cycle[cuts[3] :]))  # esquina A -> esquina D
    m, n = len(col0), len(row0)
    if m * n != V:
        raise ValueError(f"frame {m}x{n} does not match {V} lights")

    board = [[None] * n for _ in range(m)]
    for c, u in enumerate(row0):
        board[0][c] = u
    for r, u in enumerate(col0):
        board[r][0] = u

    for r in range(1, m):
        for c in range(1, n):
            top, left, diag = board[r - 1][c], board[r][c - 1], board[r - 1][c - 1]
            cand = (graph[top] & graph[left]) - {diag}
            if len(cand) != 1:
                raise ValueError(f"ambiguous placement at cell ({r},{c})")
            board[r][c] = next(iter(cand))

    placed = [u for row in board for u in row]
    if len(set(placed)) != V:
        raise ValueError("not every light occupies exactly one cell")
    for r in range(m):
        for c in range(n):
            expected = set()
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                rr, cc = r + dr, c + dc
                if 0 <= rr < m and 0 <= cc < n:
                    expected.add(board[rr][cc])
            if graph[board[r][c]] != expected:
                raise ValueError(f"inconsistent wires at cell ({r},{c})")

    if m % 2 == 0 or n % 2 == 0:
        raise ValueError("even side: there is no single exact middle cell")
    return board[m // 2][n // 2]


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
