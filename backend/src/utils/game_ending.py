"""Draw and stalemate detection."""

import collections

from src.board import iter_pieces
import src.moves as moves
from src.log import logger
from src.types import GameState
from .check_checkmate import can_king_move, _has_marked_for_death_pieces


def handle_draw_conditions(
    old_game_state: GameState, new_game_state: GameState
) -> None:
    """Check for draws: only kings remaining, king immobile with no other moves, or no moves possible."""
    # condition: only kings are left on board
    piece_log = collections.Counter()

    for _, _, piece in iter_pieces(new_game_state["board_state"]):
        piece_type = piece.get("type", "")
        if "white" in piece_type or "black" in piece_type:
            piece_log[piece_type] += 1

    if "white_king" in piece_log and "black_king" in piece_log and len(piece_log) == 2:
        logger.info("BOTH DEFEATS set to True: Only kings remaining on board")
        new_game_state["white_defeat"] = True
        new_game_state["black_defeat"] = True

    # condition: where only moves available will place current player in check
    side_that_should_be_moving_next_turn = (
        "white" if not new_game_state["turn_count"] % 2 else "black"
    )
    only_king_can_move = True
    is_king_immobile = False
    for row_index, col_index, piece in iter_pieces(new_game_state["board_state"]):
        piece_type = piece.get("type", "")
        if side_that_should_be_moving_next_turn not in piece_type:
            continue
        moves_info = moves.get_moves(
            old_game_state, new_game_state, [row_index, col_index], piece
        )
        if moves_info["possible_moves"] and "king" not in piece_type:
            only_king_can_move = False
            break
        elif not moves_info["possible_moves"] and "king" in piece_type:
            is_king_immobile = True

    if (
        only_king_can_move
        and is_king_immobile
        and not _has_marked_for_death_pieces(
            new_game_state, side_that_should_be_moving_next_turn
        )
    ):
        logger.info("BOTH DEFEATS set to True: Only king can move and king is immobile")
        new_game_state["white_defeat"] = True
        new_game_state["black_defeat"] = True

    # condition: no moves are available
    tie_game_if_no_moves_are_possible_next_turn(old_game_state, new_game_state)


def tie_game_if_no_moves_are_possible_next_turn(
    old_game_state: GameState, new_game_state: GameState
) -> None:
    """Set both sides as defeated if the side to move has no legal moves next turn."""
    if new_game_state["white_defeat"] or new_game_state["black_defeat"]:
        return

    all_stunned = are_all_non_king_pieces_stunned(new_game_state, reverse=True)
    if all_stunned:
        return

    old_game_turn_count = old_game_state["turn_count"]
    new_game_turn_count = new_game_state["turn_count"]
    side_that_should_be_moving_next_turn = (
        "white" if not new_game_turn_count % 2 else "black"
    )

    if _has_marked_for_death_pieces(
        new_game_state, side_that_should_be_moving_next_turn
    ):
        return

    if can_king_move(
        old_game_state,
        new_game_state,
        turn_incremented=old_game_turn_count == new_game_turn_count,
    ):
        return

    tie_game = True
    for i, j, piece in iter_pieces(new_game_state["board_state"]):
        if side_that_should_be_moving_next_turn not in piece.get(
            "type", ""
        ) or "king" in piece.get("type", ""):
            continue
        if (
            len(
                moves.get_moves(old_game_state, new_game_state, [i, j], piece)[
                    "possible_moves"
                ]
            )
            > 0
        ):
            tie_game = False
            break

    if tie_game:
        logger.info(
            "BOTH DEFEATS set to True: No moves possible for next turn (tie game)"
        )
        new_game_state["white_defeat"] = True
        new_game_state["black_defeat"] = True


def are_all_non_king_pieces_stunned(
    new_game_state: GameState, reverse: bool = False
) -> bool:
    """Return True if all non-king pieces for the side to move are stunned."""
    new_game_turn_count = new_game_state["turn_count"]
    side_that_should_be_moving_next_turn = (
        "white" if not new_game_turn_count % 2 else "black"
    )
    if reverse:
        side_that_should_be_moving_next_turn = (
            "white" if side_that_should_be_moving_next_turn == "black" else "black"
        )

    has_non_king_pieces = False
    all_stunned = True

    for _, _, piece in iter_pieces(new_game_state["board_state"]):
        if piece.get("type", "").split("_")[
            0
        ] != side_that_should_be_moving_next_turn or "king" in piece.get("type", ""):
            continue
        has_non_king_pieces = True
        if not piece.get("is_stunned", False):
            all_stunned = False

    return has_non_king_pieces and all_stunned
