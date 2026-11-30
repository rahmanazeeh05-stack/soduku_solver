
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
