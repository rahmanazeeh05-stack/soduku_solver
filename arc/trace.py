"""
arc/trace.py -- AC-3 written as a step generator so the GUI can SHOW it.

It reuses the teammate's get_neighbors() and revise(); the only new thing is
that every domain change is reported as an event instead of happening silently.

Events yielded (all cells are zero-based (row, col) tuples):
    ("init",)                          domains were initialised
    ("revise", xi, xj, v)              arc (xi, xj): v removed from D(xi) because D(xj) == {v}
    ("assign", r, c, n)                D((r, c)) became the singleton {n}; the grid is updated
    ("contradiction", xi)              D(xi) became empty -> the puzzle is inconsistent
The generator's return value is True if AC-3 finished without a contradiction.
"""
from collections import deque

from .neighbors import get_neighbors
from .arcconsistency import revise

SIZE = 9


def initial_domains(board):
    """Pre-filled cell -> {value}.  Empty cell -> {1..9}  (exactly as the assignment says)."""
    return {(r, c): ({board[r][c]} if board[r][c] != 0 else set(range(1, 10)))
            for r in range(SIZE) for c in range(SIZE)}


def ac3_steps(board, domains, stats):
    """Run AC-3 on `board`.  `domains` (dict) and `stats` (dict) are filled in place,
    `board` is updated in place whenever a domain becomes a singleton."""
    domains.clear()
    domains.update(initial_domains(board))
    stats.update(arcs=0, revisions=0, assigned=0)

    queue = deque((xi, xj) for xi in domains for xj in get_neighbors(*xi))
    stats["queued"] = len(queue)
    yield ("init",)

    while queue:
        xi, xj = queue.popleft()
        stats["arcs"] += 1
        before = set(domains[xi])
        if revise(domains, xi, xj):                       # teammate's revise()
            stats["revisions"] += 1
            for v in sorted(before - domains[xi]):        # always exactly one value for "!="
                yield ("revise", xi, xj, v)
            if not domains[xi]:
                yield ("contradiction", xi)
                return False
            if len(domains[xi]) == 1 and board[xi[0]][xi[1]] == 0:
                n = next(iter(domains[xi]))
                board[xi[0]][xi[1]] = n                   # "update the grid from singleton domains"
                stats["assigned"] += 1
                yield ("assign", xi[0], xi[1], n)
            for xk in get_neighbors(*xi):                 # Xi changed -> recheck arcs pointing at it
                if xk != xj:
                    queue.append((xk, xi))
    return True


# ----------------------------------------------------------------- reporting
def cell_name(cell):
    """Human readable, 1-based: (0, 0) -> R1C1."""
    return f"R{cell[0] + 1}C{cell[1] + 1}"


def describe(ev, domains=None):
    """One log line for an event."""
    kind = ev[0]
    if kind == "revise":
        _, xi, xj, v = ev
        rest = f"  D({cell_name(xi)})={{{','.join(map(str, sorted(domains[xi])))}}}" if domains else ""
        return f"arc ({cell_name(xi)},{cell_name(xj)}): remove {v} from {cell_name(xi)}{rest}"
    if kind == "assign":
        return f"==> {cell_name((ev[1], ev[2]))} is now a singleton: {ev[3]}"
    if kind == "contradiction":
        return f"!! D({cell_name(ev[1])}) is empty -> contradiction"
    if kind == "init":
        return "Domains initialised: given -> {v}, empty -> {1..9}"
    return str(ev)


def build_tree(events, givens_board):
    """Arc-consistency (derivation) tree as text.

    Roots are the given cells.  A cell that AC-3 fixes (assign event) is attached to the
    cell Xj of the arc whose revision removed its last extra candidate, i.e. the cell
    that forced it.  Children are shown with the value removed on the way.
    """
    children, last_xj = {}, None
    for ev in events:
        if ev[0] == "revise":
            last_xj = ev[2]
        elif ev[0] == "assign":
            cell = (ev[1], ev[2])
            children.setdefault(last_xj, []).append((cell, ev[3]))
    roots = [(r, c) for r in range(SIZE) for c in range(SIZE) if givens_board[r][c]]
    lines = []

    def walk(cell, value, prefix, last):
        lines.append(f"{prefix}{'`-- ' if last else '|-- '}{cell_name(cell)} = {value}")
        kids = children.get(cell, [])
        for i, (kc, kv) in enumerate(kids):
            walk(kc, kv, prefix + ("    " if last else "|   "), i == len(kids) - 1)

    for cell in roots:
        lines.append(f"{cell_name(cell)} = {givens_board[cell[0]][cell[1]]}  [given]")
        kids = children.get(cell, [])
        for i, (kc, kv) in enumerate(kids):
            walk(kc, kv, "", i == len(kids) - 1)
    return "\n".join(lines)
