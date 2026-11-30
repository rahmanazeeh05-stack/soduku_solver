# Sudoku Backtracking, Puzzle Generator and GUI

This document explains the part of the project that covers **backtracking**, **puzzle generation / input validation**, and the **GUI with its two modes**. It covers three files:

| File | Role |
|---|---|
| `board.py` | Board constants and small helpers (create, copy, print). |
| `backtracking.py` | Rule checking, MRV backtracking solver, input validation, random puzzle generator. |
| `gui.py` | Tkinter GUI: Mode 1 (agent solves a generated puzzle), Mode 2 (user enters a board), live rule checking, animated solving. |

The arc consistency (AC-3) part lives in the `arc/` folder and is documented separately in `arc/sudoku_arc_consistency_explanation.md`.

---

## Flowcharts

### Backtracking solver

```mermaid
flowchart TD
    A["solve_sudoku(board)"] --> B{"is_valid_board?"}
    B -->|No| Z["Return None (invalid input)"]
    B -->|Yes| C["Copy the board"]
    C --> D["backtrack(solution)"]
    D --> E["find_best_empty_cell (MRV)"]
    E --> F{"Any empty cell?"}
    F -->|No| G["Return True (solved)"]
    F -->|Yes| H{"Any candidates?"}
    H -->|No| I["Return False (dead end)"]
    H -->|Yes| J["Try next candidate n"]
    J --> K["board[row][col] = n"]
    K --> L["backtrack(board) recursively"]
    L --> M{"Solved?"}
    M -->|Yes| G
    M -->|No| N["Undo: board[row][col] = EMPTY"]
    N --> O{"More candidates?"}
    O -->|Yes| J
    O -->|No| I
```

### Puzzle generator

```mermaid
flowchart TD
    A["generate_sudoku(clues)"] --> B["Empty 9x9 board"]
    B --> C["solve_sudoku(empty, randomize=True)"]
    C --> D["Complete random valid grid"]
    D --> E["Copy it as the puzzle"]
    E --> F["Pick 81 - clues random positions"]
    F --> G["Set those cells to 0"]
    G --> H["Return puzzle"]
```

### GUI "Solve" action

```mermaid
flowchart TD
    A["Press Solve"] --> B["Build puzzle (Mode 1: givens only, Mode 2: whole board)"]
    B --> C{"Rule conflicts or no solution?"}
    C -->|Yes| D["Show error popup, stop"]
    C -->|No| E["Create backtrack_steps generator"]
    E --> F["tick(): take 1..100 events"]
    F --> G["place: show number, undo: erase number"]
    G --> H["Redraw canvas"]
    H --> I{"Generator finished?"}
    I -->|No| J["Schedule next tick with root.after"]
    J --> F
    I -->|Yes| K["finish(): mark solved cells green, show statistics"]
```

---

## 1. What Is Backtracking?

**Backtracking** is a depth-first search that builds a solution one decision at a time:

1. Pick an unfilled variable (an empty cell).
2. Try one of its legal values.
3. Recurse to fill the rest of the board.
4. If the recursion fails (a later cell has no legal value), **undo** the choice and try the next value.
5. If no value works, return failure to the previous cell, which then tries *its* next value.

Plain backtracking visits cells in a fixed order. This project improves it with **MRV (Minimum Remaining Values)**: always fill the empty cell that has the **fewest legal candidates** next. A cell with one candidate is forced, and a cell with zero candidates is an immediate dead end. Choosing the most constrained cell first makes dead ends show up early, so far fewer branches are explored.

In CSP terms (see the arc consistency document): each cell is a variable, its domain is the digits 1-9, and the constraints say a digit cannot repeat in a row, column or 3x3 box. Backtracking with MRV is the standard search algorithm for such a CSP.

We represent a cell by its coordinate `(row, col)`, zero-based. `(4, 5)` means row 4, column 5, and `0` (`EMPTY`) marks an empty cell.

## 2. `board.py`

### 2.1 Constants

```python
SIZE = 9
BOX_SIZE = 3
EMPTY = 0
```

- `SIZE` is the board dimension (9x9).
- `BOX_SIZE` is the side of a sub-grid (3).
- `EMPTY` is the value that marks an empty cell. Using a named constant instead of a bare `0` makes the code self-explanatory.

### 2.2 `initialize_board()`

**Purpose:** create an empty 9x9 board as a list of 9 lists, each holding 9 zeros.

```python
def initialize_board():
    return [[EMPTY for _ in range(SIZE)]
            for _ in range(SIZE)]
```

A list comprehension is used (instead of `[[0]*9]*9`) so every row is a **separate list**. With `[[0]*9]*9` all nine rows would be the same object and changing one cell would change a whole column.

### 2.3 `copy_board(board)`

**Purpose:** return an independent copy of the board.

```python
def copy_board(board):
    return [row[:] for row in board]
```

`row[:]` copies each row. This is needed because Python lists are mutable and the solver writes into the board. Whenever the program must keep the original (validation, generation, the GUI's puzzle), it works on a copy.

### 2.4 `print_board(board)`

**Purpose:** print the board in the console with separators between boxes (useful for testing without the GUI).

```python
def print_board(board):
    for r in range(SIZE):
        if r % BOX_SIZE == 0 and r != 0:
            print("- - - - - - - - - - -")

        for c in range(SIZE):
            if c % BOX_SIZE == 0 and c != 0:
                print("|", end=" ")

            value = board[r][c]
            print(value if value != EMPTY else ".", end=" ")

        print()
```

A horizontal line is printed before rows 3 and 6, a `|` before columns 3 and 6, and empty cells are shown as `.`.

Example output for the solved assignment puzzle:

```text
7 9 2 | 5 1 3 | 6 4 8 
4 6 5 | 8 7 9 | 3 1 2 
1 3 8 | 2 4 6 | 9 7 5 
- - - - - - - - - - -
5 1 3 | 6 8 4 | 2 9 7 
2 7 9 | 3 5 1 | 8 6 4 
8 4 6 | 9 2 7 | 5 3 1 
- - - - - - - - - - -
6 8 1 | 4 9 2 | 7 5 3 
3 5 7 | 1 6 8 | 4 2 9 
9 2 4 | 7 3 5 | 1 8 6 
```

## 3. `backtracking.py`

### 3.1 Imports

```python
import random
from board import *
```

- `random` is used to shuffle candidates and to choose cells to remove when generating puzzles.
- `from board import *` brings in `SIZE`, `BOX_SIZE`, `EMPTY`, `initialize_board` and `copy_board`.

### 3.2 `is_valid(board, row, col, n)`

**Purpose:** answer the question "can digit `n` be placed at `(row, col)` without breaking a Sudoku rule?" This is the constraint check used by everything else.

```python
def is_valid(board, row, col, n):
    for c in range(SIZE):
        if board[row][c] == n:
            return False

    for r in range(SIZE):
        if board[r][col] == n:
            return False

    start_row = (row // BOX_SIZE) * BOX_SIZE
    start_col = (col // BOX_SIZE) * BOX_SIZE

    for r in range(start_row, start_row + BOX_SIZE):
        for c in range(start_col, start_col + BOX_SIZE):
            if board[r][c] == n:
                return False

    return True
```

**How it works**

1. Scan the whole row. If `n` is already there, return `False`.
2. Scan the whole column. Same test.
3. Find where the 3x3 box starts, then scan its 9 cells.
4. If none of the three scans found `n`, the placement is legal.

**Finding the box's starting coordinates**

```python
start_row = (row // BOX_SIZE) * BOX_SIZE
start_col = (col // BOX_SIZE) * BOX_SIZE
```

Integer division by 3 says which group of three rows/columns contains the cell, and multiplying by 3 gives the first row/column of that group. For cell `(4, 5)`: `4 // 3 = 1` so `start_row = 3`, `5 // 3 = 1` so `start_col = 3`. The box covers rows 3-5 and columns 3-5.

**Note:** the function does not skip the cell `(row, col)` itself. When the cell is empty this does not matter. When checking a cell that already holds a number (see `is_valid_board`), the number must be removed first, otherwise it would conflict with itself.

**Example** (assignment puzzle, cell `(0, 2)`, which is empty). Row 0 contains 7, 9, 1, 3, 6, column 2 contains 6, 1, 4, and the top-left box contains 7, 9, 4, 1:

```python
is_valid(board, 0, 2, 5)   # True  - 5 is not in the row, column or box
is_valid(board, 0, 2, 7)   # False - 7 is already in the row
is_valid(board, 0, 2, 4)   # False - 4 is already in the column and the box
```

### 3.3 `is_valid_board(board)`

**Purpose:** check the *initial* board that the user typed or loaded. Does any number already break a rule?

```python
def is_valid_board(board):
    for r in range(SIZE):
        for c in range(SIZE):
            n = board[r][c]

            if n != EMPTY:
                board[r][c] = EMPTY
                valid = is_valid(board, r, c, n)
                board[r][c] = n

                if not valid:
                    return False

    return True
```

**How it works**

1. Visit every cell that contains a number.
2. Temporarily set that cell to `EMPTY`, so the number is not compared with itself.
3. Ask `is_valid` whether the number could legally be placed there.
4. Restore the number.
5. If any number fails, the board is invalid.

Example: if the assignment puzzle gets a second `7` in row 0 (at `(0, 2)`), `is_valid_board` returns `False`. The untouched puzzle returns `True`.

### 3.4 `get_candidates(board, row, col)`

**Purpose:** return every digit that can legally go into an empty cell. This is the cell's current **domain**.

```python
def get_candidates(board, row, col):
    candidates = []

    for n in range(1, SIZE + 1):
        if is_valid(board, row, col, n):
            candidates.append(n)

    return candidates
```

It simply tests the digits 1 to 9 with `is_valid`.

**Example** (assignment puzzle):

```python
get_candidates(board, 0, 2)   # [2, 5, 8]
get_candidates(board, 4, 0)   # [2, 9]
```

### 3.5 `find_best_empty_cell(board)` (MRV)

**Purpose:** choose which empty cell to fill next: the one with the **fewest candidates**.

```python
def find_best_empty_cell(board):
    best_cell = None
    best_candidates = None

    for r in range(SIZE):
        for c in range(SIZE):

            if board[r][c] == EMPTY:

                candidates = get_candidates(board, r, c)

                if len(candidates) == 0:
                    return r, c, []

                if (best_candidates is None or
                    len(candidates) < len(best_candidates)):

                    best_cell = (r, c)
                    best_candidates = candidates

                    if len(best_candidates) == 1:
                        return r, c, best_candidates

    if best_cell is None:
        return None

    return best_cell[0], best_cell[1], best_candidates
```

**Return values**

| Return value | Meaning |
|---|---|
| `None` | There are no empty cells left: the board is complete. |
| `(r, c, [])` | Cell `(r, c)` has **no** legal digit: dead end. |
| `(r, c, [n1, n2, ...])` | The most constrained empty cell and its candidates. |

**Two early exits make it faster**

1. A cell with **zero** candidates is returned immediately, because the current branch can never succeed.
2. A cell with **one** candidate is returned immediately, because no cell can be more constrained than that.

**Example:** for the assignment puzzle the first call returns `(3, 4, [8])`. Cell `(3, 4)` can only hold an 8, so the solver fills it first without any guessing.

### 3.6 `backtrack(board, randomize=False)`

**Purpose:** the recursive backtracking solver. It fills `board` **in place** and returns `True` if it found a solution.

```python
def backtrack(board, randomize=False):
    result = find_best_empty_cell(board)

    if result is None:
        return True

    row, col, candidates = result

    if not candidates:
        return False

    if randomize:
        random.shuffle(candidates)

    for n in candidates:
        board[row][col] = n

        if backtrack(board, randomize):
            return True

        board[row][col] = EMPTY

    return False
```

**Step by step**

1. **Base case, solved:** `find_best_empty_cell` returned `None`, so every cell is filled. Return `True`.
2. **Base case, dead end:** the chosen cell has no candidates. Return `False` so the caller undoes its last choice.
3. **Optional shuffle:** with `randomize=True` the candidates are tried in random order. This is what makes the generator produce a different full grid each time.
4. **Try each candidate:** write `n` into the cell and recurse.
5. **Success propagates upward:** if the recursive call returns `True`, return `True` immediately and leave the board as it is.
6. **Undo:** if the recursive call failed, reset the cell to `EMPTY` (this is the actual "backtracking") and try the next candidate.
7. **All candidates failed:** return `False`.

The recursion depth never exceeds the number of empty cells (at most 81), so Python's recursion limit is not a problem.

### 3.7 `solve_sudoku(board, randomize=False)`

**Purpose:** safe public entry point. Returns a **solved copy**, or `None` if the board is invalid or unsolvable. The original board is never modified.

```python
def solve_sudoku(board, randomize=False):
    if not is_valid_board(board):
        return None

    solution = copy_board(board)

    if backtrack(solution, randomize):
        return solution

    return None
```

1. Reject boards that already break a rule (`is_valid_board`).
2. Copy the board, so the caller's board stays untouched.
3. Run the solver on the copy.
4. Return the solved copy, or `None` if the search found no solution.

This one function is used in three ways:

- **Solving** a puzzle.
- **Validating** user input: `solve_sudoku(board) is not None` means "the puzzle is solvable" (this is the validation the assignment requires).
- **Generating** a full grid: `solve_sudoku(empty_board, randomize=True)`.

### 3.8 `generate_sudoku(clues=35)`

**Purpose:** create a random puzzle that is guaranteed to be solvable. `clues` is the number of cells that stay filled.

```python
def generate_sudoku(clues=35):
    if type(clues) is not int or not 0 <= clues <= SIZE * SIZE:
        raise ValueError("Clues must be between 0 and 81.")

    empty_board = initialize_board()

    complete_board = solve_sudoku(empty_board, randomize=True)

    puzzle = copy_board(complete_board)

    positions = random.sample(range(SIZE * SIZE), SIZE * SIZE - clues)

    for pos in positions:
        row = pos // SIZE
        col = pos % SIZE
        puzzle[row][col] = 0

    return puzzle
```

**Step by step**

1. **Validate the argument.** `clues` must be an integer from 0 to 81, otherwise `ValueError` is raised.
2. **Start from an empty board.**
3. **Create a complete valid grid.** Backtracking with `randomize=True` fills the empty board, trying candidates in random order, so each run gives a different full grid.
4. **Copy it** so the complete solution is not destroyed.
5. **Choose the cells to blank.** `random.sample(range(81), 81 - clues)` selects that many *distinct* positions.
6. **Blank them.** A flat position `pos` is converted back to a coordinate: `row = pos // 9`, `col = pos % 9`.

**Why the puzzle is always solvable:** it is made by deleting numbers from a complete valid grid, so at least one solution (the original grid) always exists. This is how the assignment's requirement "backtracking is needed to generate a random puzzle to ensure it is solvable" is satisfied.

**Difficulty** is controlled only by the number of clues (the GUI uses Easy = 40, Medium = 32, Hard = 26). Fewer clues usually means more empty cells and more search.

## 4. `gui.py`

### 4.1 Imports and constants

```python
import tkinter as tk
from tkinter import ttk, messagebox

from board import *
from backtracking import *

CELL, PAD = 60, 12
CLUES = {"Easy": 40, "Medium": 32, "Hard": 26}
SPEEDS = {1: (400, 1), 2: (150, 1), 3: (50, 1), 4: (15, 1), 5: (5, 5), 6: (1, 25), 7: (1, 100)}
```

- `tkinter` is Python's built-in GUI library, `ttk` provides themed widgets, and `messagebox` shows popups.
- `CELL` is the pixel size of one square, `PAD` the margin around the grid (canvas size = `9*60 + 2*12 = 564` pixels).
- `CLUES` maps each difficulty to the number of given cells passed to `generate_sudoku`.
- `SPEEDS` maps the speed slider (1-7) to `(delay in ms between ticks, number of solver steps per tick)`. Slow speeds show one step every few hundred milliseconds. Fast speeds process up to 100 steps per tick so large searches still finish quickly.

`SAMPLE` is the puzzle printed in the assignment PDF, as a 9x9 list. The "Load PDF sample" button uses it.

### 4.2 `find_conflicts(board)`

**Purpose:** find every number on the board that breaks a rule. The GUI uses it to paint cells red.

```python
def find_conflicts(board):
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
```

It uses the same "remove the number, then test it" trick as `is_valid_board`, but instead of stopping at the first problem it **collects all** offending cells in a set. If two cells share a digit in a row, **both** are reported, so both turn red.

### 4.3 `reason(board, r, c)`

**Purpose:** say *which* rule a conflicting number breaks, for the status message.

```python
def reason(board, r, c):
    n = board[r][c]
    if any(board[r][k] == n for k in range(SIZE) if k != c):
        return "row"
    if any(board[k][c] == n for k in range(SIZE) if k != r):
        return "column"
    return "3x3 box"
```

It checks the row first, then the column, and otherwise reports the box. The cell itself is skipped (`k != c`, `k != r`). Example message: `VIOLATION: 7 already exists in this row.`

### 4.4 `backtrack_steps(board)`: the solver as a step generator

**Purpose:** the same algorithm as `backtrack()`, rewritten as a Python **generator** so the GUI can watch every decision.

```python
def backtrack_steps(board):
    result = find_best_empty_cell(board)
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
```

**Why a generator?** The recursive `backtrack()` runs to completion in one call, so the GUI would only ever see the final answer. A generator can **pause** at each `yield` and be resumed later. The GUI asks for one event, redraws, waits a few milliseconds, then asks for the next. This keeps the window responsive.

**Events produced**

| Event | Meaning | GUI effect |
|---|---|---|
| `("place", r, c, n)` | the solver wrote `n` into `(r, c)` | the number appears, cell highlighted orange |
| `("undo", r, c)` | the solver removed the number (backtrack) | the number disappears, cell highlighted orange |

**`yield from`** runs the recursive call as a sub-generator and forwards all its events to the caller, so the whole recursion appears as one flat stream of events. The value after `return` in a generator is delivered to `yield from` as its result, which is how `if (yield from backtrack_steps(board))` still receives `True`/`False`.

The generator **modifies the board it is given in place**, exactly like `backtrack()`. The GUI therefore passes `self.board` and simply redraws it after every step.

**Example:** on the assignment puzzle the generator produces 43 `place` events and **0 `undo` events**. The puzzle has 43 empty cells, and MRV alone always found a cell with a forced choice, so the solver never had to backtrack. On harder (fewer-clue) generated puzzles `undo` events do appear.

### 4.5 The `App` class

#### 4.5.1 State (`__init__`)

| Attribute | Meaning |
|---|---|
| `board` | the 9x9 list currently displayed (and edited / solved) |
| `puzzle` | the puzzle the solver started from (used by Stop to restore the board) |
| `givens` | set of `(r, c)` cells that belong to the puzzle (shown in black bold) |
| `solved` | set of cells filled by the agent (shown in green) |
| `sel` | selected cell, or `None` |
| `cur` | cell the solver touched in the last event (orange highlight) |
| `conflicts` | set of cells currently breaking a rule (red) |
| `gen` | the active `backtrack_steps` generator |
| `after_id` | id of the pending `root.after` timer (so it can be cancelled) |
| `animating` | `True` while the agent is solving |
| `tries`, `undos` | counters for the statistics shown at the end |
| `mode`, `level`, `speed`, `status` | Tk variables bound to the radio buttons, difficulty box, slider and status label |

#### 4.5.2 Layout

- **Left:** a `Canvas` with the 9x9 grid, with the status label under it. Mouse clicks and key presses on the canvas are bound to `click` and `key`.
- **Right:** the two mode radio buttons, the difficulty combobox, the buttons (New random puzzle, Load PDF sample, Clear / Reset, Validate input, Check my entries, Solve (animated), Skip animation, Stop) and the speed slider.

At the end of `__init__`, `new_puzzle()` is called so the window starts in Mode 1 with a ready puzzle.

#### 4.5.3 `draw()`

The whole canvas is cleared and redrawn from the current state on every update. For each cell:

1. **Background colour** (later rules override earlier ones):

| Colour | Meaning |
|---|---|
| white | normal cell |
| pink `#ffc9c9` | the number breaks a rule |
| orange `#ffcc80` | the cell the solver just placed / undid |
| light blue `#bbdefb` | the cell selected by the user (not while animating) |

2. **Number colour:**

| Colour | Meaning |
|---|---|
| black, bold | given cell (in Mode 2, any digit the user typed before solving) |
| green | filled by the agent |
| blue | typed by the user in Mode 1 |

3. After all cells, the grid lines are drawn, **thick (width 3)** every third line to show the 3x3 boxes and thin elsewhere.

#### 4.5.4 Input: `click`, `key`, `put`

**`click(e)`** converts the mouse position to a cell: `col = (x - PAD) // CELL`, `row = (y - PAD) // CELL`. If it lies inside the grid, the cell is selected. The canvas also takes keyboard focus so key presses reach it.

**`key(e)`** handles the keyboard. It does nothing if no cell is selected or while the agent is animating.

| Key | Action |
|---|---|
| arrows | move the selection (wraps around the edges) |
| `1`-`9` | put that digit in the selected cell |
| `0`, Backspace, Delete | clear the cell |
| anything else | ignored |

The test `e.char and e.char in "123456789"` first checks that `e.char` is not empty. Without that check an empty string would pass the `in` test, because `"" in "123"` is `True` in Python.

**`put(r, c, n)`** is where the interactive rule checking happens (the bonus requirement):

1. In Mode 1, given cells are locked. The status says "Given cells cannot be changed."
2. Write `n` into the board and drop the cell from `solved`.
3. Recompute `conflicts` for the **whole board** with `find_conflicts`.
4. Set the status message:
   - cleared cell: "Cell cleared."
   - the new number is in `conflicts`: `VIOLATION: <n> already exists in this <row/column/3x3 box>.`
   - board full and no conflicts: "Board complete and valid - solved!"
   - otherwise: "`<n>` is allowed here."
5. Redraw.

A violating number is **not rejected**. It is placed and highlighted, so the user can see the mistake and fix it.

#### 4.5.5 Puzzle operations

- **`reset()`**: stop any animation silently, clear `cur`, `conflicts`, `solved`. Every operation below starts with it.
- **`change_mode()`**: Mode 1 generates a new puzzle. Mode 2 empties the board and `givens` so the user can type their own.
- **`new_puzzle()`**: `generate_sudoku(CLUES[level])`, then record the non-zero cells as `givens` and show "New Medium puzzle (32 clues)."
- **`load_sample()`**: copy `SAMPLE` into the board. In Mode 1 its digits become locked givens, in Mode 2 they stay editable.
- **`clear()`**: in Mode 1 erase everything except the givens (back to the starting puzzle). In Mode 2 wipe the whole board.

#### 4.5.6 Validation: `validate()` and `check()`

```python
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
```

This is the assignment's "use backtracking to validate the input" requirement. Two different problems are detected:

1. **Rule violation:** a number already clashes with another. Both cells turn red.
2. **No violation, but unsolvable:** every number is legal on its own, yet no way to complete the board exists. Only the full backtracking search can discover this.

`check()` currently calls `validate()`.

#### 4.5.7 Solving: `solve`, `tick`, `skip`, `finish`, `stop`

**`solve()`**

1. Ignore the click if the agent is already running.
2. Build the puzzle. In **Mode 1** only the givens are kept (the user's guesses are removed, the agent starts from the original puzzle). In **Mode 2** the whole board is the puzzle.
3. Reject it with a popup if it has conflicts or `solve_sudoku` returns `None`.
4. Store `puzzle`, set `givens` to its non-zero cells, work on a copy in `self.board`.
5. Reset counters, create `backtrack_steps(self.board)`, set `animating = True`, call `tick()`.

**`tick()`** runs the animation:

```python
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
```

Each tick takes `batch` events, redraws, and schedules itself again with `root.after(delay, ...)`. This is the standard Tkinter way to animate: the window keeps handling clicks between ticks and never freezes. When the generator is exhausted it raises `StopIteration`, which means the search is over, and `finish()` is called.

**`skip()`** cancels the timer, runs the generator to the end in a loop (counting events), and calls `finish()`. The speed slider only changes the timing of the next tick, so it can be moved during a run.

**`finish()`** ends the animation, marks every non-given cell as `solved` (green), and shows "Solved! N tries, M backtracks."

**`stop()`** cancels the timer, stops animating, and restores `self.board` from `self.puzzle`. It is also called silently by `reset()`.

### 4.6 The two modes in practice

**Mode 1: AI solves a generated puzzle**

1. Choose Easy / Medium / Hard and press **New random puzzle** (`generate_sudoku`).
2. Press **Solve (animated)**. Orange marks the cell the agent is working on. Numbers appear on `place` and disappear on `undo`.
3. Use **Skip animation** for an immediate result, **Stop** to cancel, **Clear / Reset** to return to the starting puzzle.
4. The user may also play: typing in empty cells is checked live, and given cells are locked.

**Mode 2: user enters the board, then the agent solves it**

1. Switch to Mode 2. The board is empty and every cell is editable.
2. Click a cell and type digits. Rule violations turn red as you type.
3. **Validate input** runs the backtracking check, or **Load PDF sample** fills in the assignment puzzle.
4. **Solve (animated)** solves the board. An invalid board gives an error popup instead.

### 4.7 Error handling summary

| Situation | Behaviour |
|---|---|
| Non-digit key | ignored |
| Typed number breaks a rule | placed, red highlight, message names the rule |
| Editing a given cell (Mode 1) | refused with a message |
| Typing while the agent animates | ignored |
| Validate on a rule-breaking board | INVALID, offending cells red |
| Board with no violation but no solution | INVALID after backtracking search |
| Solve on an invalid board | error popup, solver not started |
| Solve on a full valid board | finishes immediately |

## 5. Architecture and Modularity

```text
gui.py (App)
│
├── New random puzzle ──▶ generate_sudoku(clues)
│                          └── solve_sudoku(empty, randomize=True)
│                              ├── is_valid_board
│                              └── backtrack
│                                  └── find_best_empty_cell ─▶ get_candidates ─▶ is_valid
│
├── Typing a number ───▶ find_conflicts ─▶ is_valid          (live rule check)
│
├── Validate input ────▶ find_conflicts + solve_sudoku       (backtracking validation)
│
└── Solve (animated) ──▶ backtrack_steps (generator, same MRV logic)
                          └── find_best_empty_cell ─▶ get_candidates ─▶ is_valid
```

| Function / class | File | Responsibility |
|---|---|---|
| `initialize_board`, `copy_board`, `print_board` | `board.py` | create, copy and print boards |
| `is_valid` | `backtracking.py` | row / column / box check for one placement |
| `is_valid_board` | `backtracking.py` | detect rule violations in an input board |
| `get_candidates` | `backtracking.py` | legal digits of one empty cell |
| `find_best_empty_cell` | `backtracking.py` | MRV cell selection, dead-end detection |
| `backtrack` | `backtracking.py` | recursive solver (in place) |
| `solve_sudoku` | `backtracking.py` | validate + solve, returns a copy or `None` |
| `generate_sudoku` | `backtracking.py` | random solvable puzzle |
| `find_conflicts`, `reason` | `gui.py` | list violating cells and explain the broken rule |
| `backtrack_steps` | `gui.py` | solver as a step generator for the animation |
| `App` | `gui.py` | window, drawing, input, modes, animation |

The GUI never re-implements the rules. It reuses `is_valid` and `find_best_empty_cell`, so there is a single definition of "legal move" and of the MRV heuristic.

## 6. Complexity and Measured Behaviour

- `is_valid` does at most 9 + 9 + 9 comparisons. `get_candidates` calls it 9 times. `find_best_empty_cell` evaluates every empty cell (up to 81) on **every** recursive call.
- The worst case of backtracking is exponential in the number of empty cells, but MRV prunes most of the tree. Typical 9x9 puzzles are solved in a few milliseconds.
- Sample runs of the step generator, without any GUI delay (8 random puzzles per level, one machine, so treat them as an order of magnitude only):

| Level | Clues | Average events (place + undo) | Average time | Slowest run |
|---|---|---|---|---|
| Easy | 40 | about 45 | about 1.0 ms | about 1.6 ms |
| Medium | 32 | about 57 | about 1.8 ms | about 3.1 ms |
| Hard | 26 | about 140 | about 4.9 ms | about 12 ms |

- On the assignment puzzle: 43 empty cells, 43 placements, **0 backtracks**.

For the report, re-run these measurements on your own machine (for example with `time.perf_counter()` around `solve_sudoku` on several generated puzzles per level) and quote your numbers.

## 7. Assumptions and Limitations

- **Uniqueness is not enforced.** `generate_sudoku` removes cells at random, so a puzzle can have more than one solution. It is always *solvable*, which is what the assignment requires.
- **Difficulty is only the clue count.** Two puzzles with the same clue count can differ a lot in how hard they are.
- **"Check my entries" is the same as "Validate input".** It finds rule violations and unsolvable boards, but it cannot tell the player that a legal number is simply wrong for the final solution.
- **No time limit on validation.** `solve_sudoku` is not interrupted. A sparse board with a hidden contradiction can take a long time and freeze the window while it runs.
- **Mode 1 validates before animating.** `solve()` runs `solve_sudoku` once to validate and then solves again step by step, so the work is done twice. At this size the cost is negligible.
- **Zero-based coordinates** are used internally (`(0, 0)` is the top-left cell).

## 8. How This Part Connects to the AC-3 Part

The GUI is built around a stream of step events, so another solver can be plugged in by yielding events in the same style as `backtrack_steps`. For AC-3 the events would be of types such as "revise arc `(Xi, Xj)` and remove value v from `Xi`" and "assign singleton". The GUI would need a way to choose the solver, extra handling for these event types, and a place to show the domains. Backtracking stays in the project in any case, because the assignment asks for it to validate inputs and generate puzzles, and because AC-3 alone cannot finish every puzzle (see section 6.5 of the arc consistency document).

## 9. Suggested Tests

1. Solve the assignment puzzle and print it with `print_board`. Check it against the solved grid in section 2.4.
2. Call `is_valid` for a digit that is in the row, one that is in the column, one that is in the box, and one that is legal.
3. Make a board with a duplicate digit in a row and confirm that `is_valid_board` returns `False` and `solve_sudoku` returns `None`.
4. Make a board with no duplicate that cannot be completed and confirm that `solve_sudoku` returns `None`.
5. Generate 20 puzzles per level, confirm `solve_sudoku` solves every one, and record the average solve time.
6. In the GUI, type a duplicate digit and check the red highlight and the message. Then check that a given cell cannot be edited in Mode 1.
7. In the GUI, press Stop in the middle of an animation and check that the puzzle is restored.
8. Try `generate_sudoku(82)` and `generate_sudoku(-1)` and confirm that they raise `ValueError`.

## 10. Full Code

### 10.1 `board.py`

```python
SIZE = 9
BOX_SIZE = 3
EMPTY = 0


def initialize_board():
    
    return [[EMPTY for _ in range(SIZE)]
            for _ in range(SIZE)]


def copy_board(board):
    
    return [row[:] for row in board]




def print_board(board):
    
    for r in range(SIZE):
        if r % BOX_SIZE == 0 and r != 0:
            print("- - - - - - - - - - -")

        for c in range(SIZE):
            if c % BOX_SIZE == 0 and c != 0:
                print("|", end=" ")

            value = board[r][c]
            print(value if value != EMPTY else ".", end=" ")

        print()
```

### 10.2 `backtracking.py`

```python
import random

from board  import *
import random

def is_valid(board, row, col, n):
    """Check whether n can be placed at (row, col)."""

    
    for c in range(SIZE):
        if board[row][c] == n:
            return False

    for r in range(SIZE):
        if board[r][col] == n:
            return False

    start_row = (row // BOX_SIZE) * BOX_SIZE
    start_col = (col // BOX_SIZE) * BOX_SIZE

    for r in range(start_row, start_row + BOX_SIZE):
        for c in range(start_col, start_col + BOX_SIZE):
            if board[r][c] == n:
                return False

    return True


def is_valid_board(board):
    """Check if the initial board violates Sudoku rules."""

    for r in range(SIZE):
        for c in range(SIZE):
            n = board[r][c]

            if n != EMPTY:
                # Temporarily remove the current value to check if it can go there
                board[r][c] = EMPTY

                valid = is_valid(board, r, c, n)

                # Restore 
                board[r][c] = n

                if not valid:
                    return False

    return True


def get_candidates(board, row, col):
    """Return all valid numbers for an empty cell"""

    candidates = []

    for n in range(1, SIZE + 1):
        if is_valid(board, row, col, n):
            candidates.append(n)

    return candidates


def find_best_empty_cell(board):
    """
    Find the empty cell with the fewest candidates
    Uses MRV 
    """

    best_cell = None
    best_candidates = None

    for r in range(SIZE):
        for c in range(SIZE):

            if board[r][c] == EMPTY:

                candidates = get_candidates(board, r, c)

                # No possible values
                if len(candidates) == 0:
                    return r, c, []

                if (best_candidates is None or
                    len(candidates) < len(best_candidates)):

                    best_cell = (r, c)
                    best_candidates = candidates

                    #no better than one candidate
                    if len(best_candidates) == 1:
                        return r, c, best_candidates

    # No empty cells
    if best_cell is None:
        return None

    return best_cell[0], best_cell[1], best_candidates


def backtrack(board, randomize=False):
    """Solve the board using recursive backtracking."""

    result = find_best_empty_cell(board)

    # All cells are filled
    if result is None:
        return True

    row, col, candidates = result

   
    if not candidates:
        return False

    # Randomize choices when generating a puzzle
    if randomize:
        random.shuffle(candidates)

    for n in candidates:

        
        board[row][col] = n

        
        if backtrack(board, randomize):
            return True

        
        board[row][col] = EMPTY

    return False


def solve_sudoku(board, randomize=False):
    """
    Return a solved copy of the board.
    Return None if the board is invalid or unsolvable.
    """

    if not is_valid_board(board):
        return None

    solution = copy_board(board)

    if backtrack(solution, randomize):
        return solution

    return None





def generate_sudoku(clues=35):
    """
    Generate a Sudoku puzzle.

    clues: number of cells to keep filled (0-81).
    """

    if type(clues) is not int or not 0 <= clues <= SIZE * SIZE:
        raise ValueError("Clues must be between 0 and 81.")

    # Step 1: Create an empty board
    empty_board = initialize_board()

    # Step 2: Generate a complete valid solution
    complete_board = solve_sudoku(
        empty_board,
        randomize=True
    )

    # Step 3: Copy the complete board
    puzzle = copy_board(complete_board)

    # Step 4: Select random positions to remove
    positions = random.sample(
        range(SIZE * SIZE),
        SIZE * SIZE - clues
    )

    for pos in positions:
        row = pos // SIZE
        col = pos % SIZE

        puzzle[row][col] = 0

    return puzzle
```

### 10.3 `gui.py`

```python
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
```

