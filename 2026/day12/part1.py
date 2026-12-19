"""
Methodology -- hierarchical device compression
----------------------------------------------
The map is far too large to build, but it is a block of blocks. Define the
level-L block B(L, c):

  B(0, c) = the mundane maze of room c (side N)
  B(L, c) = the N x N grid of level-(L-1) blocks whose types
            are the entries of the recursive diagram of c   (side N^(L+1))

The final map is B(9, T) (8 recursive expansions + the mundane base).

A path can only enter or leave a block through the openings in its outer
walls ("ports": a wall in {N, S, W, E} plus a position along that wall).
So we compress every block into a *device*: a table mapping each port to
the shortest inside distances to every other reachable port.  Concretely:

  * the device of B(0, c) is obtained by plain BFS inside the room maze;
  * the device of B(L, c) is obtained by gluing the N^2 sub-devices of
    level L-1: port-to-port distances inside each sub-block become
    weighted edges, ports of adjacent sub-blocks that meet at the same
    position are joined by unit-cost crossing edges, and Dijkstra from
    every boundary port of the glued graph yields the new table.
  * Ports that cannot reach any other port are pruned.  The mazes contain
    deliberate seals (fully walled rows, isolated half-mazes), and this
    pruning is what keeps the devices small enough to build 9 levels.

The solution is the minimum device distance from a W port to an E port of
B(9, T).

Validation performed before trusting the answer
-----------------------------------------------
  * the same generalized solver reproduces the worked 5x5 example
    (rooms T/t/9/2, answer 19472200) exactly;
  * every level-1 device is compared port-by-port against a direct BFS on
    the real 361x361 mundane maps (full tables for 8 representative types,
    W->E distances for all 36 types);
  * the level-2 W->E distance for T is compared against a direct layered
    BFS over the full 6859x6859 mundane map;
  * only then devices are built up to level 9 and the answer reported.
"""

import argparse
import heapq
import sys
import time
from collections import deque

INF = float("inf")

INPUT_DEFAULT = "./input.txt"

# The worked example from the puzzle statement (5x5 rooms), used as a
# regression test for this generalized solver.
EXAMPLE = """Room "T":

92tt9
2929t
TTt2T
ttt29
99t9t

##.##
##..#
..#..
#...#
##.##

Room "t":

t9tt9
9t2tt
t9t9t
tt22t
9tt29

##.##
##..#
..#..
#..##
##.##

Room "9":

92229
ttt9t
t2ttt
t9t29
9tt9t

##.##
###.#
..#..
#.###
##.##

Room "2":

92299
222t2
222t2
9t222
29229

##.##
#..##
..#..
##..#
##.##
"""


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


def parse_schematic(lines):
    """Parse a schematic given as a list of plain lines (no newlines).

    A room definition starts with a `Room "X":` header (quotes optional).
    Diagram rows are collected until the next header or the end of input;
    blank lines are ignored.  Each room must contribute an even number 2*N
    of rows, all N characters wide: the first half is its recursive
    diagram, the second half its mundane diagram (both N x N).

    Returns (rooms, N) where rooms maps the one-character room name to a
    tuple (recursive, mundane), each a list of N lists of characters.
    """
    rooms = {}
    name = None
    rows = None

    def close_room():
        if rows is None:
            return
        w = len(rows[0])
        assert all(len(r) == w for r in rows), ("ragged room", name)
        assert len(rows) == 2 * w, ("room needs 2*N rows", name, len(rows))
        rooms[name] = ([list(r) for r in rows[:w]], [list(r) for r in rows[w:]])

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("Room") and line.endswith(":"):
            if name is not None:
                close_room()
            label = line[len("Room") : -1].strip().strip('"').strip("'")
            assert len(label) == 1, ("bad room header", raw)
            name, rows = label, []
        else:
            assert name is not None, ("row before any header", raw)
            rows.append(line)  # type: ignore
    if name is not None:
        close_room()

    sizes = set()
    for rec, mun in rooms.values():
        sizes.add(len(rec))
        sizes.add(len(mun))
    assert len(sizes) == 1, "inconsistent room sizes"
    return rooms, sizes.pop()


# ---------------------------------------------------------------------------
# Direct (flat) map utilities -- used for validation at low levels
# ---------------------------------------------------------------------------


def name_map(k, rooms, start, N):
    """Name grid of room `start` after k recursive expansions (N^k side)."""
    m = [[start]]
    for _ in range(k):
        nxt = []
        for row in m:
            big = [[] for _ in range(N)]
            for ch in row:
                rec = rooms[ch][0]
                for t in range(N):
                    big[t].extend(rec[t])
            nxt.extend(big)
        m = nxt
    return m


def mundane_grid(namegrid, rooms, N):
    """Mundane map of a name grid: list of bytearrays, 1 = floor, 0 = wall."""
    table = {
        c: [bytes(1 if mun[r][k] == "." else 0 for k in range(N)) for r in range(N)] for c, (_, mun) in rooms.items()
    }
    g = []
    for r in range(len(namegrid) * N):
        nrow = namegrid[r // N]
        loc = r % N
        g.append(bytearray(b"".join(table[t][loc] for t in nrow)))
    return g


def bfs_left_right(g):
    """Fewest steps from any floor cell of column 0 to a floor cell of the
    last column.  Layered BFS over a flat index; handles large grids."""
    n = len(g)
    last = n - 1
    vis = bytearray(n * n)
    wave = []
    for r in range(n):
        if g[r][0]:
            vis[r * n] = 1
            wave.append(r * n)
    if not wave:
        return None
    d = 0
    while wave:
        d += 1
        nxt = []
        for idx in wave:
            r, c = divmod(idx, n)
            if c and g[r][c - 1]:
                j = idx - 1
                if not vis[j]:
                    vis[j] = 1
                    nxt.append(j)
            if c < last and g[r][c + 1]:
                j = idx + 1
                if not vis[j]:
                    vis[j] = 1
                    nxt.append(j)
                    if c + 1 == last:
                        return d
            if r and g[r - 1][c]:
                j = idx - n
                if not vis[j]:
                    vis[j] = 1
                    nxt.append(j)
            if r < last and g[r + 1][c]:
                j = idx + n
                if not vis[j]:
                    vis[j] = 1
                    nxt.append(j)
        wave = nxt
    return None


def direct_device(namegrid, rooms, N):
    """Device (boundary-port distance table) of a mundane map, obtained by
    direct BFS -- the ground truth the merge must reproduce."""
    g = mundane_grid(namegrid, rooms, N)
    n = len(g)
    last = n - 1
    ports = []
    for r in range(n):
        if g[r][0]:
            ports.append(("W", r, r * n))
        if g[r][last]:
            ports.append(("E", r, r * n + last))
    for c in range(n):
        if g[0][c]:
            ports.append(("N", c, c))
        if g[last][c]:
            ports.append(("S", c, last * n + c))
    dev = {}
    for wall, pos, idx in ports:
        dist = {idx: 0}
        dq = deque([idx])
        while dq:
            u = dq.popleft()
            r, c = divmod(u, n)
            for j in (
                (u - 1 if c else None),
                (u + 1 if c < last else None),
                (u - n if r else None),
                (u + n if r < last else None),
            ):
                if j is not None and g[j // n][j % n] and j not in dist:
                    dist[j] = dist[u] + 1
                    dq.append(j)
        row = {}
        for w2, p2, i2 in ports:
            if i2 != idx and i2 in dist:
                row[(w2, p2)] = dist[i2]
        if row:
            dev[(wall, pos)] = row
    return dev


# ---------------------------------------------------------------------------
# Device model (the actual algorithm)
# ---------------------------------------------------------------------------


def room_device(mun, N):
    """Device of B(0, c): boundary openings -> BFS distances inside the maze.

    Every wall must have at least one opening; corners are walls.  Ports
    that reach no other port are pruned (they cannot matter later: a port
    dead inside its own block stays a cul-de-sac inside any bigger block).
    """
    for r, c in ((0, 0), (0, N - 1), (N - 1, 0), (N - 1, N - 1)):
        assert mun[r][c] == "#", "corner must be wall"
    ports = []
    for x in range(N):
        if mun[0][x] == ".":
            ports.append(("N", x, (0, x)))
        if mun[N - 1][x] == ".":
            ports.append(("S", x, (N - 1, x)))
    for y in range(N):
        if mun[y][0] == ".":
            ports.append(("W", y, (y, 0)))
        if mun[y][N - 1] == ".":
            ports.append(("E", y, (y, N - 1)))
    assert {w for w, _, _ in ports} == {"N", "S", "W", "E"}, "each wall needs an opening"
    open_cells = {(r, c) for r in range(N) for c in range(N) if mun[r][c] == "."}
    dev = {}
    for wall, pos, cell in ports:
        d = {cell: 0}
        dq = deque([cell])
        while dq:
            r, c = dq.popleft()
            for nb in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                if nb in open_cells and nb not in d:
                    d[nb] = d[(r, c)] + 1
                    dq.append(nb)
        row = {}
        for w2, p2, cell2 in ports:
            if (w2, p2) != (wall, pos) and cell2 in d:
                row[(w2, p2)] = d[cell2]
        if row:
            dev[(wall, pos)] = row
    return dev


def merge_device(dev_by_type, rec, L, N):
    """Device of the level-L block whose sub-blocks (level L-1) have types
    given by the N x N recursive diagram `rec`.

    Sub-block cell size (and the port coordinate scale) is s = N**L: a port
    of sub-block (i, j) at position p sits at global position i*s + p on a
    W/E wall (j*s + p on an N/S wall).  Internal port distances of each
    sub-block become weighted edges; ports of adjacent sub-blocks meeting
    at the same position are joined by unit crossing edges.  Dijkstra from
    every boundary port yields the merged table; dead ports are pruned.
    """
    s = N**L
    adj = {}

    def add_edge(u, v, cost):
        adj.setdefault(u, []).append((v, cost))
        adj.setdefault(v, []).append((u, cost))

    # internal edges: port-to-port distances inside each sub-block
    for i in range(N):
        for j in range(N):
            sub = dev_by_type[rec[i][j]]
            keys = list(sub.keys())
            for a in range(len(keys)):
                ua = (i, j) + keys[a]
                rowa = sub[keys[a]]
                for b in range(a + 1, len(keys)):
                    cost = rowa.get(keys[b])
                    if cost is not None:
                        add_edge(ua, (i, j) + keys[b], cost)

    # crossing edges between horizontally adjacent sub-blocks
    for i in range(N):
        for j in range(N - 1):
            eports = [(p, (i, j, "E", p)) for (w, p) in dev_by_type[rec[i][j]] if w == "E"]
            wset = {p for (w, p) in dev_by_type[rec[i][j + 1]] if w == "W"}
            for p, u in eports:
                if p in wset:
                    add_edge(u, (i, j + 1, "W", p), 1)
    # crossing edges between vertically adjacent sub-blocks
    for i in range(N - 1):
        for j in range(N):
            sports = [(p, (i, j, "S", p)) for (w, p) in dev_by_type[rec[i][j]] if w == "S"]
            nset = {p for (w, p) in dev_by_type[rec[i + 1][j]] if w == "N"}
            for p, u in sports:
                if p in nset:
                    add_edge(u, (i + 1, j, "N", p), 1)

    # boundary ports of the merged block
    new_ports = []
    for i in range(N):
        for w, p in dev_by_type[rec[i][0]]:
            if w == "W":
                new_ports.append(("W", i * s + p, (i, 0, w, p)))
        for w, p in dev_by_type[rec[i][N - 1]]:
            if w == "E":
                new_ports.append(("E", i * s + p, (i, N - 1, w, p)))
    for j in range(N):
        for w, p in dev_by_type[rec[0][j]]:
            if w == "N":
                new_ports.append(("N", j * s + p, (0, j, w, p)))
        for w, p in dev_by_type[rec[N - 1][j]]:
            if w == "S":
                new_ports.append(("S", j * s + p, (N - 1, j, w, p)))

    # Dijkstra from every boundary port
    dev = {}
    for wall, gpos, src in new_ports:
        dist = {src: 0}
        heap = [(0, src)]
        while heap:
            d, u = heapq.heappop(heap)
            if d > dist.get(u, INF):
                continue
            for v, cost in adj.get(u, ()):
                nd = d + cost
                if nd < dist.get(v, INF):
                    dist[v] = nd
                    heapq.heappush(heap, (nd, v))
        row = {}
        for wall2, gpos2, node2 in new_ports:
            if node2 == src:
                continue
            dv = dist.get(node2)
            if dv is not None:
                row[(wall2, gpos2)] = dv
        if row:
            dev[(wall, gpos)] = row
    return dev


def build_devices(rooms, N, up_to, verbose=True, abort_at=4000):
    """Devices of B(L, c) for every room type c and L = 0..up_to."""
    types = sorted(rooms)
    devs = {0: {c: room_device(rooms[c][1], N) for c in types}}
    if verbose:
        print("level 0 ports: " + " ".join(f"{c}:{len(devs[0][c])}" for c in types), flush=True)
    for L in range(1, up_to + 1):
        mx_prev = max(len(d) for d in devs[L - 1].values())
        if mx_prev > abort_at:
            print(
                f"ABORT: level {L - 1} already has {mx_prev} live ports "
                f"in one device; this input needs a different approach.",
                flush=True,
            )
            sys.exit(3)
        t0 = time.time()
        devs[L] = {c: merge_device(devs[L - 1], rooms[c][0], L, N) for c in types}
        if verbose:
            mx = max(len(d) for d in devs[L].values())
            print(
                f"level {L} ports: "
                + " ".join(f"{c}:{len(devs[L][c])}" for c in types)
                + f"   [max {mx}, {time.time() - t0:.1f}s]",
                flush=True,
            )
    return devs


def crossing_dist(dev, wall_a, wall_b):
    """Minimum device distance from any `wall_a` port to any `wall_b` port
    (None if unreachable)."""
    best = INF
    for (w, _p), row in dev.items():
        if w != wall_a:
            continue
        for (w2, _p2), d in row.items():
            if w2 == wall_b and d < best:
                best = d
    return None if best is INF else best


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=INPUT_DEFAULT)
    ap.add_argument("--max-level", type=int, default=9, help="build devices up to this level (1 or 2 for probing)")
    ap.add_argument("--skip-level2-check", action="store_true")
    ap.add_argument("--abort-at", type=int, default=4000)
    args = ap.parse_args()

    # --- 0. regression: the generalized solver reproduces the example ------
    ex_rooms, ex_n = parse_schematic(EXAMPLE.splitlines())
    assert ex_n == 5 and sorted(ex_rooms) == ["2", "9", "T", "t"]
    ex_devs = build_devices(ex_rooms, 5, 9, verbose=False)
    ex_ans = crossing_dist(ex_devs[9]["T"], "W", "E")
    assert ex_ans == 19472200, ex_ans
    print("Example regression: generalized solver gives 19472200  [OK]")

    # --- 1. parse and sanity-check the real input --------------------------
    with open(args.input) as fh:
        rooms, N = parse_schematic(fh.read().splitlines())
    types = sorted(rooms)
    assert len(rooms) == 36 and N == 19, (len(rooms), N)
    for c in types:
        for row in rooms[c][0]:
            for ch in row:
                assert ch in rooms, ("unknown room reference", c, ch)
    mid = N // 2
    for c in types:
        mun = rooms[c][1]
        for r in (0, N - 1):  # top / bottom wall: single opening at midpoint
            opens = [x for x in range(N) if mun[r][x] == "."]
            assert opens == [mid], (c, r, opens)
        for col in (0, N - 1):  # left / right wall
            opens = [y for y in range(N) if mun[y][col] == "."]
            assert opens == [mid], (c, col, opens)
    print(f"Parsed {len(rooms)} rooms, N={N}: {' '.join(types)}")
    print("Every wall of every room has exactly one opening at its midpoint.")

    # --- 2. build the device hierarchy --------------------------------------
    devs = build_devices(rooms, N, args.max_level, abort_at=args.abort_at)
    print(
        "level-0 live walls:", " ".join(f"{c}:{''.join(sorted(w for w, _ in devs[0][c]))}" for c in types), flush=True
    )

    # --- 3. level 1: full table check vs direct BFS for 8 types -------------
    full_check = [c for c in "THP9jdb2" if c in rooms]
    for c in full_check:
        dd = direct_device(name_map(1, rooms, c, N), rooms, N)
        dv = devs[1][c]
        assert set(dd) == set(dv), (c, set(dd) ^ set(dv))
        for p in dd:
            assert dd[p] == dv[p], (c, p, dd[p], dv[p])
        print(f"level-1 device {c!r}: {len(dd)} ports, identical to direct BFS")

    # ... and W->E distance check for all 36 types
    for c in types:
        g = mundane_grid(name_map(1, rooms, c, N), rooms, N)
        db = bfs_left_right(g)
        gd = crossing_dist(devs[1][c], "W", "E")
        assert db == gd, (c, db, gd)
    print("level-1 W->E: device == direct BFS for all 36 types  [OK]")

    # --- 4. level 2 for T: direct BFS on the 6859x6859 map -----------------
    if args.max_level >= 2 and not args.skip_level2_check:
        t0 = time.time()
        g = mundane_grid(name_map(2, rooms, "T", N), rooms, N)
        assert len(g) == N**3
        db = bfs_left_right(g)
        gd = crossing_dist(devs[2]["T"], "W", "E")
        print(
            f"level-2 T: direct BFS on 6859x6859 gives {db}, device gives {gd}  ({time.time() - t0:.0f}s)", flush=True
        )
        assert db == gd, (db, gd)

    # --- 5. the answer ------------------------------------------------------
    if args.max_level >= 9:
        ans = crossing_dist(devs[9]["T"], "W", "E")
        print("ANSWER (T, 8 recursive expansions, mundane deployment):", ans)
    else:
        print(f"(probe run: devices built to level {args.max_level})")


if __name__ == "__main__":
    main()
