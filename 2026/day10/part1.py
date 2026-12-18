from collections import deque
from heapq import heappop, heappush
from itertools import permutations
from pathlib import Path
from random import shuffle

DIRECCIONES = ((-1, 0), (1, 0), (0, -1), (0, 1))
INFINITO = 10**9


def get_input(filename: str) -> list[str]:
    """Read input file and returns a list of text clean lines (removes end of line characters)."""
    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        return [line.strip() for line in f]


def _parse_region(grid: list[str]):
    """Return (walkable cells, shelters 'S', start positions '@')."""
    walkable, shelters, starts = set(), set(), []
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            if ch != "#":
                walkable.add((r, c))
            if ch == "S":
                shelters.add((r, c))
            elif ch == "@":
                starts.append((r, c))
    return walkable, shelters, starts


def _bfs(walkable: set, origin: tuple[int, int], blocked=frozenset()) -> dict:
    """BFS distances between `origin` by walkable cells, avoiding `blocked`."""
    dist = {origin: 0}
    queue = deque([origin])
    while queue:
        r, c = queue.popleft()
        d = dist[(r, c)] + 1
        for dr, dc in DIRECCIONES:
            nxt = (r + dr, c + dc)
            if nxt in walkable and nxt not in dist and nxt not in blocked:
                dist[nxt] = d
                queue.append(nxt)
    return dist


def hungarian(cost: list[list[int]]) -> tuple[int, list[int]]:
    """Minimum cost assignmen (hungarian algo / Kuhn-Munkres, O(n^3)).

    `cost` is a n x m matrix, where n <= m. Return (total_cost, assigment),
    where assignment[i] is the assif¡gned column to row i (distinct columns).
    """
    n = len(cost)
    m = len(cost[0]) if n else 0
    if n == 0:
        return 0, []
    u = [0] * (n + 1)
    v = [0] * (m + 1)
    p = [0] * (m + 1)
    way = [0] * (m + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [INFINITO] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = INFINITO
            j1 = 0
            for j in range(1, m + 1):
                if not used[j]:
                    cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
    assignment = [-1] * n
    for j in range(1, m + 1):
        if p[j]:
            assignment[p[j] - 1] = j - 1
    total = sum(cost[i][assignment[i]] for i in range(n))
    return total, assignment


def _plan_greedy(walkable, starts, shelters, assignment, cost, order) -> bool:
    """
    Move the robots one by one (in the given order): each one takes A shortest
    path (same length as in the empty maze) without stepping on currently occupied cells.

    Returns True if it manages to place them all.
    """
    occupied = set(starts)
    pending = list(order)
    while pending:
        moved = False
        for i in pending:
            shelter = shelters[assignment[i]]
            d = _bfs(walkable, starts[i], frozenset(occupied - {starts[i]})).get(shelter)
            if d is not None and d == cost[i][assignment[i]]:
                occupied.discard(starts[i])
                occupied.add(shelter)
                pending.remove(i)
                moved = True
                break
        if not moved:
            return False
    return True


def _secuencia_alcanzable(walkable, starts, shelters, assignment, cost) -> bool:
    """Is the matching bound achievable? Sufficient condition: there exists a movement order in which each robot
    takes a shortest path while avoiding occupied cells. Several orders are tried in case one robot blocks another."""
    robots = list(range(len(starts)))
    orders = [sorted(robots, key=lambda i: (cost[i][assignment[i]], i))]
    if len(robots) >= 2:
        for _ in range(5):
            order = robots[:]
            shuffle(order)
            orders.append(order)
    return any(_plan_greedy(walkable, starts, shelters, assignment, cost, o) for o in orders)


def _astar_region(walkable: set, shelters: set, starts: list) -> int:
    """Original joint A*, as an exact fallback for the rare case where the matching bound isn't achievable
    (robots blocking each other and forcing detours). Exponential in the number of robots: only viable for a few.

    Note: dead-end pruning from the original code isn't replicated because it could remove "pockets" needed
    for a robot to step aside..
    """
    k = len(starts)
    dist_to_shelter: dict[tuple[int, int], int] = {}
    queue: deque[tuple[int, int]] = deque()
    for s in shelters:
        dist_to_shelter[s] = 0
        queue.append(s)
    while queue:
        pos = queue.popleft()
        d = dist_to_shelter[pos]
        r, c = pos
        for dr, dc in DIRECCIONES:
            nxt = (r + dr, c + dc)
            if nxt in walkable and nxt not in dist_to_shelter:
                dist_to_shelter[nxt] = d + 1
                queue.append(nxt)

    def heuristic(state):
        total = 0
        for pos in state:
            if pos not in shelters:
                d = dist_to_shelter.get(pos)
                if d is None:
                    return INFINITO
                total += d
        return total

    def is_goal(state):
        return len(set(state)) == k and all(pos in shelters for pos in state)

    initial = tuple(sorted(starts))
    if is_goal(initial):
        return 0
    open_heap = [(heuristic(initial), 0, initial)]
    best_g = {initial: 0}
    while open_heap:
        _, steps, state = heappop(open_heap)
        if steps > best_g.get(state, INFINITO):
            continue
        if is_goal(state):
            return steps
        occupied = set(state)
        for i in range(k):
            r, c = state[i]
            for dr, dc in DIRECCIONES:
                nxt = (r + dr, c + dc)
                if nxt in walkable and nxt not in occupied:
                    new_state = tuple(sorted(state[:i] + (nxt,) + state[i + 1 :]))
                    if steps + 1 < best_g.get(new_state, INFINITO):
                        best_g[new_state] = steps + 1
                        heappush(open_heap, (steps + 1 + heuristic(new_state), steps + 1, new_state))
    raise RuntimeError("could not find a solution (A* exhausted)")


def solve_region(walkable: set, shelters: set, starts: list) -> int:
    k = len(starts)
    shelter_list = sorted(shelters)
    dists = [_bfs(walkable, s) for s in starts]
    cost = [[d.get(sh, INFINITO) for sh in shelter_list] for d in dists]
    total, assignment = hungarian(cost)
    if _secuencia_alcanzable(walkable, starts, shelter_list, assignment, cost):
        return total
    if k <= 7 and len(shelter_list) <= 9:
        for perm in permutations(range(len(shelter_list)), k):
            if (
                list(perm) != assignment
                and sum(cost[i][perm[i]] for i in range(k)) == total
                and _secuencia_alcanzable(walkable, starts, shelter_list, list(perm), cost)
            ):
                return total
    return _astar_region(walkable, shelters, starts)


def solve(data: list[str]) -> int:
    # --- PARSE INPUT DATA ---
    regions, grid = [], []
    for line in data:
        if line:
            grid.append(line)
        elif grid:
            regions.append(grid)
            grid = []
    if grid:
        regions.append(grid)

    # --- SOLVE ---
    product = 1
    for num, grid in enumerate(regions, 1):
        walkable, shelters, starts = _parse_region(grid)
        if not starts:
            continue
        minimo = solve_region(walkable, shelters, starts)
        product *= minimo
    return product


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
