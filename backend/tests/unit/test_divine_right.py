"""Divine Right (check protection): a spent charge buys the king's side one free turn."""

import copy

from mocks.empty_game import empty_game
from src.cpu_search import get_board_actions, play_action

KING_SQUARE = [7, 0]
CHECKING_MOVE = {"type": "move", "from_pos": [5, 2], "to_pos": [5, 0]}
WHITE_PAWN_MOVE = {"type": "move", "from_pos": [6, 7], "to_pos": [5, 7]}
BLACK_KING_MOVE = {"type": "move", "from_pos": [3, 6], "to_pos": [3, 5]}


def _make_game(charges, turn_count=1):
    """White king in the corner with `charges`; a black rook can check it along the a-file."""
    game = copy.deepcopy(empty_game)
    game["turn_count"] = turn_count
    game["board_state"][7][0] = [{"type": "white_king", "check_protection": charges}]
    game["board_state"][0][1] = [{"type": "white_rook"}]
    game["board_state"][6][7] = [{"type": "white_pawn", "pawn_buff": 0}]
    game["board_state"][5][2] = [{"type": "black_rook"}]
    game["board_state"][3][6] = [{"type": "black_king"}]
    game["previous_state"] = copy.deepcopy(game)
    return game


def _king(game):
    return game["board_state"][KING_SQUARE[0]][KING_SQUARE[1]][0]


def _legal_actions(game, side):
    return [
        action
        for action in get_board_actions(game, side)
        if play_action(game, action, side) is not None
    ]


def test_charge_is_spent_and_no_check_is_flagged():
    game = play_action(_make_game(charges=1), CHECKING_MOVE, "black")

    assert _king(game)["check_protection"] == 0
    assert game["check"] == {"white": False, "black": False}
    assert not game["white_defeat"]


def test_side_may_ignore_the_absorbed_check_for_one_turn():
    game = play_action(_make_game(charges=1), CHECKING_MOVE, "black")

    non_king_actions = [
        action
        for action in _legal_actions(game, "white")
        if action["from_pos"] != KING_SQUARE
    ]
    assert non_king_actions

    after_free_move = play_action(game, WHITE_PAWN_MOVE, "white")
    assert after_free_move is not None
    assert after_free_move["turn_count"] == game["turn_count"] + 1


def test_check_applies_normally_after_the_free_turn():
    game = play_action(_make_game(charges=1), CHECKING_MOVE, "black")
    game = play_action(game, WHITE_PAWN_MOVE, "white")
    game = play_action(game, BLACK_KING_MOVE, "black")

    assert game["check"]["white"]
    # The king is still attacked and has no charge left, so only king moves are legal
    assert all(
        action["from_pos"] == KING_SQUARE for action in _legal_actions(game, "white")
    )
    ignoring_again = {"type": "move", "from_pos": [5, 7], "to_pos": [4, 7]}
    assert play_action(game, ignoring_again, "white") is None


def test_each_absorbed_check_spends_exactly_one_charge():
    game = play_action(_make_game(charges=2), CHECKING_MOVE, "black")
    assert _king(game)["check_protection"] == 1

    # The free move itself must not burn the second charge
    game = play_action(game, WHITE_PAWN_MOVE, "white")
    assert _king(game)["check_protection"] == 1

    # Still attacked after black's next move: the second charge buys another free turn
    game = play_action(game, BLACK_KING_MOVE, "black")
    assert _king(game)["check_protection"] == 0
    assert not game["check"]["white"]


def _make_walk_in_game(charges):
    """White to move; the black rook on the b-file attacks the square next to the king."""
    game = _make_game(charges=charges, turn_count=2)
    game["board_state"][5][2] = None
    game["board_state"][5][1] = [{"type": "black_rook"}]
    game["previous_state"] = copy.deepcopy(game)
    return game


INTO_CHECK = {"type": "move", "from_pos": KING_SQUARE, "to_pos": [7, 1]}


def test_king_without_a_charge_cannot_walk_into_check():
    assert play_action(_make_walk_in_game(charges=0), INTO_CHECK, "white") is None


def test_king_may_spend_a_charge_to_walk_into_check():
    game = play_action(_make_walk_in_game(charges=1), INTO_CHECK, "white")

    assert game is not None
    assert game["board_state"][7][1][0]["check_protection"] == 0
    assert game["check"] == {"white": False, "black": False}


def test_walking_into_check_only_covers_the_step():
    game = play_action(_make_walk_in_game(charges=1), INTO_CHECK, "white")
    game = play_action(game, BLACK_KING_MOVE, "black")

    assert game["check"]["white"]
    assert not game["white_defeat"]


def test_walking_into_check_spends_one_charge_at_a_time():
    game = play_action(_make_walk_in_game(charges=2), INTO_CHECK, "white")
    assert game["board_state"][7][1][0]["check_protection"] == 1


def test_moving_another_piece_never_spends_a_charge():
    game = play_action(_make_walk_in_game(charges=1), WHITE_PAWN_MOVE, "white")

    assert _king(game)["check_protection"] == 1


def test_attacked_squares_are_offered_to_a_king_holding_a_charge():
    protected = _legal_actions(_make_walk_in_game(charges=1), "white")
    unprotected = _legal_actions(_make_walk_in_game(charges=0), "white")

    assert INTO_CHECK in protected
    assert INTO_CHECK not in unprotected


def _make_kings_close_game(charges):
    """White to move; stepping to a2 would put the white king next to the black king."""
    game = _make_game(charges=charges, turn_count=2)
    game["board_state"][5][2] = None
    game["board_state"][3][6] = None
    game["board_state"][5][1] = [{"type": "black_king"}]
    game["previous_state"] = copy.deepcopy(game)
    return game


NEXT_TO_ENEMY_KING = {"type": "move", "from_pos": KING_SQUARE, "to_pos": [6, 0]}


def test_charge_cannot_be_spent_to_step_next_to_the_enemy_king():
    game = _make_kings_close_game(charges=1)

    assert NEXT_TO_ENEMY_KING not in _legal_actions(game, "white")
    assert play_action(game, NEXT_TO_ENEMY_KING, "white") is None


def test_two_attackers_on_the_square_still_spend_only_one_charge():
    def with_second_rook(charges, keep_first_rook=True):
        game = _make_walk_in_game(charges=charges)
        game["board_state"][7][4] = [{"type": "black_rook"}]
        if not keep_first_rook:
            game["board_state"][5][1] = None
        game["previous_state"] = copy.deepcopy(game)
        return game

    # The second rook attacks the target square on its own
    alone = with_second_rook(charges=0, keep_first_rook=False)
    assert play_action(alone, INTO_CHECK, "white") is None

    game = play_action(with_second_rook(charges=2), INTO_CHECK, "white")

    assert game is not None
    assert game["board_state"][7][1][0]["check_protection"] == 1
