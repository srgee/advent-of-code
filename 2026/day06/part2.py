from collections import defaultdict, deque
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


def bfs_distances(adj, start):
    """Return ``{node: shortest_path_length}`` from ``start`` (plain BFS)."""
    dist = {start: 0}
    queue = deque([start])
    while queue:
        u = queue.popleft()
        for v in adj[u]:
            if v not in dist:
                dist[v] = dist[u] + 1
                queue.append(v)
    return dist


def grid_dimensions(adj):
    """Verify that ``adj`` is a full m x n rectangular grid and return (m, n).

    In a full rectangular grid of lights (m, n >= 2):

    * interior lights have 4 wires, edge (non-corner) lights have 3 and
      corner lights have 2, and nothing else can occur;
    * the lights with fewer than 4 wires form the border, whose length is
      ``2*(m + n) - 4``;
    * the graph is connected, and bipartite with colour classes of sizes
      ``ceil(m*n/2)`` and ``floor(m*n/2)`` (imbalance exactly 1 if m*n is
      odd, 0 otherwise).

    The first two facts pin down m and n uniquely: they satisfy
    ``m*n = V`` and ``m + n = (border + 4) / 2``, a 2x2 integer system
    solved here via the discriminant of the corresponding quadratic.
    """
    V = len(adj)
    if V < 4:
        raise ValueError("too few lights for a rectangular grid")

    dist = bfs_distances(adj, next(iter(adj)))
    if len(dist) != V:
        raise ValueError("the wiring does not form a single connected grid")

    degrees = {u: len(neighbours) for u, neighbours in adj.items()}
    if any(d not in (2, 3, 4) for d in degrees.values()):
        raise ValueError("a light has a wire count impossible in a grid")
    if sum(1 for d in degrees.values() if d == 2) != 4:
        raise ValueError("a rectangular grid must have exactly four corner lights")

    border = sum(1 for d in degrees.values() if d < 4)
    half_sum = border + 4  # 2*(m + n); must split evenly into m + n
    if half_sum % 2:
        raise ValueError("border length incompatible with a rectangular grid")
    half_sum //= 2
    disc = half_sum * half_sum - 4 * V
    root = isqrt(disc) if disc >= 0 else -1
    if root < 0 or root * root != disc or (half_sum + root) % 2:
        raise ValueError("no integer grid dimensions fit this input")
    m, n = (half_sum + root) // 2, (half_sum - root) // 2
    if min(m, n) < 2:
        raise ValueError("grid dimensions out of range")

    even = sum(1 for d in dist.values() if d % 2 == 0)
    if abs(even - (V - even)) != V % 2:
        raise ValueError("2-colouring is incompatible with a rectangular grid")
    return m, n


def embedding_matches(adj, cells):
    """Check that ``cells`` is a bijective placement reproducing the wiring.

    Every light must occupy a distinct cell, and the orthogonal neighbours
    of each light on the board must be exactly its wired neighbours.
    """
    board = {}
    for light, cell in cells.items():
        if cell in board:
            return False
        board[cell] = light
    for (r, c), light in board.items():
        expected = set()
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbour = board.get((r + dr, c + dc))
            if neighbour is not None:
                expected.add(neighbour)
        if adj[light] != expected:
            return False
    return True


def reconstruct_cells(adj, m, n):
    """Assign a canonical ``(row, col)`` cell to every light of the grid.

    Distances in a grid graph are Manhattan distances, so three BFS runs
    from three corner lights fix every cell.  With the origin corner O at
    (0, 0), the corner X at (0, n-1) and the corner Y at (m-1, 0), a light
    sitting at (r, c) satisfies

        d(O) = r + c,   d(X) = r + (n-1-c),   d(Y) = (m-1-r) + c,

    hence  row = (d(O) + d(X) - (n-1)) / 2  and
           col = (d(O) + d(Y) - (m-1)) / 2.

    The wiring alone cannot tell which adjacent corner spans the columns
    and which spans the rows, so both pairings are tried and the one whose
    placement reproduces the wiring exactly wins.  (For a square board both
    pairings succeed and merely differ by a transpose -- irrelevant here,
    because the orientation search below considers every symmetry anyway.)

    Returns ``{light_id: (row, col)}``.
    """
    corners = [u for u, neighbours in adj.items() if len(neighbours) == 2]
    if len(corners) != 4:
        raise ValueError("a rectangular grid must have exactly four corner lights")
    origin = corners[0]
    d_origin = bfs_distances(adj, origin)
    # The two corners adjacent to the origin are strictly closer than the
    # opposite one: their distances are min(m,n)-1 / max(m,n)-1 vs m+n-2.
    closest = sorted((d_origin[c], c) for c in corners if c != origin)[:2]
    c_a, c_b = closest[0][1], closest[1][1]
    d = {c_a: bfs_distances(adj, c_a), c_b: bfs_distances(adj, c_b)}

    def assign(x_corner, y_corner):
        # Assume x_corner sits at (0, n-1) and y_corner at (m-1, 0).
        cells = {}
        for u in adj:
            row2 = d_origin[u] + d[x_corner][u] - (n - 1)
            col2 = d_origin[u] + d[y_corner][u] - (m - 1)
            if row2 % 2 or col2 % 2:
                return None
            r, c = row2 // 2, col2 // 2
            if not (0 <= r < m and 0 <= c < n):
                return None
            cells[u] = (r, c)
        return cells

    for x_corner, y_corner in ((c_a, c_b), (c_b, c_a)):
        cells = assign(x_corner, y_corner)
        if cells is not None and embedding_matches(adj, cells):
            return cells
    raise ValueError("no consistent board layout reproduces the wiring")


def _apply(isometry, cell):
    """Apply an isometry tuple from :func:`find_orientation` to a cell."""
    swapped, s_first, s_second, t_first, t_second = isometry
    r, c = cell
    u, v = (c, r) if swapped else (r, c)
    return (s_first * u + t_first, s_second * v + t_second)


def find_orientation(cells, anchor_positions):
    """List the lattice isometries that put the anchor lights on their marks.

    Re-orienting the board -- any combination of rotations and mirrors,
    plus placing it anywhere in the room frame -- is an isometry of the
    square lattice:

        (row, col) -> (+-u + a, +-v + b)   with (u, v) = (row, col) or (col, row),

    giving 2 swaps x 2 signs x 2 signs = 8 candidates.  The translation
    (a, b) is forced by light 1, so each candidate is fully determined and
    only has to be tested against lights 2 and 3.

    Returns a list of ``(swapped, s_first, s_second, t_first, t_second)``
    tuples; a consistent puzzle yields exactly one.
    """
    first_row, first_col = cells[1]
    target_first, target_second = anchor_positions[1]
    matches = []
    for swapped in (False, True):
        for s_first in (1, -1):
            for s_second in (1, -1):
                u, v = (first_col, first_row) if swapped else (first_row, first_col)
                t_first = target_first - s_first * u
                t_second = target_second - s_second * v
                candidate = (swapped, s_first, s_second, t_first, t_second)
                if all(_apply(candidate, cells[lid]) == tuple(anchor_positions[lid]) for lid in (2, 3)):
                    matches.append(candidate)
    return matches


def solve(data) -> tuple[int, int]:
    """Approach:

    1. Reconstruct the board: validate the wiring as a full
    rectangular grid (``grid_dimensions``) and recover a canonical
    (row, col) cell for every light from BFS distances to three of the
    four corner lights: in a grid graph, shortest-path distances are Manhattan
    distances, so with one corner as origin,

                row = (d(origin) + d(row-0 corner) - (n-1)) / 2,
                col = (d(origin) + d(col-0 corner) - (m-1)) / 2.

    2. Model the re-orientation as a lattice isometry. "Flipping and rotating the grid" is geometrically
    a plane isometry of the square lattice,

            (row, col) -> (+-row + a, +-col + b)  or  (row, col) -> (+-col + a, +-row + b),

    i.e. 4 sign/swap patterns (rotations by 0/90/180/270 degrees
    combined with mirrors) plus a translation (a, b) that lets the
    board sit anywhere in the room frame: 8 candidates in total.

    3.  Pin the isometry down with the anchors. The translation is
        forced by light 1 (a, b = its anchor minus the image of its
        canonical cell); exactly one sign/swap pattern also maps lights 2
        and 3 onto their given coordinates, because three non-collinear
        points determine a plane isometry uniquely.  Zero matches would
        mean the anchors contradict the wiring; more than one is
        impossible for non-collinear anchors.
    """
    # Parse input into an undirected graph
    graph = defaultdict(set)
    for line in data:
        if not line.strip():
            continue
        temp = line.split(sep="-")
        node = int(temp[0])
        for n in temp[1].split(","):
            graph[node].add(int(n))
            graph[int(n)].add(node)

    anchor_positions = {1: (47, 30), 2: (29, 59), 3: (56, 35)}
    m, n = grid_dimensions(graph)
    cells = reconstruct_cells(graph, m, n)

    def manhattan(p, q):
        return abs(p[0] - q[0]) + abs(p[1] - q[1])

    matches = find_orientation(cells, anchor_positions)
    oriented = {u: _apply(matches[0], cell) for u, cell in cells.items()}

    return oriented[2026]


if __name__ == "__main__":
    # print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
