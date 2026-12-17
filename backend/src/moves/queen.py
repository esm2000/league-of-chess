"""Queen move generation."""

from __future__ import annotations

from src.types import GameState, MoveResult, Position
from src.utils.board_analysis import evaluate_current_position
from src.moves._helpers import (
    process_possible_moves_dict,
    _add_marked_for_death_threats,
    _add_sliding_moves,
)


def get_moves_for_queen(
    curr_game_state: GameState,
    prev_game_state: GameState | None,
    curr_position: Position,
) -> MoveResult:
    """Generate all legal moves for a queen at curr_position."""
    evaluate_current_position(curr_position, curr_game_state)
    piece_in_play = None

    for piece in curr_game_state["board_state"][curr_position[0]][curr_position[1]]:
        if "queen" in piece["type"]:
            piece_in_play = piece
            side = piece["type"].split("_")[0]
            opposing_side = "white" if side == "black" else "black"
            break

    if not piece_in_play:
        raise Exception(f"No queen found at position {curr_position}")

    possible_moves = []
    possible_captures = []
    threatening_move = []

    dragon_buff = piece_in_play.get("dragon_buff", 0)

    directions = [[0, 1], [1, 0], [0, -1], [-1, 0], [1, 1], [-1, 1], [1, -1], [-1, -1]]
    for direction in directions:
        _add_sliding_moves(
            curr_game_state,
            curr_position,
            direction,
            side,
            opposing_side,
            dragon_buff,
            possible_moves,
            possible_captures,
            threatening_move,
        )

    if dragon_buff >= 5:
        _add_marked_for_death_threats(
            possible_moves,
            threatening_move,
            opposing_side,
            curr_game_state["board_state"],
        )

    return process_possible_moves_dict(
        curr_game_state,
        curr_position,
        side,
        {
            "possible_moves": possible_moves,
            "possible_captures": possible_captures,
            "threatening_move": threatening_move,
        },
    )
