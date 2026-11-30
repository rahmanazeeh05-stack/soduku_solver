"""
sudoku_gui.py -- GUI on top of YOUR board.py and backtracking.py (unchanged).

Put the three files in the same folder and run:  python sudoku_gui.py

Mode 1: a random puzzle is generated (generate_sudoku) and the agent solves it
        with your MRV backtracking, animated step by step.
Mode 2: the user enters the board, it is validated (is_valid_board + solve_sudoku),
        then the agent solves it.
Bonus : every typed number is checked at once; violating cells turn red.
"""
import tkinter as tk
from tkinter import ttk, messagebox

from board import *            # SIZE, BOX_SIZE, EMPTY, copy_board, initialize_board
from backtracking import *     # is_valid, find_best_empty_cell, solve_sudoku, generate_sudoku

CELL, PAD = 60, 12
CLUES = {"Easy": 40, "Medium": 32, "Hard": 26}
SPEEDS = {1: (400, 1), 2: (150, 1), 3: (50, 1), 4: (15, 1), 5: (5, 5), 6: (1, 25), 7: (1, 100)}

SAMPLE = [  # puzzle from the assignment PDF
    [7, 9, 0, 0, 1, 3, 6, 0, 0],
    [4, 0, 0, 0, 7, 0, 3, 0, 0],
    [1, 0, 0, 2, 4, 0, 9, 7, 5],
    [5, 0, 0, 6, 0, 0, 2, 0, 7],
    [0, 7, 0, 0, 0, 1, 8, 0, 0],
    [8, 0, 6, 9, 2, 0, 5, 0, 0],
    [6, 0, 1, 0, 0, 2, 0, 5, 3],
    [3, 0, 0, 0, 0, 0, 4, 0, 9],
    [0, 2, 4, 0, 3, 5, 0, 0, 0],
]


def find_conflicts(board):
    """Cells whose number breaks a row / column / box rule (uses is_valid)."""
    bad = set()
    for r in range(SIZE):
        for c in range(SIZE):
            n = board[r][c]
            if n != EMPTY:
                board[r][c] = EMPTY
                ok = is_valid(board, r, c, n)
                board[r][c] = n
                if not ok:
                    bad.add((r, c))
    return bad


def reason(board, r, c):
    """Which rule does the number at (r, c) break?"""
    n = board[r][c]
    if any(board[r][k] == n for k in range(SIZE) if k != c):
        return "row"
    if any(board[k][c] == n for k in range(SIZE) if k != r):
        return "column"
    return "3x3 box"


def backtrack_steps(board):
    """Same algorithm as your backtrack(), written as a generator so the GUI can
    show every step.  Yields ('place', r, c, n) and ('undo', r, c)."""
    result = find_best_empty_cell(board)           # MRV (your function)
    if result is None:
        return True
    row, col, candidates = result
    for n in candidates:
        board[row][col] = n
        yield ("place", row, col, n)
        if (yield from backtrack_steps(board)):
            return True
        board[row][col] = EMPTY
        yield ("undo", row, col)
    return False


class App:
    def __init__(self, root):
        self.root = root
        root.title("Sudoku - Backtracking")
        self.board = initialize_board()
        self.puzzle = initialize_board()
        self.givens, self.solved = set(), set()
        self.sel = self.cur = None
        self.conflicts = set()
        self.gen, self.after_id, self.animating = None, None, False
        self.tries = self.undos = 0

        self.mode = tk.IntVar(value=1)
        self.level = tk.StringVar(value="Medium")
        self.speed = tk.IntVar(value=4)
        self.status = tk.StringVar()

        left = ttk.Frame(root)
        left.grid(row=0, column=0, padx=8, pady=8)
        side = CELL * 9 + 2 * PAD
        self.cv = tk.Canvas(left, width=side, height=side, bg="white", highlightthickness=0)
        self.cv.pack()
        self.cv.bind("<Button-1>", self.click)
        self.cv.bind("<Key>", self.key)
        ttk.Label(left, textvariable=self.status, wraplength=side).pack(anchor="w", pady=4)

        right = ttk.Frame(root)
        right.grid(row=0, column=1, padx=8, pady=8, sticky="n")
        ttk.Radiobutton(right, text="Mode 1: agent solves a generated puzzle", variable=self.mode,
                        value=1, command=self.change_mode).pack(anchor="w")
        ttk.Radiobutton(right, text="Mode 2: I enter the board, agent solves it", variable=self.mode,
                        value=2, command=self.change_mode).pack(anchor="w")
        ttk.Combobox(right, textvariable=self.level, values=list(CLUES), state="readonly",
                     width=10).pack(anchor="w", pady=(10, 2))
        for text, cmd in [("New random puzzle", self.new_puzzle), ("Load PDF sample", self.load_sample),
                          ("Clear / Reset", self.clear), ("Validate input", self.validate),
                          ("Check my entries", self.check), ("Solve (animated)", self.solve),
                          ("Skip animation", self.skip), ("Stop", self.stop)]:
            ttk.Button(right, text=text, command=cmd).pack(fill="x", pady=2)
        ttk.Label(right, text="Speed").pack(anchor="w", pady=(8, 0))
        ttk.Scale(right, from_=1, to=7, variable=self.speed, orient="horizontal",
                  command=lambda v: self.speed.set(int(float(v)))).pack(fill="x")
        self.new_puzzle()

    # ---------------------------------------------------------------- drawing
    def draw(self):
        self.cv.delete("all")
        for r in range(SIZE):
            for c in range(SIZE):
                x, y = PAD + c * CELL, PAD + r * CELL
                bg = "white"
                if (r, c) in self.conflicts:
                    bg = "#ffc9c9"
                if (r, c) == self.cur:
                    bg = "#ffcc80"
                if (r, c) == self.sel and not self.animating:
                    bg = "#bbdefb"
                self.cv.create_rectangle(x, y, x + CELL, y + CELL, fill=bg, outline="#bbb")
                v = self.board[r][c]
                if v != EMPTY:
                    if (r, c) in self.givens or self.mode.get() == 2 and (r, c) not in self.solved:
                        col, wt = "black", "bold"
                    elif (r, c) in self.solved:
                        col, wt = "#1b8a2f", "normal"
                    else:
                        col, wt = "#1a4fd6", "normal"
                    self.cv.create_text(x + CELL / 2, y + CELL / 2, text=str(v), fill=col,
                                        font=("Helvetica", 24, wt))
        for k in range(SIZE + 1):
            w = 3 if k % BOX_SIZE == 0 else 1
            p = PAD + k * CELL
            self.cv.create_line(PAD, p, PAD + SIZE * CELL, p, width=w)
            self.cv.create_line(p, PAD, p, PAD + SIZE * CELL, width=w)

    # ------------------------------------------------------------------ input
    def click(self, e):
        c, r = (e.x - PAD) // CELL, (e.y - PAD) // CELL
        self.cv.focus_set()
        if 0 <= r < SIZE and 0 <= c < SIZE:
            self.sel = (r, c)
            self.draw()

    def key(self, e):
        if self.sel is None or self.animating:
            return
        r, c = self.sel
        arrows = {"Up": (-1, 0), "Down": (1, 0), "Left": (0, -1), "Right": (0, 1)}
        if e.keysym in arrows:
            dr, dc = arrows[e.keysym]
            self.sel = ((r + dr) % SIZE, (c + dc) % SIZE)
            self.draw()
        elif e.char and e.char in "123456789":
            self.put(r, c, int(e.char))
        elif e.keysym in ("BackSpace", "Delete") or e.char == "0":
            self.put(r, c, EMPTY)

    def put(self, r, c, n):
        if self.mode.get() == 1 and (r, c) in self.givens:
            self.status.set("Given cells cannot be changed.")
            return
        self.board[r][c] = n
        self.solved.discard((r, c))
        self.conflicts = find_conflicts(self.board)          # live constraint check
        if n == EMPTY:
            self.status.set("Cell cleared.")
        elif (r, c) in self.conflicts:
            self.status.set(f"VIOLATION: {n} already exists in this {reason(self.board, r, c)}.")
        elif all(v != EMPTY for row in self.board for v in row) and not self.conflicts:
            self.status.set("Board complete and valid - solved!")
        else:
            self.status.set(f"{n} is allowed here.")
        self.draw()

    # ------------------------------------------------------------- puzzle ops
    def reset(self):
        self.stop(quiet=True)
        self.cur, self.conflicts, self.solved = None, set(), set()

    def change_mode(self):
        self.reset()
        if self.mode.get() == 1:
            self.new_puzzle()
        else:
            self.board, self.givens = initialize_board(), set()
            self.status.set("Mode 2: click a cell, type digits, then Validate / Solve.")
            self.draw()

    def new_puzzle(self):
        self.reset()
        self.board = generate_sudoku(CLUES[self.level.get()])
        self.givens = {(r, c) for r in range(SIZE) for c in range(SIZE) if self.board[r][c]}
        self.status.set(f"New {self.level.get()} puzzle ({len(self.givens)} clues).")
        self.draw()

    def load_sample(self):
        self.reset()
        self.board = copy_board(SAMPLE)
        self.givens = ({(r, c) for r in range(SIZE) for c in range(SIZE) if self.board[r][c]}
                       if self.mode.get() == 1 else set())
        self.status.set("Loaded the PDF sample.")
        self.draw()

    def clear(self):
        self.reset()
        if self.mode.get() == 1:
            for r in range(SIZE):
                for c in range(SIZE):
                    if (r, c) not in self.givens:
                        self.board[r][c] = EMPTY
        else:
            self.board, self.givens = initialize_board(), set()
        self.status.set("Board reset.")
        self.draw()

    # --------------------------------------------------------- validate/check
    def validate(self):
        if self.animating:
            return
        self.conflicts = find_conflicts(self.board)
        self.draw()
        if self.conflicts:
            self.status.set("INVALID: some numbers break the rules (red).")
        elif solve_sudoku(copy_board(self.board)) is None:
            self.status.set("INVALID: backtracking found no solution.")
        else:
            self.status.set("VALID: the puzzle is solvable.")

    def check(self):
        self.validate()

    # ---------------------------------------------------------------- solving
    def solve(self):
        if self.animating:
            return
        puzzle = copy_board(self.board)
        if self.mode.get() == 1:                              # ignore user guesses
            puzzle = [[v if (r, c) in self.givens else EMPTY for c, v in enumerate(row)]
                      for r, row in enumerate(puzzle)]
        self.conflicts = find_conflicts(puzzle)
        if self.conflicts or solve_sudoku(copy_board(puzzle)) is None:
            self.draw()
            messagebox.showerror("Invalid puzzle", "This puzzle breaks the rules or has no solution.")
            return
        self.puzzle = puzzle
        self.givens = {(r, c) for r in range(SIZE) for c in range(SIZE) if puzzle[r][c]}
        self.board = copy_board(puzzle)
        self.solved, self.tries, self.undos = set(), 0, 0
        self.gen, self.animating = backtrack_steps(self.board), True
        self.tick()

    def tick(self):
        if not self.animating:
            return
        delay, batch = SPEEDS[self.speed.get()]
        try:
            for _ in range(batch):
                ev = next(self.gen)
                self.cur = (ev[1], ev[2])
                if ev[0] == "place":
                    self.tries += 1
                else:
                    self.undos += 1
        except StopIteration:
            self.finish()
            return
        self.status.set(f"Solving ... {self.tries} tries, {self.undos} backtracks")
        self.draw()
        self.after_id = self.root.after(delay, self.tick)

    def skip(self):
        if not self.animating:
            return
        if self.after_id:
            self.root.after_cancel(self.after_id)
        for ev in self.gen:
            self.tries += ev[0] == "place"
            self.undos += ev[0] == "undo"
        self.finish()

    def finish(self):
        self.animating, self.after_id, self.cur = False, None, None
        self.solved = {(r, c) for r in range(SIZE) for c in range(SIZE) if (r, c) not in self.givens}
        self.status.set(f"Solved! {self.tries} tries, {self.undos} backtracks.")
        self.draw()

    def stop(self, quiet=False):
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        if self.animating:
            self.animating, self.cur = False, None
            self.board = copy_board(self.puzzle)
            if not quiet:
                self.status.set("Stopped.")
                self.draw()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()