"""The checked king is auto-selected when the turn passes to its side."""

import copy

from fastapi import Response

import src.api as api
from src.cpu_player import build_purchased_piece
from src.utils.game_state import clear_game
from tests.test_utils import select_black_piece

WHITE_KING_SQUARE = [7, 3]


def _setup_queen_check_position(game):
    """Black queen can capture a pawn with check, earning a queen reset."""
    state = copy.deepcopy(clear_game(game))
    state["turn_count"] = 25
    state["board_state"][0][4] = [{"type": "black_king"}]
    state["board_state"][7][3] = [{"type": "white_king"}]
    state["board_state"][4][4] = [{"type": "black_queen"}]
    state["board_state"][5][3] = [{"type": "white_pawn", "pawn_buff": 0}]
    state["gold_count"] = {"white": 0, "black": 6}
    state["previous_state"] = copy.deepcopy(state)
    return api.update_game_state_no_restrictions(
        game["id"], api.GameStateRequest(**state), Response()
    )


def test_king_is_selected_after_checking_side_spends_queen_reset_on_a_purchase(game):
    game = _setup_queen_check_position(game)

    game = select_black_piece(game, 4, 4)
    capture = copy.deepcopy(game)
    capture["board_state"][5][3] = capture["board_state"][4][4]
    capture["board_state"][4][4] = None
    capture["captured_pieces"]["black"].append("white_pawn")
    game = api.update_game_state(
        game["id"], api.GameStateRequest(**capture), Response(), player=False
    )
    assert game["queen_reset"]
    assert game["check"]["white"]

    purchase = copy.deepcopy(game)
    purchase["board_state"][3][3] = [build_purchased_piece("black_pawn")]
    game = api.update_game_state(
        game["id"], api.GameStateRequest(**purchase), Response(), player=False
    )

    assert game["turn_count"] == 26
    assert game["check"]["white"]
    assert game["position_in_play"] == WHITE_KING_SQUARE
