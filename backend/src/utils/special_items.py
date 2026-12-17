"""Sword in the Stone spawn and Divine Right buff application."""

import random

from src.types import GameState, MovedPiece, Position


def _get_empty_center_squares(new_game_state: GameState) -> list[Position]:
    """Return the empty squares on rows 2-5 in row, then column order."""
    return [
        [i, j]
        for i in range(2, 6)
        for j in range(8)
        if not new_game_state["board_state"][i][j]
    ]


def spawn_sword_in_the_stone(
    old_game_state: GameState, new_game_state: GameState
) -> None:
    """Spawn sword on a random empty center square every 10 turns."""
    if not (
        new_game_state["turn_count"]
        and not new_game_state["turn_count"] % 10
        and old_game_state["turn_count"] % 10
    ):
        return
    candidate_squares = _get_empty_center_squares(new_game_state)
    if candidate_squares:
        new_game_state["sword_in_the_stone_position"] = random.choice(candidate_squares)


def _grant_check_protection(new_game_state: GameState, moved_piece: MovedPiece) -> None:
    """Add one check_protection stack to the moved piece on its current square."""
    for piece in new_game_state["board_state"][moved_piece["current_position"][0]][
        moved_piece["current_position"][1]
    ]:
        if piece.get("type", "") != moved_piece["piece"].get("type"):
            continue
        if "check_protection" in piece and isinstance(piece["check_protection"], int):
            piece["check_protection"] += 1
        else:
            piece["check_protection"] = 1


def exhaust_sword_in_the_stone(
    new_game_state: GameState, moved_pieces: list[MovedPiece]
) -> None:
    """Grant Divine Right (check_protection) to a king that lands on the sword."""
    for moved_piece in moved_pieces:
        if new_game_state["sword_in_the_stone_position"] == moved_piece[
            "current_position"
        ] and "king" in moved_piece["piece"].get("type"):
            new_game_state["sword_in_the_stone_position"] = None
            _grant_check_protection(new_game_state, moved_piece)
