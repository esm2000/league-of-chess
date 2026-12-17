"""Bishop move generation."""

from __future__ import annotations

from src.types import BoardState, GameState, MoveResult, Position
from src.utils.board_analysis import evaluate_current_position
from src.moves._helpers import (
    process_possible_moves_dict,
    _add_marked_for_death_threats,
    _add_sliding_moves,
)

ADJACENT_DIAGONAL_SQUARES = [[1, 1], [1, -1], [-1, -1], [-1, 1]]


def _add_energized_captures_for_move(
    possible_move: Position,
    possible_captures: list[list[Position]],
    threatening_move: list[Position],
    opposing_side: str,
    board_state: BoardState,
) -> None:
    """Add the diagonal-adjacent captures and king threats a fully energized bishop gets from landing on possible_move."""
    # iterate through every adjacent square
    for adjacent_square in ADJACENT_DIAGONAL_SQUARES:
        potential_capture_square = [
            possible_move[0] + adjacent_square[0],
            possible_move[1] + adjacent_square[1],
        ]
        # continue if square is out of bounds
        if (
            potential_capture_square[0] < 0
            or potential_capture_square[0] > 7
            or potential_capture_square[1] < 0
            or potential_capture_square[1] > 7
        ):
            continue
        square = board_state[potential_capture_square[0]][potential_capture_square[1]]
        if not square or not (
            any(opposing_side in piece.get("type", "") for piece in square)
            or any(
                "neutral" in piece.get("type", "") and piece.get("health", 0) == 1
                for piece in square
            )
        ):
            continue
        if any("king" in piece.get("type", "") for piece in square):
            threatening_move.append(possible_move)
        else:
            possible_captures.append([possible_move, potential_capture_square])


def get_moves_for_bishop(
    curr_game_state: GameState,
    prev_game_state: GameState | None,
    curr_position: Position,
) -> MoveResult:
    """Generate all legal moves for a bishop at curr_position."""
    evaluate_current_position(curr_position, curr_game_state)
    piece_in_play = None

    for piece in curr_game_state["board_state"][curr_position[0]][curr_position[1]]:
        if "bishop" in piece["type"]:
            piece_in_play = piece
            side = piece["type"].split("_")[0]
            opposing_side = "white" if side == "black" else "black"
            break

    if not piece_in_play:
        raise Exception(f"No bishop found at position {curr_position}")

    possible_moves = []
    possible_captures = []
    threatening_move = []

    dragon_buff = piece_in_play.get("dragon_buff", 0)

    directions = [[1, 1], [1, -1], [-1, -1], [-1, 1]]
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

    if piece_in_play.get("energize_stacks", 0) == 100:
        # iterate through possible moves
        for possible_move in possible_moves:
            _add_energized_captures_for_move(
                possible_move,
                possible_captures,
                threatening_move,
                opposing_side,
                curr_game_state["board_state"],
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
