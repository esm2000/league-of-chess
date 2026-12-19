"""Gold economy, capture point advantage, and pawn buff assignment."""

from __future__ import annotations


from src.board import iter_pieces
from src.types import GameState, GoldSpent
from .board_analysis import get_piece_value


# Average piece value advantage needed for each pawn buff level.
PAWN_FORWARD_CAPTURE_ADVANTAGE = 2
PAWN_IMMUNITY_ADVANTAGE = 3


def _get_player_side(piece_type: str) -> str | None:
    """Return the first of "white" / "black" named in piece_type, or None for other pieces."""
    for side in ["white", "black"]:
        if side in piece_type:
            return side
    return None


def get_average_piece_value_for_each_side(
    new_game_state: GameState,
) -> dict[str, float]:
    """Return average piece value per side, excluding neutral monsters."""
    piece_values = {"white": 0, "black": 0}
    piece_counts = {"white": 0, "black": 0}

    for _, _, piece in iter_pieces(new_game_state["board_state"]):
        piece_type = piece.get("type", "")
        side = _get_player_side(piece_type)
        if side is None:
            continue
        piece_values[side] += get_piece_value(piece_type)
        piece_counts[side] += 1

    return {
        side: piece_values[side] / piece_counts[side] if piece_counts[side] > 0 else 0
        for side in ["white", "black"]
    }


def update_gold_count(
    old_game_state: GameState, new_game_state: GameState, gold_spent: GoldSpent
) -> None:
    """Award gold for captures and deduct gold spent on purchases."""

    def list_difference(list1: list[str], list2: list[str]) -> list[str]:
        result = list1[:]
        for item in list2:
            if item in result:
                result.remove(item)
        return result

    for side in ["white", "black"]:
        new_game_state["gold_count"][side] = old_game_state["gold_count"][side]
        for piece in list_difference(
            new_game_state["captured_pieces"][side],
            old_game_state["captured_pieces"][side],
        ):
            new_game_state["gold_count"][side] += 1

        new_game_state["gold_count"][side] -= gold_spent[side]


def update_capture_point_advantage(new_game_state: GameState) -> None:
    """Recalculate capture_point_advantage from current piece values."""
    piece_values = get_average_piece_value_for_each_side(new_game_state)
    winning_side = max(piece_values, key=piece_values.get)
    losing_side = min(piece_values, key=piece_values.get)
    capture_point_advantage = piece_values[winning_side] - piece_values[losing_side]

    if capture_point_advantage == 0:
        new_game_state["capture_point_advantage"] = None
    else:
        new_game_state["capture_point_advantage"] = [
            winning_side,
            capture_point_advantage,
        ]


def get_pawn_buff_level(capture_point_advantage: float) -> int:
    """Turn an average piece value advantage into a pawn buff level.

    Level 1 (advantage of at least 2): pawns also capture enemy pawns straight ahead.
    Level 2 (advantage of at least 3): pawns can no longer be captured by enemy pawns.
    """
    if capture_point_advantage >= PAWN_IMMUNITY_ADVANTAGE:
        return 2
    if capture_point_advantage >= PAWN_FORWARD_CAPTURE_ADVANTAGE:
        return 1
    return 0


def reassign_pawn_buffs(new_game_state: GameState) -> None:
    """Recalculate and assign pawn_buff levels based on current piece value advantage."""
    piece_values = get_average_piece_value_for_each_side(new_game_state)
    winning_side = max(piece_values, key=piece_values.get)
    losing_side = min(piece_values, key=piece_values.get)
    capture_point_advantage = piece_values[winning_side] - piece_values[losing_side]
    pawn_buff = get_pawn_buff_level(capture_point_advantage)
    for _, _, piece in iter_pieces(new_game_state["board_state"]):
        if "pawn" not in piece.get("type", ""):
            continue
        if winning_side in piece.get("type", ""):
            piece["pawn_buff"] = pawn_buff
        elif losing_side in piece.get("type", ""):
            piece["pawn_buff"] = 0
