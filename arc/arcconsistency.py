from collections import deque

from .neighbors import get_neighbors
from .domain import initialize_domains


def revise(domains, xi, xj):
    revised = False

    for value in domains[xi].copy():

        # Constraint: Xi != Xj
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

    while queue:

        xi, xj = queue.popleft()

        if revise(domains, xi, xj):

            # Empty domain means contradiction
            if not domains[xi]:
                return False, domains, board

            # Xi changed, so its other neighbors
            # must be checked again
            for xk in get_neighbors(*xi):

                if xk != xj:
                    queue.append((xk, xi))

    # Update board with singleton domains
    for (row, col), domain in domains.items():

        if len(domain) == 1:
            board[row][col] = next(iter(domain))

    return True, domains, board