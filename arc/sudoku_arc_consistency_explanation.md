# Sudoku Arc Consistency (AC-3)

## Flowchart

```mermaid
flowchart TD
    A["Sudoku Board"] --> B["Initialize Domains"]
    B --> C["Build Arcs / Queue"]
    C --> D["AC-3 Algorithm"]
    D --> E["Revise Xi using Xj"]
    E --> F{"Xi changed?"}
    F -->|No| D
    F -->|Yes| G{"Domain empty?"}
    G -->|Yes| H["Contradiction"]
    G -->|No| I["Add affected Arcs"]
    I --> D
    D --> J["Queue Empty"]
    J --> K["Update Board from Singleton Domains"]
    K --> L["Return Result"]
```

---

## 1. What Is a CSP?

A **Constraint Satisfaction Problem (CSP)** consists of:

- **Variables:** the things whose values we need to determine.
- **Domains:** the possible values each variable can take.
- **Constraints:** rules that restrict which combinations of values are allowed.

For Sudoku:

- Each cell is a variable.
- The domain of an empty cell initially contains possible digits from `1` to `9`.
- The constraints are that a digit cannot repeat in the same row, column, or 3×3 box.

We represent a cell by its coordinate `(row, col)`. For example, `(4, 5)` means row 4, column 5 (using zero-based indexing).

## 2. Imports and Constants

```python
from collections import deque

SIZE = 9
NUMBERS = set(range(1, 10))
```

- `deque` is used as a queue. It lets us efficiently remove the next item using `popleft()`.
- `SIZE` is the board dimension.
- `NUMBERS` is the set `{1, 2, ..., 9}`.

## 3. `get_neighbors(row, col)`

### Purpose

Return all cells that share a row, column, or 3×3 box with the specified cell. These are the cells constrained to have a different value.

```python
def get_neighbors(row, col):
    neighbors = set()

    # Same row
    for c in range(SIZE):
        if c != col:
            neighbors.add((row, c))

    # Same column
    for r in range(SIZE):
        if r != row:
            neighbors.add((r, col))

    # Same 3x3 box
    box_start_row = (row // 3) * 3
    box_start_col = (col // 3) * 3

    for r in range(box_start_row, box_start_row + 3):
        for c in range(box_start_col, box_start_col + 3):
            if (r, c) != (row, col):
                neighbors.add((r, c))

    return neighbors
```

### Finding the box's starting coordinates

```python
box_start_row = (row // 3) * 3
box_start_col = (col // 3) * 3
```

Integer division by 3 identifies which group of three rows or columns contains the cell. Multiplying by 3 gives the first row or column of that group.

For example, for cell `(4, 5)`:

- `4 // 3 = 1`, then `1 * 3 = 3`
- `5 // 3 = 1`, then `1 * 3 = 3`

So its box starts at `(3, 3)` and covers rows 3–5 and columns 3–5.

### Why use a set?

A cell in the same box may also be in the same row or column. A `set` automatically removes duplicate coordinates.

Every Sudoku cell has exactly **20 unique neighbors**:
- 8 other cells in its row
- 8 other cells in its column
- 4 additional cells in its box

## 4. `initialize_domains(board)`

### Purpose

Create a dictionary that maps each cell coordinate to its domain.

```python
def initialize_domains(board):
    domains = {}

    for row in range(SIZE):
        for col in range(SIZE):

            if board[row][col] != 0:
                domains[(row, col)] = {board[row][col]}

            else:
                used_numbers = set()

                for nr, nc in get_neighbors(row, col):
                    if board[nr][nc] != 0:
                        used_numbers.add(board[nr][nc])

                domains[(row, col)] = NUMBERS - used_numbers

    return domains
```

### How it works

1. Visit every cell.
2. If it already contains a digit, its domain is a singleton set, such as `{5}`.
3. If it is empty (`0`), collect the digits currently assigned to its neighbors.
4. Subtract those digits from `{1, ..., 9}` to obtain the initial candidates.

For example, if the neighboring cells currently contain `{2, 5, 7}`, then:

```python
{1, 2, 3, 4, 5, 6, 7, 8, 9} - {2, 5, 7}
```

produces:

```python
{1, 3, 4, 6, 8, 9}
```

This initialization considers the digits already on the board. AC-3 will then propagate additional restrictions between domains.

## 5. `revise(domains, xi, xj)`

### Purpose

Process one directed arc `Xi → Xj`. Remove values from `Xi`'s domain that have no supporting value in `Xj`'s domain.

For Sudoku's constraint `Xi != Xj`, a value `x` in `Xi` is supported if there is at least one value in `Xj` that is different from `x`.

```python
def revise(domains, xi, xj):
    revised = False

    for value in domains[xi].copy():
        has_support = False

        for neighbor_value in domains[xj]:
            if value != neighbor_value:
                has_support = True
                break

        if not has_support:
            domains[xi].remove(value)
            revised = True

    return revised
```

### Example

Suppose:

```python
domains[xi] = {1, 2, 3}
domains[xj] = {2}
```

- `1` is supported because `1 != 2`.
- `2` has no support because the only value in `Xj` is also `2`.
- `3` is supported because `3 != 2`.

Therefore, `2` is removed:

```python
domains[xi] = {1, 3}
```

The function returns `True` because `Xi`'s domain changed.

### Why `.copy()`?

We are removing values from a set while iterating over it. Iterating over `domains[xi].copy()` avoids modifying the set being traversed.

## 6. `arc_consistency(board)`

### Purpose

This function controls the AC-3 process:

1. Initialize domains.
2. Build a queue of all directed arcs.
3. Process arcs until the queue is empty or a contradiction is found.
4. Update the board using singleton domains.
5. Return the result.

```python
def arc_consistency(board):
    domains = initialize_domains(board)

    queue = deque()

    # Initialize all directed arcs
    for xi in domains:
        for xj in get_neighbors(*xi):
            queue.append((xi, xj))

    # Process arcs
    while queue:
        xi, xj = queue.popleft()

        if revise(domains, xi, xj):

            # Check contradiction
            if not domains[xi]:
                return False, domains, board

            # Recheck affected arcs
            for xk in get_neighbors(*xi):
                if xk != xj:
                    queue.append((xk, xi))

    # Update board using singleton domains
    for (row, col), domain in domains.items():
        if len(domain) == 1:
            board[row][col] = next(iter(domain))

    return True, domains, board
```

### 6.1 Initialize the queue

```python
for xi in domains:
    for xj in get_neighbors(*xi):
        queue.append((xi, xj))
```

Each neighboring pair is added as a **directed arc**. Both directions are included: `Xi → Xj` and `Xj → Xi`.

Since there are 81 cells and each has 20 neighbors, the initial queue contains 1,620 directed arcs.

`*xi` unpacks a coordinate tuple. If `xi == (4, 5)`, then `get_neighbors(*xi)` is equivalent to `get_neighbors(4, 5)`.

### 6.2 Process an arc

```python
xi, xj = queue.popleft()
```

Remove the next arc from the front of the queue.

```python
if revise(domains, xi, xj):
```

If revising the arc changed `Xi`'s domain, the other arcs that depend on `Xi` may need to be checked again.

### 6.3 Detect a contradiction

```python
if not domains[xi]:
    return False, domains, board
```

If `Xi` has no possible values left, the current board is inconsistent. AC-3 reports failure.

### 6.4 Re-enqueue affected arcs

```python
for xk in get_neighbors(*xi):
    if xk != xj:
        queue.append((xk, xi))
```

Because `Xi`'s domain changed, neighboring variables may have lost support for some of their values. We therefore add arcs `Xk → Xi` back to the queue so those neighbors can be revised against the new, smaller domain.

We skip `Xj` because the arc `Xj → Xi` is the one we came from; re-enqueuing it here is unnecessary for this step.

### 6.5 Queue becomes empty

When the queue is empty, every arc that needed reconsideration has been processed. The domains are now arc-consistent: every remaining value in a variable's domain has support in each neighboring variable's domain.

**Arc consistency does not necessarily solve the entire Sudoku.** Some cells may still have multiple candidates. Backtracking search is needed to finish solving such boards.

### 6.6 Update the board

```python
for (row, col), domain in domains.items():
    if len(domain) == 1:
        board[row][col] = next(iter(domain))
```

If a domain contains exactly one value, that value is forced by the current propagated constraints, so we write it into the board.

`next(iter(domain))` retrieves the only element of a singleton set. Sets do not support indexing such as `domain[0]`.

## 7. Architecture and Modularity

```text
arc_consistency(board)
│
├── initialize_domains(board)
│   └── get_neighbors(row, col)
│
├── Build initial queue of directed arcs
│
├── AC-3 processing loop
│   ├── revise(domains, xi, xj)
│   ├── Detect empty domains
│   └── Re-enqueue affected arcs
│
├── Update board from singleton domains
│
└── Return result
```

| Function | Responsibility |
|---|---|
| `get_neighbors` | Defines the constraint relationships between cells. |
| `initialize_domains` | Builds the initial candidate set for every cell. |
| `revise` | Enforces one directed constraint arc by removing unsupported values. |
| `arc_consistency` | Coordinates the queue, propagation, contradiction detection, and board update. |

Each function has a focused responsibility, which makes the solver easier to understand, test, debug, and extend.

## 8. Full Code

```python
from collections import deque

SIZE = 9
NUMBERS = set(range(1, 10))


def get_neighbors(row, col):
    neighbors = set()

    # Same row
    for c in range(SIZE):
        if c != col:
            neighbors.add((row, c))

    # Same column
    for r in range(SIZE):
        if r != row:
            neighbors.add((r, col))

    # Same 3x3 box
    box_start_row = (row // 3) * 3
    box_start_col = (col // 3) * 3

    for r in range(box_start_row, box_start_row + 3):
        for c in range(box_start_col, box_start_col + 3):
            if (r, c) != (row, col):
                neighbors.add((r, c))

    return neighbors


def initialize_domains(board):
    domains = {}

    for row in range(SIZE):
        for col in range(SIZE):

            if board[row][col] != 0:
                domains[(row, col)] = {board[row][col]}

            else:
                used_numbers = set()

                for nr, nc in get_neighbors(row, col):
                    if board[nr][nc] != 0:
                        used_numbers.add(board[nr][nc])

                domains[(row, col)] = NUMBERS - used_numbers

    return domains


def revise(domains, xi, xj):
    revised = False

    for value in domains[xi].copy():
        has_support = False

        for neighbor_value in domains[xj]:
            if value != neighbor_value:
                has_support = True
                break

        if not has_support:
            domains[xi].remove(value)
            revised = True

    return revised


def arc_consistency(board):
    domains = initialize_domains(board)

    queue = deque()

    # Initialize all directed arcs
    for xi in domains:
        for xj in get_neighbors(*xi):
            queue.append((xi, xj))

    # Process arcs
    while queue:
        xi, xj = queue.popleft()

        if revise(domains, xi, xj):

            # Check contradiction
            if not domains[xi]:
                return False, domains, board

            # Recheck affected arcs
            for xk in get_neighbors(*xi):
                if xk != xj:
                    queue.append((xk, xi))

    # Update board using singleton domains
    for (row, col), domain in domains.items():
        if len(domain) == 1:
            board[row][col] = next(iter(domain))

    return True, domains, board
```

## 9. Suggested Next Tests

1. Run AC-3 on a Sudoku puzzle and print the board before and after propagation.
2. Inspect the domains of a few cells to see how candidates are removed.
3. Test a contradictory board and confirm that an empty domain is detected.
4. Test a puzzle that AC-3 cannot fully solve.
5. Combine AC-3 with backtracking so the solver can complete puzzles that require guessing.
