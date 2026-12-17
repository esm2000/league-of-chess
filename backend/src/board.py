"""Board iteration helpers shared by the rules, validation and CPU code.

Kept free of imports from the rest of the backend so any module can use it.
"""

from typing import Iterator, Optional

from src.types import BoardState, Piece


def iter_squares(
    board_state: BoardState,
) -> Iterator[tuple[int, int, Optional[list[Piece]]]]:
    """Yield (row, col, square) for every square, row by row. Empty squares are None or []."""
    for row_index, row in enumerate(board_state):
        for col_index, square in enumerate(row):
            yield row_index, col_index, square


def iter_pieces(board_state: BoardState) -> Iterator[tuple[int, int, Piece]]:
    """Yield (row, col, piece) for every piece, row by row and in stacking order within a square."""
    for row_index, col_index, square in iter_squares(board_state):
        for piece in square or ():
            yield row_index, col_index, piece
