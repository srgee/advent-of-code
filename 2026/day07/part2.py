import re
from dataclasses import dataclass
from fractions import Fraction
from math import gcd
from pathlib import Path

_AT_RULE = re.compile(r"^(\w+)\s+is\s+at\s+(-?\d+)\s*,\s*(-?\d+)$")
_FROM_RULE = re.compile(r"^(\w+)\s+is\s+([+-]?\d+)\s*,\s*([+-]?\d+)\s+from\s+(\w+)$")
_BETWEEN_RULE = re.compile(r"^(\w+)\s+is\s+between\s+(\w+)\s+and\s+(\w+)$")


def get_input(filename: str) -> list[str]:
    """Read input file and returns a list of text clean lines (removes end of line characters)."""

    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        input_lines = []
        while line := f.readline():
            input_lines.append(line.strip())

    return input_lines


@dataclass
class _Equation:
    """One instruction line as an integer linear equation."""

    terms: dict[str, int]
    rx: int
    ry: int


def _set_coeff(terms: dict[str, int], name: str, delta: int) -> None:
    total = terms.get(name, 0) + delta
    if total:
        terms[name] = total
    else:
        terms.pop(name, None)


def _normalize(row: _Equation) -> None:
    """Drop zero coefficients and divide the row by the gcd of its numbers."""
    row.terms = {name: c for name, c in row.terms.items() if c}
    g = 0
    for c in row.terms.values():
        g = gcd(g, abs(c))
    g = gcd(g, abs(row.rx))
    g = gcd(g, abs(row.ry))
    if g > 1:
        row.terms = {name: c // g for name, c in row.terms.items()}
        row.rx //= g
        row.ry //= g


def _eliminate(row: _Equation, other: _Equation, var: str) -> None:
    """Replace row by row * other[var] - other * row[var], cancelling `var`."""
    a = row.terms[var]
    b = other.terms[var]
    terms = {name: c * b for name, c in row.terms.items()}
    for name, c in other.terms.items():
        _set_coeff(terms, name, -c * a)
    row.terms = terms
    row.rx = row.rx * b - other.rx * a
    row.ry = row.ry * b - other.ry * a
    _normalize(row)


def solve(data: list[str]) -> tuple[int, int]:
    """
    The key observation is that every line is really a linear equation over
    the location names, and it is the system as a whole that pins the
    target down. If every line defined a brand-new location, every
    referenced-only name would necessarily be unconstrained (one unknown
    and one equation per line leaves every never-defined name free); the
    instructions can only pin down a referenced-only location by describing
    SOME locations more than once. The puzzle guarantees that, no matter
    where the unconstrained locations end up, the target is such a pinned
    location.

    Procedure used to solve the problem
    -----------------------------------
    1. PARSE. Every line becomes one linear equation with integer
       coefficients (a dict name -> coefficient) and an integer right-hand
       side (rx, ry):

           "A is at x,y"          ->   A           = (x, y)
           "B is dx,dy from R"    ->   B - R       = (dx, dy)
           "Z is between A and B" ->  2*Z - A - B = (0, 0)

       Unlike in part 1, the equations are kept as an ordered LIST (not a
       dict keyed by subject), because a location may be described by
       several lines. Lines matching no format are noise and are skipped.

    2. SOLVE by exact Gauss-Jordan elimination. Equations are processed in
       input order while maintaining solved rows with the invariant that a
       row's pivot variable appears in no other row:
         * each new equation first eliminates every known pivot it
           contains, by subtracting a suitable multiple of the
           corresponding solved row;
         * if no terms are left, the line was redundant (a repeated
           definition reduces to 0 = 0 and is skipped) -- unless the
           right-hand side is nonzero, which means the instructions
           contradict each other;
         * otherwise one of its remaining variables becomes the new pivot
           and is eliminated from all already-solved rows.
       All arithmetic is integer (rows are combined as
       row*other[var] - other*row[var]) and each row is afterwards divided
       by the gcd of its numbers, so the elimination is exact -- no
       floating point anywhere. The elimination is iterative, so
       arbitrarily long dependency chains pose no recursion-depth problem.

    3. EXTRACT. The target is uniquely determined ("pinned down") if and
       only if its final row consists of the single term `target`. Any
       variable still sharing the row is an unconstrained, quantum-uncertain
       location the instructions never fix; if the target has no row at all
       it was referenced by other lines but never determined. The final
       division by the pivot coefficient is done with exact rational
       arithmetic and must yield integer coordinates.
    """
    equations: list[_Equation] = []
    for raw_line in data:
        line = raw_line.strip()
        if m := _AT_RULE.match(line):
            equations.append(_Equation({m[1]: 1}, int(m[2]), int(m[3])))
        elif m := _FROM_RULE.match(line):
            eq = _Equation({}, int(m[2]), int(m[3]))
            _set_coeff(eq.terms, m[1], 1)
            _set_coeff(eq.terms, m[4], -1)
            equations.append(eq)
        elif m := _BETWEEN_RULE.match(line):
            eq = _Equation({}, 0, 0)
            _set_coeff(eq.terms, m[1], 2)
            _set_coeff(eq.terms, m[2], -1)
            _set_coeff(eq.terms, m[3], -1)
            equations.append(eq)

    # Gauss-Jordan elimination with dynamically chosen pivots.
    # Invariant: a pivot variable appears in no solved row other than its own.
    solved = {}
    for original in equations:
        row = _Equation(dict(original.terms), original.rx, original.ry)
        for pivot, known in solved.items():
            if pivot in row.terms:
                _eliminate(row, known, pivot)
        if not row.terms:
            if row.rx or row.ry:
                raise ValueError(f"instructions are contradictory: derived equation 0 = ({row.rx}, {row.ry})")
            continue  # redundant restatement of information already known
        pivot = min(row.terms)  # deterministic choice; any variable works
        for known in solved.values():
            if pivot in known.terms:
                _eliminate(known, row, pivot)
        solved[pivot] = row

    mentioned = {name for eq in equations for name in eq.terms}
    final = solved.get("X")
    if final is None or len(final.terms) != 1:
        if "X" not in mentioned:
            raise ValueError(f"location {'X'!r} never appears in the instructions")
        raise ValueError(f"location {'X'!r} is not pinned down by the instructions (quantum uncertainty)")

    coeff = final.terms["X"]
    x = Fraction(final.rx, coeff)
    y = Fraction(final.ry, coeff)
    if x.denominator != 1 or y.denominator != 1:
        raise ValueError(f"location {'X'!r} does not have integer coordinates")
    return (int(x), int(y))


if __name__ == "__main__":
    # print(f'Sample: {solve(get_input('sample.txt'))}')
    print(f"Solution: {solve(get_input('input.txt'))}")
