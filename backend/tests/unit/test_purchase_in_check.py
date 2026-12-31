"""Buying a piece while in check is only legal when the new piece ends the check."""

import copy

from mocks.empty_game import empty_game
from src.cpu_search import play_action


def _make_game():
    """Black king on its base square, checked along the back rank by a white queen."""
    game = copy.deepcopy(empty_game)
    game["turn_count"] = 17
    game["board_state"][0][4] = [{"type": "black_king"}]
    game["board_state"][0][0] = [{"type": "white_queen"}]
    game["board_state"][7][3] = [{"type": "white_king"}]
    game["gold_count"] = {"white": 0, "black": 6}
    game["check"] = {"white": False, "black": True}
    game["previous_state"] = copy.deepcopy(game)
    return game


def _buy_pawn(game, square):
    action = {
        "type": "purchase",
        "piece_type": "black_pawn",
        "to_pos": square,
        "cost": 2,
    }
    return play_action(game, action, "black")


def test_purchase_that_leaves_the_king_in_check_is_rejected():
    assert _buy_pawn(_make_game(), [3, 5]) is None


def test_purchase_is_allowed_when_not_in_check():
    game = _make_game()
    game["board_state"][0][0] = None
    game["board_state"][7][0] = [{"type": "white_queen"}]
    game["check"] = {"white": False, "black": False}
    game["previous_state"] = copy.deepcopy(game)

    after = _buy_pawn(game, [3, 5])
    assert after is not None
    assert after["gold_count"]["black"] == 4


def test_purchase_that_blocks_the_check_is_allowed():
    after = _buy_pawn(_make_game(), [0, 2])

    assert after is not None
    assert not after["check"]["black"]
    assert after["gold_count"]["black"] == 4
