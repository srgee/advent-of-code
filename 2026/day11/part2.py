"""
Location IDs are unbounded (they may be negative), so brute-forcing candidates is hopeless; and propagating the
program forward over "all starting values at once" makes the number of linear pieces explode
exponentially.  Instead we walk the instructions BACKWARDS, maintaining exactly the set of accumulator
values that still lead to the _INITIAL_ACC.

Approach
--------
Walk the instruction list BACKWARDS while maintaining the exact set S
of accumulator values which, if the acc register contained them right
BEFORE the remaining (not yet reversed) suffix of the program, would
guarantee that the final result is `_INITIAL_ACC`.

Initially S = {_INITIAL_ACC}: after all instructions have run we want the
register to hold `_INITIAL_ACC`.  Each instruction is then inverted, from the
last one back to the first, replacing S with its preimage:

    output(v) = op(v)   if cond(v) holds,   v   otherwise.

Therefore  preimage(S) = {v : cond(v) and op(v) in S}
                        union {v : not cond(v) and v in S}.

Every operation is a bijection on the integers with slope +/-1, so both
branches are cheap to compute exactly:
    * "acc = acc + X"  inverts to  v = t - X        (a shift);
    * "acc = X - acc"  inverts to  v = X - t       (a reflection);
    * the condition "acc < Y" / "acc > Y" simply restricts one branch to
    the half-line  (-inf, Y-1] / [Y+1, +inf)  and the other branch to
    the complementary half-line.

So S can be stored as a sorted list of disjoint integer intervals with
(possibly infinite) endpoints.  Each inverted instruction transforms S
by shifting/reflecting the intervals, clipping them against one or two
half-lines, and merging overlaps.  This is exact integer arithmetic --
no floats, no sampling.

Clipping against the half-lines keeps the set small in practice (the
two branches live in opposite half-lines separated by the single
boundary Y, so they never interleave), and merging keeps it canonical.
The interval count may grow from instruction to instruction, but it
stays polynomial and cheap -- a tiny fraction of the exponentially
many pieces the *forward* piecewise-linear function would have.

After every instruction has been inverted, S is exactly the set of
location IDs that produce `_INITIAL_ACC`, and the answer is the total number
of integers inside its intervals.  (If an infinite interval survived,
infinitely many location IDs would work; the puzzle guarantees this
does not happen.)
"""

import re
from pathlib import Path

# Matches "acc = acc + X" or "acc = X - acc", each with an optional
# trailing condition "if acc < Y" / "if acc > Y".
_INSTRUCTION_RE = re.compile(
    r"^\s*acc\s*=\s*(?:acc\s*\+\s*(?P<add>-?\d+)"
    r"|(?P<sub>-?\d+)\s*-\s*acc)"
    r"(?:\s+if\s+acc\s*(?P<cmp>[<>])\s*(?P<y>-?\d+))?\s*$"
)
NEG_INF = float("-inf")
POS_INF = float("inf")
Instruction = tuple[str, int, str, int | None]

_INITIAL_ACC: int = 2026


def get_input(filename: str) -> list[str]:
    """Read input file and returns a list of text clean lines (removes end of line characters)."""

    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        input_lines = []
        while line := f.readline():
            input_lines.append(line.strip())

    return input_lines


def clip(iv, lo, hi):
    """Intersect the single interval iv with [lo, hi]; [] if empty."""
    a, b = iv
    a = max(lo, a)
    b = min(hi, b)
    return [(a, b)] if a <= b else []


def merge(intervals):
    """Sort and merge overlapping/touching intervals."""
    intervals = sorted((a, b) for a, b in intervals if a <= b)
    merged = []
    for a, b in intervals:
        if merged and a <= merged[-1][1] + 1:
            if b > merged[-1][1]:
                merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    return merged


def solve(data: list[str]) -> int:
    # ---- PARSE PROGRAM ----
    program: list[Instruction] = []
    for raw_line in data:
        line = raw_line.strip()
        if not line:
            continue
        match = _INSTRUCTION_RE.match(line)
        if match is None:
            raise ValueError(f"Cannot parse instruction: {raw_line!r}")
        if match.group("add") is not None:
            kind, operand = "add", int(match.group("add"))
        else:
            kind, operand = "reverse_subtract", int(match.group("sub"))
        cmp = match.group("cmp")
        program.append((kind, operand, cmp, int(match.group("y")) if cmp is not None else None))

    # --- BACKWARD PASS ---
    # S = set of acc values that lead to `_INITIAL_ACC` once the already-processed
    # (reversed) suffix of the program has run.  Start after the last
    # instruction: the register must already equal `_INITIAL_ACC`.
    S = [(_INITIAL_ACC, _INITIAL_ACC)]

    for kind, operand, cmp, y in reversed(program):
        # Inverse image of S under the operation, before applying the
        # condition.  "acc + X" maps v -> v + X, so shift S by -X;
        # "X - acc" maps v -> X - v, so reflect S around X/2.
        if kind == "add":
            inv = []
            for a, b in S:
                lo = a if a in (NEG_INF, POS_INF) else a - operand
                hi = b if b in (NEG_INF, POS_INF) else b - operand
                inv.append((lo, hi))
        else:
            inv = []
            for a, b in S:
                lo = -POS_INF if b == POS_INF else (b if b == NEG_INF else operand - b)
                hi = POS_INF if a == NEG_INF else (a if a == POS_INF else operand - a)
                inv.append((lo, hi))

        if cmp is None:  # unconditional: pure inverse image
            S = merge(inv)
            continue

        # Half-line where the condition holds:  "< y" -> (-inf, y-1],
        #                                     "> y" -> [y+1, +inf).
        if cmp == "<":
            cond_lo, cond_hi = NEG_INF, y - 1  # type: ignore
            else_lo, else_hi = y, POS_INF  # condition fails: [y, +inf)
        else:
            cond_lo, cond_hi = y + 1, POS_INF  # type: ignore
            else_lo, else_hi = NEG_INF, y  # condition fails: (-inf, y]

        # Branch 1: condition holds -> operation ran; keep op^{-1}(S) ∩ cond.
        # Branch 2: condition fails -> operation skipped; keep S ∩ else-part.
        new_intervals = []
        for a, b in inv:
            new_intervals.extend(clip((a, b), cond_lo, cond_hi))
        for a, b in S:
            new_intervals.extend(clip((a, b), else_lo, else_hi))
        S = merge(new_intervals)

    # ---------------- count the integers inside the final set --------------
    total = 0
    for a, b in S:
        if a == NEG_INF or b == POS_INF:
            raise ValueError("infinitely many location IDs produce the _INITIAL_ACC")
        total += b - a + 1
    return total


if __name__ == "__main__":
    print(f"Sample: {solve(get_input('sample.txt'))}")
    print(f"Solution: {solve(get_input('input.txt'))}")
