"""
benchmark.py -- compare the solvers on easy / medium / hard puzzles (no GUI, for the report).

    python benchmark.py            # 20 random puzzles per level
"""
import time
from statistics import mean

from board import copy_board, EMPTY
from backtracking import generate_sudoku, solve_sudoku
from arc.trace import ac3_steps

DEFAULT_CLUES = {"Easy": 40, "Medium": 32, "Hard": 26}


def _ac3(board):
    """Run AC-3 to the end; return (time, board after AC-3, stats)."""
    b, stats = copy_board(board), {}
    t = time.perf_counter()
    for _ in ac3_steps(b, {}, stats):
        pass
    return time.perf_counter() - t, b, stats


def run(clues=DEFAULT_CLUES, per_level=20):
    """Return the result table as a list of text lines."""
    lines = [f"{'Level':<7}{'clues':>5} {'backtrack':>10} {'AC-3 only':>10} {'AC-3+BT':>9} {'solved by':>10} {'revisions':>9}",
             f"{'':<7}{'':>5} {'(ms)':>10} {'(ms)':>10} {'(ms)':>9} {'AC-3 alone':>10} {'(avg)':>9}"]
    for level, n in clues.items():
        bt, ac, hy, alone, rev = [], [], [], 0, []
        for _ in range(per_level):
            p = generate_sudoku(n)
            t = time.perf_counter(); solve_sudoku(copy_board(p)); bt.append(time.perf_counter() - t)
            t_ac, after, st = _ac3(p)
            ac.append(t_ac); rev.append(st["revisions"])
            full = all(v != EMPTY for row in after for v in row)
            alone += full
            t = time.perf_counter()
            solve_sudoku(after) if not full else None       # backtracking finishes what AC-3 left
            hy.append(t_ac + time.perf_counter() - t)
        ms = lambda xs: mean(xs) * 1000
        lines.append(f"{level:<7}{n:>5} {ms(bt):>10.2f} {ms(ac):>10.2f} {ms(hy):>9.2f} "
                     f"{alone:>5}/{per_level:<4} {mean(rev):>9.0f}")
    return lines


if __name__ == "__main__":
    print("\n".join(run()))
