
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

