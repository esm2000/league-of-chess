"""Unit tests for the CPU static evaluation."""

import copy

from mocks.empty_game import empty_game
from mocks.starting_game import starting_game
import src.cpu_eval as cpu_eval
from src.cpu_eval import MATE_SCORE, evaluate, get_material_value, get_rook_range
from src.utils.monsters import MONSTER_INFO


def _make_game(**overrides):
    """Empty board with both kings on their home squares."""
    game = copy.deepcopy(empty_game)
    game["board_state"][0][4] = [{"type": "black_king"}]
    game["board_state"][7][4] = [{"type": "white_king"}]
    for key, value in overrides.items():
        game[key] = value
    return game


def _with_pawns(game):
    """Add one pawn per side so the position is not a kings-only draw."""
    game["board_state"][1][0] = [{"type": "black_pawn", "pawn_buff": 0}]
    game["board_state"][6][0] = [{"type": "white_pawn", "pawn_buff": 0}]
    return game


def test_evaluate_is_antisymmetric():
    game = copy.deepcopy(starting_game)
    assert evaluate(game, "black") == -evaluate(game, "white")


def test_mirrored_position_is_even():
    game = _with_pawns(_make_game())
    assert evaluate(game, "black") == 0


def test_extra_material_scores_higher():
    game = _with_pawns(_make_game())
    baseline = evaluate(game, "black")
    game["board_state"][2][3] = [{"type": "black_knight"}]
    assert evaluate(game, "black") > baseline + 200


def test_defeat_flags_are_terminal_scores():
    game = _with_pawns(_make_game())
    assert evaluate({**game, "white_defeat": True}, "black") == MATE_SCORE
    assert evaluate({**game, "black_defeat": True}, "black") == -MATE_SCORE
    assert evaluate({**game, "black_defeat": True}, "white") == MATE_SCORE
    assert evaluate({**game, "black_defeat": True, "white_defeat": True}, "black") == 0


def test_only_kings_is_a_draw():
    game = _make_game()
    game["gold_count"] = {"white": 0, "black": 9}
    assert evaluate(game, "black") == 0


def test_rook_value_grows_with_range():
    assert get_rook_range(0) == 3
    assert get_rook_range(15) == 4
    assert get_rook_range(30) == 7
    assert get_rook_range(200) == 7
    assert get_material_value("black_rook", 30) > get_material_value("black_rook", 0)


def test_gold_counts():
    game = _with_pawns(_make_game())
    game["gold_count"] = {"white": 0, "black": 4}
    assert evaluate(game, "black") > 0


def test_piece_doomed_in_monster_zone_is_penalised():
    """A knight that cannot leave the dragon's zone before its kill mark fires is nearly lost."""
    game = _with_pawns(_make_game(turn_count=12))
    game["board_state"][4][7] = [
        {"type": "neutral_dragon", "health": 5, "turn_spawned": 10}
    ]
    game["board_state"][3][6] = [{"type": "black_knight", "neutral_kill_mark": 13}]
    doomed = evaluate(game, "black")

    # Same knight with a mark far enough out that black still gets a move first
    game["board_state"][3][6] = [{"type": "black_knight", "neutral_kill_mark": 14}]
    escapable = evaluate(game, "black")

    assert escapable - doomed > 150


def test_piece_on_upcoming_spawn_square_is_penalised():
    game = _with_pawns(_make_game(turn_count=9))
    game["board_state"][2][2] = [{"type": "black_knight"}]
    safe = evaluate(game, "black")
    game["board_state"][2][2] = None
    game["board_state"][4][7] = [{"type": "black_knight"}]
    assert evaluate(game, "black") < safe - 150


def test_monster_buffs_raise_owner_score():
    game = _with_pawns(_make_game())
    baseline = evaluate(game, "black")

    with_dragon = copy.deepcopy(game)
    with_dragon["neutral_buff_log"]["black"]["dragon"] = {"stacks": 2, "turn": 12}
    assert evaluate(with_dragon, "black") > baseline

    more_dragon = copy.deepcopy(game)
    more_dragon["neutral_buff_log"]["black"]["dragon"] = {"stacks": 5, "turn": 12}
    assert evaluate(more_dragon, "black") > evaluate(with_dragon, "black")

    with_herald = copy.deepcopy(game)
    with_herald["neutral_buff_log"]["black"]["board_herald"] = {
        "active": True,
        "turn": 12,
    }
    assert evaluate(with_herald, "black") > baseline

    with_baron = copy.deepcopy(game)
    with_baron["neutral_buff_log"]["white"]["baron_nashor"] = {
        "active": True,
        "turn": 36,
    }
    assert evaluate(with_baron, "black") < baseline


def _make_dragon_game(health):
    """Quiet position on turn 41 with a live dragon on h4 and no other monster."""
    game = _with_pawns(_make_game(turn_count=41))
    game["board_state"][4][7] = [
        {"type": "neutral_dragon", "health": health, "turn_spawned": 40}
    ]
    return game


def test_monster_damage_is_credited_to_the_side_near_it():
    game = _make_dragon_game(health=3)
    game["board_state"][1][2] = [{"type": "black_knight"}]
    far = evaluate(game, "black")

    game["board_state"][1][2] = None
    game["board_state"][2][5] = [{"type": "black_knight"}]
    near = evaluate(game, "black")
    assert near - far > 60

    # A white piece just as close contests the damage
    game["board_state"][6][5] = [{"type": "white_knight"}]
    game["board_state"][1][2] = [{"type": "black_knight"}]
    assert evaluate(game, "black") < near


def test_more_monster_damage_scores_higher_for_the_side_near_it():
    scores = []
    for health in (5, 4, 3, 2, 1):
        game = _make_dragon_game(health)
        game["board_state"][2][5] = [{"type": "black_knight"}]
        scores.append(evaluate(game, "black"))
    assert scores == sorted(scores)
    assert len(set(scores)) == len(scores)


def test_killing_a_monster_is_worth_more_than_its_damage_credit():
    """Otherwise the search would rather keep a monster at 1 health than finish it."""
    stack_values = cpu_eval.DRAGON_STACK_VALUE
    kill_values = {
        "neutral_dragon": min(
            after - before for before, after in zip(stack_values, stack_values[1:])
        ),
        "neutral_board_herald": cpu_eval.BOARD_HERALD_VALUE,
        "neutral_baron_nashor": cpu_eval.BARON_BASE_VALUE,
    }
    for monster, info in MONSTER_INFO.items():
        highest_credit = cpu_eval.MONSTER_DAMAGE_VALUE_PER_HP * (info["max_health"] - 1)
        assert kill_values[monster] > highest_credit, monster


def test_pawn_that_cannot_leave_monster_zone_counts_as_lost():
    """Pawns only move forward, so one beside or behind the monster cannot back out."""
    game = _with_pawns(_make_game(turn_count=41))
    game["board_state"][3][6] = [{"type": "black_pawn", "pawn_buff": 0}]
    without_dragon = evaluate(game, "black")

    game["board_state"][4][7] = [
        {"type": "neutral_dragon", "health": 5, "turn_spawned": 40}
    ]
    game["board_state"][3][6][0]["neutral_kill_mark"] = 43
    assert without_dragon - evaluate(game, "black") > 50

    # From the zone's far row the pawn steps out with its next move
    game["board_state"][3][6] = None
    game["board_state"][5][6] = [
        {"type": "black_pawn", "pawn_buff": 0, "neutral_kill_mark": 43}
    ]
    with_exit = evaluate(game, "black")
    game["board_state"][4][7] = None
    assert abs(with_exit - evaluate(game, "black")) < 50


def test_dragon_buffed_pawn_can_leave_monster_zone_from_its_middle_row():
    """A dragon stack lets pawns move two squares, enough to clear the zone from the middle row."""

    def score_with_pawn(pawn):
        game = _make_dragon_game(health=5)
        game["board_state"][4][6] = [{"type": "black_pawn", "pawn_buff": 0, **pawn}]
        return evaluate(game, "black")

    stuck = score_with_pawn({"neutral_kill_mark": 43})
    can_leave = score_with_pawn({"neutral_kill_mark": 43, "dragon_buff": 1})
    assert can_leave - stuck > 50

    # Two squares are still not enough from the zone's near row
    def score_on_near_row(pawn):
        game = _make_dragon_game(health=5)
        game["board_state"][3][6] = [{"type": "black_pawn", "pawn_buff": 0, **pawn}]
        return evaluate(game, "black")

    assert score_on_near_row(
        {"neutral_kill_mark": 43, "dragon_buff": 1}
    ) == score_on_near_row({"neutral_kill_mark": 43})


def test_statuses_lower_piece_value():
    game = _with_pawns(_make_game())
    game["board_state"][2][3] = [{"type": "black_knight"}]
    healthy = evaluate(game, "black")

    game["board_state"][2][3] = [
        {"type": "black_knight", "is_stunned": True, "turn_stunned_for": 1}
    ]
    assert evaluate(game, "black") < healthy

    game["board_state"][2][3] = [{"type": "black_knight", "bishop_debuff": 3}]
    assert evaluate(game, "black") < healthy - 150


def test_marked_for_death_costs_the_cheapest_marked_piece():
    game = _with_pawns(_make_game())
    game["board_state"][2][3] = [{"type": "black_knight"}]
    game["board_state"][2][4] = [{"type": "black_rook"}]
    unmarked = evaluate(game, "black")
    game["board_state"][2][3][0]["marked_for_death"] = True
    game["board_state"][2][4][0]["marked_for_death"] = True
    assert unmarked - evaluate(game, "black") == get_material_value("black_knight")


def test_capture_point_advantage_counts_for_holder():
    game = _with_pawns(_make_game())
    game["capture_point_advantage"] = ["black", 2.5]
    forward_capture = evaluate(game, "black")
    assert forward_capture > 0
    game["capture_point_advantage"] = ["black", 3]
    assert evaluate(game, "black") > forward_capture
    game["capture_point_advantage"] = ["white", 2.5]
    assert evaluate(game, "black") < 0


def test_capture_point_advantage_below_two_gives_no_pawn_buff():
    game = _with_pawns(_make_game())
    game["capture_point_advantage"] = ["black", 1.98]
    assert evaluate(game, "black") == 0


def _mop_up_game(white_king, black_king=(2, 4), black_queen=(1, 0)):
    """Black king and queen against a lone white king, late enough for no spawn timing."""
    game = copy.deepcopy(empty_game)
    game["turn_count"] = 41
    game["board_state"][white_king[0]][white_king[1]] = [{"type": "white_king"}]
    game["board_state"][black_king[0]][black_king[1]] = [{"type": "black_king"}]
    game["board_state"][black_queen[0]][black_queen[1]] = [{"type": "black_queen"}]
    return game


def test_mop_up_prefers_the_lone_king_in_a_corner():
    in_corner = evaluate(_mop_up_game(white_king=(7, 7)))
    in_centre = evaluate(_mop_up_game(white_king=(4, 4)))

    assert in_corner > in_centre


def test_mop_up_prefers_the_winning_king_closer():
    close = evaluate(_mop_up_game(white_king=(7, 4), black_king=(5, 4)))
    far = evaluate(_mop_up_game(white_king=(7, 4), black_king=(0, 4)))

    assert close > far


def test_mop_up_is_off_when_the_defender_still_has_a_piece():
    def with_white_rook(white_king):
        game = _mop_up_game(white_king=white_king)
        game["board_state"][6][1] = [{"type": "white_rook"}]
        return game

    lone_king_swing = evaluate(_mop_up_game(white_king=(7, 7))) - evaluate(
        _mop_up_game(white_king=(4, 4))
    )
    defended_swing = evaluate(with_white_rook((7, 7))) - evaluate(
        with_white_rook((4, 4))
    )

    assert lone_king_swing > defended_swing + 50


def test_mop_up_never_outweighs_the_queen_it_is_mating_with():
    with_queen = _mop_up_game(white_king=(4, 4))
    without_queen = _mop_up_game(white_king=(7, 7))
    without_queen["board_state"][1][0] = None

    assert evaluate(with_queen) > evaluate(without_queen)


def _mop_up_game_with_white_pawns(white_king, pawn_count):
    game = _mop_up_game(white_king=white_king)
    for col in range(pawn_count):
        game["board_state"][6][col] = [{"type": "white_pawn", "pawn_buff": 0}]
    return game


def test_mop_up_fades_in_without_a_large_jump_at_the_boundary():
    """Taking a pawn to enter (or deepen) the mop-up regime is never worth a piece."""
    pawn_value = get_material_value("white_pawn")
    for white_king in ((4, 4), (7, 7), (7, 4), (5, 2)):
        scores = [
            evaluate(_mop_up_game_with_white_pawns(white_king, pawn_count))
            for pawn_count in range(5)
        ]
        for fewer_pawns, more_pawns in zip(scores, scores[1:]):
            step = fewer_pawns - more_pawns
            assert pawn_value - 20 <= step <= pawn_value + 160


def test_mop_up_is_symmetric_when_black_is_the_lone_king():
    for lone_king in ((4, 4), (7, 7), (7, 4)):
        black_winning = _mop_up_game(white_king=lone_king)

        white_winning = copy.deepcopy(empty_game)
        white_winning["turn_count"] = 41
        white_winning["board_state"][7 - lone_king[0]][lone_king[1]] = [
            {"type": "black_king"}
        ]
        white_winning["board_state"][5][4] = [{"type": "white_king"}]
        white_winning["board_state"][6][0] = [{"type": "white_queen"}]

        assert evaluate(white_winning) == -evaluate(black_winning)
