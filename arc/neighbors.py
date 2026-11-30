SIZE = 9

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