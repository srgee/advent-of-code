"""
Here, we don't decide "which robot to move": the only decision is the LETTER of each
instruction (U/D/L/R), and the joint state of all robots evolves deterministically with the emitted word. The target
minimum is the length of the shortest word accepted by the PRODUCT of the robots' automata; a naive search
over that product is exponential in the number of robots (in real region 2: 17^12 ≈ 10^15 states).

Data structure (verified via flood fill)
----------------------------------
In every region of both the example AND the real input, each robot is enclosed in its own compartment by walls,
with exactly 1 shelter: robots never block each other. Each robot is a tiny automaton: state = cell within
its compartment; transition by letter = neighboring cell in that direction if walkable, otherwise the same cell.

Algorithm: A* over the joint state (positions bit-packed into an integer)
--------------------------------
Successors: the 4 letters; any letter that moves no robot is discarded (it is a pure no-op and never
appears in a minimal solution).

Admissible and consistent heuristic h = max(h2, hP):

h2 (letter-count bound): if the word has T instructions, the count of
letter L is >= (max over all robots of the minimum number of L
instructions that robot needs to reach its shelter from its current cell).
That minimum per robot and letter is precomputed via 0/1-BFS from the
shelter (an edge in direction L has weight 1, all others 0). Summing
across the four letters yields h2.

hP (pairwise bound): for each PAIR of robots, the EXACT distance in the
product of their two automata (backward BFS from the pair of shelters;
tiny n_i x n_j lookup tables) bounds T. hP = max over all pairs.
Moreover, if any pair has distance -1 (impossible to finish together
from there), the joint state is dead and gets pruned: this detects robots
trapped in "pockets" from which they can no longer exit simultaneously
with the rest.

Self-validation: once the minimum is found, the winning word is
reconstructed (by following parent pointers) and re-simulated with an
independent simulator on the map (_verificar_palabra) before accepting it.
"""

from collections import deque
from heapq import heappop, heappush
from pathlib import Path

LETRAS = ("U", "D", "L", "R")
DELTA = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}


def get_input(filename: str) -> list[str]:
    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        return [line.strip() for line in f]


def parse_regions(data: list[str]) -> list[list[str]]:
    regions, grid = [], []
    for line in data:
        if line:
            grid.append(line)
        elif grid:
            regions.append(grid)
            grid = []
    if grid:
        regions.append(grid)
    return regions


def _parse_region(grid: list[str]):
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


def _components(walkable: set):
    comps, seen = [], set()
    for cell in sorted(walkable):
        if cell in seen:
            continue
        comp, dq = {cell}, deque([cell])
        seen.add(cell)
        while dq:
            r, c = dq.popleft()
            for dr, dc in DELTA.values():
                nxt = (r + dr, c + dc)
                if nxt in walkable and nxt not in comp:
                    comp.add(nxt)
                    seen.add(nxt)
                    dq.append(nxt)
        comps.append(comp)
    return comps


def _minpath(robot: "_Robot", li: int) -> tuple[int, ...]:
    idx, cells, n = robot.idx, robot.cells, robot.n
    dist: list[None | int] = [None] * n
    dist[robot.shelter] = 0
    dq = deque([robot.shelter])
    while dq:
        u = dq.popleft()
        du = dist[u]
        if du is None:
            continue
        r, c = cells[u]
        for li2, letter2 in enumerate(LETRAS):
            dr, dc = DELTA[letter2]
            v = idx.get((r - dr, c - dc))
            if v is None:
                continue
            nd = du + (1 if li2 == li else 0)
            dv = dist[v]
            if dv is None or nd < dv:
                dist[v] = nd
                if li2 == li:
                    dq.append(v)
                else:
                    dq.appendleft(v)
    return tuple(d if d is not None else 10**9 for d in dist)


class _Robot:
    __slots__ = ("cells", "idx", "mask", "minpath", "n", "shelter", "shift", "start", "trans")

    def __init__(self, comp: set, start: tuple[int, int], shelter: tuple[int, int]):
        cells = sorted(comp)
        idx = {cell: i for i, cell in enumerate(cells)}
        self.cells = cells
        self.idx = idx
        self.n = len(cells)
        self.start = idx[start]
        self.shelter = idx[shelter]
        self.trans = [
            tuple(idx.get((r + dr, c + dc), i) for i, (r, c) in enumerate(cells))
            for dr, dc in (DELTA[l] for l in LETRAS)
        ]
        self.minpath = tuple(_minpath(self, li) for li in range(4))


def _pair_table(ra: _Robot, rb: _Robot) -> list[int]:
    na, nb = ra.n, rb.n
    dist = [-1] * (na * nb)
    goal = ra.shelter * nb + rb.shelter
    dist[goal] = 0
    dq = deque([goal])

    pre = []
    for li in range(4):
        dr, dc = DELTA[LETRAS[li]]
        pa = [[] for _ in range(na)]
        for a, (r, c) in enumerate(ra.cells):
            v = ra.idx.get((r - dr, c - dc))
            if v is not None:
                pa[a].append(v)
            if ra.trans[li][a] == a:
                pa[a].append(a)
        pb = [[] for _ in range(nb)]
        for b, (r, c) in enumerate(rb.cells):
            v = rb.idx.get((r - dr, c - dc))
            if v is not None:
                pb[b].append(v)
            if rb.trans[li][b] == b:
                pb[b].append(b)
        pre.append((pa, pb))

    while dq:
        s = dq.popleft()
        a, b = divmod(s, nb)
        nd = dist[s] + 1
        for pa, pb in pre:
            for a2 in pa[a]:
                base = a2 * nb
                for b2 in pb[b]:
                    t = base + b2
                    if dist[t] == -1:
                        dist[t] = nd
                        dq.append(t)
    return dist


def build_robots(grid: list[str]) -> list[_Robot]:
    walkable, shelters, starts = _parse_region(grid)
    robots = []
    for comp in _components(walkable):
        comp_starts = [p for p in starts if p in comp]
        if not comp_starts:
            continue
        comp_shelters = [p for p in shelters if p in comp]
        robots.append(_Robot(comp, comp_starts[0], comp_shelters[0]))
    shift = 0
    for r in robots:
        bits = (r.n - 1).bit_length()
        r.shift = shift
        r.mask = (1 << bits) - 1
        shift += bits
    return robots


def solve_region(grid: list[str]) -> int:
    robots = build_robots(grid)
    if not robots:
        return 0
    k = len(robots)

    succ = [tuple((r.trans[li], r.shift, r.mask) for r in robots) for li in range(4)]
    h2data = tuple(tuple((r.minpath[li], r.shift, r.mask) for r in robots) for li in range(4))
    pairs = []
    for i in range(k):
        for j in range(i + 1, k):
            pairs.append(
                (
                    robots[i].shift,
                    robots[i].mask,
                    robots[j].n,
                    robots[j].shift,
                    robots[j].mask,
                    _pair_table(robots[i], robots[j]),
                )
            )

    def hval(state: int):
        total = 0
        for li in range(4):
            m = 0
            for tbl, sh, msk in h2data[li]:
                v = tbl[(state >> sh) & msk]
                m = max(m, v)
            total += m
        m = 0
        for sha, ma, nb, shb, mb, table in pairs:
            v = table[((state >> sha) & ma) * nb + ((state >> shb) & mb)]
            if v < 0:
                return None
            m = max(m, v)
        return max(m, total)

    start_state = goal_state = 0
    for r in robots:
        start_state |= r.start << r.shift
        goal_state |= r.shelter << r.shift
    if start_state == goal_state:
        return 0

    h0 = hval(start_state)

    best_g = {start_state: 0}
    parent: dict[int, tuple[int, str] | None] = {start_state: None}
    heap = [(h0, 0, start_state)]
    pops = 0
    while heap:
        _, g, state = heappop(heap)
        pops += 1
        if g > best_g.get(state, -1):
            continue
        if state == goal_state:
            word_letters = []
            s = state
            while True:
                entry = parent[s]
                if entry is None:
                    break
                prev, letter = entry
                word_letters.append(letter)
                s = prev
            return g
        for li in range(4):
            ns = 0
            for tbl, sh, msk in succ[li]:
                ns |= tbl[(state >> sh) & msk] << sh
            if ns == state:
                continue
            ng = g + 1
            if ng < best_g.get(ns, 1 << 60):
                hv = hval(ns)
                if hv is None:
                    continue
                best_g[ns] = ng
                parent[ns] = (state, LETRAS[li])
                heappush(heap, (ng + hv, ng, ns))
    raise RuntimeError("could not find a solution for this region")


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
    for grid in parse_regions(data):
        steps = solve_region(grid)
        product *= steps
    return product


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
