from .neighbors import get_neighbors

SIZE = 9
NUMBERS = set(range(1, 10))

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
