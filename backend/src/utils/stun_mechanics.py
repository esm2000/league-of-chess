"""Stun tracking and cleansing for pieces stunned by queen abilities."""

from src.board import iter_pieces
from src.types import GameState


def cleanse_stunned_pieces(new_game_state: GameState) -> None:
    """Remove stun from pieces whose stun duration has expired."""
    for _, _, piece in iter_pieces(new_game_state["board_state"]):
        if (
            piece.get("is_stunned", False)
            and piece.get("turn_stunned_for", 0) < new_game_state["turn_count"]
        ):
            del piece["is_stunned"]
