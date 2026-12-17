"""Rook move generation."""

from __future__ import annotations

from src.types import GameState, MoveResult, Position
from src.utils.board_analysis import evaluate_current_position
from src.moves._helpers import (
    process_possible_moves_dict,
    _add_marked_for_death_threats,
    _add_sliding_moves,
)


def get_moves_for_rook(
    curr_game_state: GameState,
    prev_game_state: GameState | None,
    curr_position: Position,
) -> MoveResult:
    """Generate all legal moves for a rook at curr_position."""
    evaluate_current_position(curr_position, curr_game_state)
    piece_in_play = None

    for piece in curr_game_state["board_state"][curr_position[0]][curr_position[1]]:
        if "rook" in piece["type"]:
            piece_in_play = piece
            side = piece["type"].split("_")[0]
            opposing_side = "white" if side == "black" else "black"
            break

    if not piece_in_play:
        raise Exception(f"No rook found at position {curr_position}")

    possible_moves = []
    possible_captures = []
    threatening_move = []
    castle_moves = []

    range_limit = 3
    current_turn_count = curr_game_state["turn_count"]

    if current_turn_count >= 15:
        range_limit += (current_turn_count - 10) // 5

    dragon_buff = piece_in_play.get("dragon_buff", 0)

    directions = [[0, 1], [1, 0], [0, -1], [-1, 0]]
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
            range_limit,
        )

    # Define constants for each side
    start_row = 7 if side == "white" else 0
    rook_cols = {"left": 0, "right": 7}
    rook_targets = {"left": 3, "right": 5}

    # Check if king is at starting position and hasn't moved
    king_present = any(
        "king" in piece.get("type", "")
        for piece in curr_game_state["board_state"][start_row][4] or []
    )
    if king_present and not curr_game_state["castle_log"][side]["has_king_moved"]:
        # Determine valid rook moves
        if (
            curr_position == [start_row, rook_cols["left"]]
            and not curr_game_state["castle_log"][side]["has_left_rook_moved"]
        ):
            castle_moves.append([start_row, rook_targets["left"]])
        elif (
            curr_position == [start_row, rook_cols["right"]]
            and not curr_game_state["castle_log"][side]["has_right_rook_moved"]
        ):
            castle_moves.append([start_row, rook_targets["right"]])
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
            "castle_moves": castle_moves,
        },
    )
