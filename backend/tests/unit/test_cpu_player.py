"""Unit tests for CPU player move generation."""

import copy

from mocks.empty_game import empty_game
import src.cpu_player as cpu_player
from src.cpu_player import (
    get_all_valid_moves,
    get_marked_for_death_moves,
    _get_raw_moves,
    _get_purchase_moves,
    _move_leaves_king_safe,
    _is_pawn_promotion_needed,
    _place_piece_on_square,
)


def _make_game(**overrides):
    """Create a game state from empty_game with optional overrides."""
    game = copy.deepcopy(empty_game)
    game["previous_state"] = copy.deepcopy(empty_game)
    for key, value in overrides.items():
        game[key] = value
    return game


def test_get_all_valid_moves_single_pawn():
    """A lone black pawn on row 3 should be able to move forward (to row 4)."""
    game = _make_game(turn_count=1)
    game["board_state"][3][3] = [{"type": "black_pawn", "pawn_buff": 0}]
    game["board_state"][0][4] = [{"type": "black_king"}]
    game["board_state"][7][4] = [{"type": "white_king"}]

    valid_moves = get_all_valid_moves(game)

    move_destinations = [m["to_pos"] for m in valid_moves if m["from_pos"] == [3, 3]]
    assert [4, 3] in move_destinations
    assert all(m["type"] == "move" for m in valid_moves if m["from_pos"] == [3, 3])


def test_get_all_valid_moves_pawn_capture():
    """A black pawn should be able to capture a diagonally adjacent white piece."""
    game = _make_game(turn_count=1)
    game["board_state"][3][3] = [{"type": "black_pawn", "pawn_buff": 0}]
    game["board_state"][4][2] = [{"type": "white_pawn", "pawn_buff": 0}]
    game["board_state"][0][4] = [{"type": "black_king"}]
    game["board_state"][7][4] = [{"type": "white_king"}]

    valid_moves = get_all_valid_moves(game)

    capture_moves = [
        m for m in valid_moves if m["type"] == "capture" and m["from_pos"] == [3, 3]
    ]
    capture_destinations = [m["to_pos"] for m in capture_moves]
    assert [4, 2] in capture_destinations


def test_get_all_valid_moves_knight():
    """A black knight should have L-shaped moves."""
    game = _make_game(turn_count=1)
    game["board_state"][4][4] = [{"type": "black_knight"}]
    game["board_state"][0][0] = [{"type": "black_king"}]
    game["board_state"][7][7] = [{"type": "white_king"}]

    valid_moves = get_all_valid_moves(game)

    knight_moves = [m for m in valid_moves if m["from_pos"] == [4, 4]]
    assert len(knight_moves) > 0


def test_get_all_valid_moves_excludes_stunned_pieces():
    """Stunned pieces should not generate any moves."""
    game = _make_game(turn_count=1)
    game["board_state"][3][3] = [
        {
            "type": "black_pawn",
            "pawn_buff": 0,
            "is_stunned": True,
            "turn_stunned_for": 1,
        }
    ]
    game["board_state"][0][4] = [{"type": "black_king"}]
    game["board_state"][7][4] = [{"type": "white_king"}]

    valid_moves = get_all_valid_moves(game)

    pawn_moves = [m for m in valid_moves if m["from_pos"] == [3, 3]]
    assert len(pawn_moves) == 0


def test_get_all_valid_moves_filters_moves_leaving_king_in_check():
    """A pinned piece should not be able to move if it exposes the king to check."""
    # Black king at [0, 0], black pawn at [1, 1], white bishop at [4, 4]
    # The pawn is pinned — moving it exposes the king to the bishop.
    # Bishop placed far enough that adjacent capture won't remove it.
    game = _make_game(turn_count=1)
    game["board_state"][0][0] = [{"type": "black_king"}]
    game["board_state"][1][1] = [{"type": "black_pawn", "pawn_buff": 0}]
    game["board_state"][4][4] = [{"type": "white_bishop", "energize_stacks": 0}]
    game["board_state"][7][7] = [{"type": "white_king"}]

    valid_moves = get_all_valid_moves(game)

    # The pawn at [1,1] should have no valid moves because it's pinned
    pawn_moves = [m for m in valid_moves if m["from_pos"] == [1, 1]]
    assert len(pawn_moves) == 0


def test_get_all_valid_moves_king_avoids_unsafe_squares():
    """King should not be able to move into check."""
    game = _make_game(turn_count=1)
    game["board_state"][0][0] = [{"type": "black_king"}]
    game["board_state"][7][7] = [{"type": "white_king"}]
    # White rook at [1, 2] — within its range-3 limit, controls [1, 0] and [1, 1]
    game["board_state"][1][2] = [{"type": "white_rook"}]

    valid_moves = get_all_valid_moves(game)

    king_moves = [m for m in valid_moves if m["from_pos"] == [0, 0]]
    king_destinations = [m["to_pos"] for m in king_moves]
    # King should NOT move to row 1 squares controlled by rook
    assert [1, 0] not in king_destinations
    assert [1, 1] not in king_destinations
    # King should be able to move to [0, 1] (same row, safe)
    assert [0, 1] in king_destinations


def test_get_all_valid_moves_in_check_must_escape():
    """When in check, only moves that escape check should be valid."""
    game = _make_game(turn_count=1)
    game["board_state"][0][4] = [{"type": "black_king"}]
    game["board_state"][7][4] = [{"type": "white_king"}]
    # White rook gives check from [0, 7]
    game["board_state"][0][7] = [{"type": "white_rook"}]
    game["check"] = {"white": False, "black": True}
    # Black pawn can't help
    game["board_state"][5][0] = [{"type": "black_pawn", "pawn_buff": 0}]

    valid_moves = get_all_valid_moves(game)

    # The pawn at [5,0] can't resolve the check — only king moves should be valid
    pawn_moves = [m for m in valid_moves if m["from_pos"] == [5, 0]]
    assert len(pawn_moves) == 0

    # King should have escape moves (moving off the first rank)
    king_moves = [m for m in valid_moves if m["from_pos"] == [0, 4]]
    assert len(king_moves) > 0


def test_get_marked_for_death_moves():
    """Should find all black pieces marked for death."""
    game = _make_game(turn_count=1)
    game["board_state"][3][3] = [
        {"type": "black_pawn", "pawn_buff": 0, "marked_for_death": True}
    ]
    game["board_state"][4][4] = [{"type": "black_knight", "marked_for_death": True}]
    game["board_state"][0][4] = [{"type": "black_king"}]

    sacrifice_moves = get_marked_for_death_moves(game)

    assert len(sacrifice_moves) == 2
    positions = [m["from_pos"] for m in sacrifice_moves]
    assert [3, 3] in positions
    assert [4, 4] in positions
    assert all(m["type"] == "sacrifice" for m in sacrifice_moves)


def test_get_all_valid_moves_castle():
    """King should be able to castle when conditions are met."""
    game = _make_game(turn_count=1)
    game["board_state"][0][4] = [{"type": "black_king"}]
    game["board_state"][0][7] = [{"type": "black_rook"}]
    game["board_state"][0][0] = [{"type": "black_rook"}]
    game["board_state"][7][4] = [{"type": "white_king"}]
    game["castle_log"] = {
        "white": {
            "has_king_moved": False,
            "has_left_rook_moved": False,
            "has_right_rook_moved": False,
        },
        "black": {
            "has_king_moved": False,
            "has_left_rook_moved": False,
            "has_right_rook_moved": False,
        },
    }

    valid_moves = get_all_valid_moves(game)

    castle_moves = [m for m in valid_moves if m["type"] == "castle"]
    castle_destinations = [m["to_pos"] for m in castle_moves]
    assert [0, 2] in castle_destinations  # queenside
    assert [0, 6] in castle_destinations  # kingside


def test_no_moves_for_white_pieces():
    """CPU should only generate moves for black pieces, not white."""
    game = _make_game(turn_count=1)
    game["board_state"][6][3] = [{"type": "white_pawn", "pawn_buff": 0}]
    game["board_state"][0][4] = [{"type": "black_king"}]
    game["board_state"][7][4] = [{"type": "white_king"}]

    valid_moves = get_all_valid_moves(game)

    white_moves = [m for m in valid_moves if m["from_pos"] == [6, 3]]
    assert len(white_moves) == 0


def test_place_piece_stacks_with_neutral_monster():
    """Moving onto a neutral monster square should stack, not overwrite."""
    board = [[None] * 8 for _ in range(8)]
    board[2][7] = [{"type": "black_rook"}]
    board[4][7] = [{"type": "neutral_dragon", "health": 5, "turn_spawned": 10}]

    _place_piece_on_square(board, [2, 7], [4, 7])

    assert board[2][7] is None
    assert len(board[4][7]) == 2
    types = [p["type"] for p in board[4][7]]
    assert "neutral_dragon" in types
    assert "black_rook" in types


def test_place_piece_overwrites_empty_square():
    """Moving onto an empty square should work normally."""
    board = [[None] * 8 for _ in range(8)]
    board[3][3] = [{"type": "black_pawn", "pawn_buff": 0}]

    _place_piece_on_square(board, [3, 3], [4, 3])

    assert board[3][3] is None
    assert board[4][3] == [{"type": "black_pawn", "pawn_buff": 0}]


def test_get_purchase_moves_with_gold():
    """CPU should generate purchase options when it has gold."""
    game = _make_game(turn_count=1)
    game["board_state"][0][4] = [{"type": "black_king"}]
    game["board_state"][7][4] = [{"type": "white_king"}]
    game["gold_count"]["black"] = 12

    purchases = _get_purchase_moves(game)

    assert len(purchases) > 0
    assert all(p["type"] == "purchase" for p in purchases)
    # Should include pawns (cost 2) and knights/bishops (cost 6) and rooks (cost 10)
    piece_types = set(p["piece_type"] for p in purchases)
    assert "black_pawn" in piece_types
    assert "black_knight" in piece_types
    assert "black_rook" in piece_types
    # All placements should be in rows 0-3
    assert all(p["to_pos"][0] <= 3 for p in purchases)
    # Should not place on occupied squares
    assert all(p["to_pos"] != [0, 4] for p in purchases)


def test_get_purchase_moves_no_gold():
    """CPU should not generate purchases with insufficient gold."""
    game = _make_game(turn_count=1)
    game["board_state"][0][4] = [{"type": "black_king"}]
    game["board_state"][7][4] = [{"type": "white_king"}]
    game["gold_count"]["black"] = 0

    purchases = _get_purchase_moves(game)
    assert len(purchases) == 0


def test_get_purchase_moves_filters_by_cost():
    """CPU should only offer pieces it can afford."""
    game = _make_game(turn_count=1)
    game["board_state"][0][4] = [{"type": "black_king"}]
    game["board_state"][7][4] = [{"type": "white_king"}]
    game["gold_count"]["black"] = 3

    purchases = _get_purchase_moves(game)

    piece_types = set(p["piece_type"] for p in purchases)
    assert "black_pawn" in piece_types  # costs 2
    assert "black_knight" not in piece_types  # costs 6
    assert "black_rook" not in piece_types  # costs 10


def test_is_pawn_promotion_needed_detects_pawn_on_row_7():
    """Should detect a black pawn on the promotion rank."""
    game = _make_game(turn_count=1)
    game["board_state"][7][3] = [{"type": "black_pawn", "pawn_buff": 0}]
    assert _is_pawn_promotion_needed(game) is True


def test_is_pawn_promotion_needed_false_when_no_pawn():
    """Should return False when no pawn is on the promotion rank."""
    game = _make_game(turn_count=1)
    game["board_state"][6][3] = [{"type": "black_pawn", "pawn_buff": 0}]
    assert _is_pawn_promotion_needed(game) is False


# ---------------------------------------------------------------------------
# Difficulty and side-parameterised generation
# ---------------------------------------------------------------------------


def _full_board_game():
    """A position where white still has real pieces, so the difficulty odds apply."""
    game = copy.deepcopy(empty_game)
    game["board_state"][7][4] = [{"type": "white_king"}]
    game["board_state"][7][0] = [{"type": "white_rook"}]
    game["board_state"][0][4] = [{"type": "black_king"}]
    return game


def _bare_king_game(white_pawns=0):
    """White is down to its king and `white_pawns` pawns."""
    game = _full_board_game()
    game["board_state"][7][0] = None
    for col in range(white_pawns):
        game["board_state"][6][col] = [{"type": "white_pawn", "pawn_buff": 0}]
    return game


def test_medium_and_hard_always_use_algorithm_against_a_bare_king(monkeypatch):
    monkeypatch.setattr(cpu_player.random, "random", lambda: 0.99)
    for white_pawns in (0, 2):
        game = _bare_king_game(white_pawns)
        assert cpu_player._should_use_algorithm("medium", game) is True
        assert cpu_player._should_use_algorithm("hard", game) is True


def test_bare_king_rule_stops_at_three_pawns(monkeypatch):
    monkeypatch.setattr(cpu_player.random, "random", lambda: 0.99)
    assert cpu_player._should_use_algorithm("hard", _bare_king_game(3)) is False


def test_easy_stays_random_against_a_bare_king(monkeypatch):
    monkeypatch.setattr(cpu_player.random, "random", lambda: 0.0)
    assert cpu_player._should_use_algorithm("easy", _bare_king_game()) is False


def test_think_time_is_longer_against_a_bare_king():
    normal = cpu_player._get_think_seconds(_full_board_game())
    assert normal == cpu_player.HARD_THINK_SECONDS
    for white_pawns in (0, 2):
        endgame = cpu_player._get_think_seconds(_bare_king_game(white_pawns))
        assert endgame == cpu_player.ENDGAME_THINK_SECONDS
    assert cpu_player._get_think_seconds(_bare_king_game(3)) == normal
    assert normal < cpu_player.ENDGAME_THINK_SECONDS
    assert cpu_player.ENDGAME_THINK_SECONDS < cpu_player.CPU_LEASE_TIMEOUT_SECONDS / 2


def test_easy_never_uses_algorithm(monkeypatch):
    monkeypatch.setattr(cpu_player.random, "random", lambda: 0.0)
    assert cpu_player._should_use_algorithm("easy", _full_board_game()) is False


def test_hard_uses_algorithm_three_times_in_four(monkeypatch):
    monkeypatch.setattr(cpu_player.random, "random", lambda: 0.74)
    assert cpu_player._should_use_algorithm("hard", _full_board_game()) is True
    monkeypatch.setattr(cpu_player.random, "random", lambda: 0.75)
    assert cpu_player._should_use_algorithm("hard", _full_board_game()) is False


def test_medium_uses_algorithm_on_coin_flip(monkeypatch):
    monkeypatch.setattr(cpu_player.random, "random", lambda: 0.49)
    assert cpu_player._should_use_algorithm("medium", _full_board_game()) is True
    monkeypatch.setattr(cpu_player.random, "random", lambda: 0.5)
    assert cpu_player._should_use_algorithm("medium", _full_board_game()) is False


def test_piece_can_move_off_a_monster_square():
    """A piece sharing a square with a monster moves away and leaves the monster behind."""
    board = copy.deepcopy(empty_game)["board_state"]
    board[4][7] = [{"type": "neutral_dragon", "health": 4}, {"type": "black_knight"}]

    cpu_player._place_piece_on_square(board, [4, 7], [5, 5])

    assert board[4][7] == [{"type": "neutral_dragon", "health": 4}]
    assert board[5][5] == [{"type": "black_knight"}]


def test_unknown_difficulty_falls_back_to_random():
    assert cpu_player._should_use_algorithm("impossible", _full_board_game()) is False


def test_raw_moves_can_be_generated_for_white():
    game = _make_game(turn_count=2)
    game["board_state"][6][3] = [{"type": "white_pawn", "pawn_buff": 0}]
    game["board_state"][3][3] = [{"type": "black_pawn", "pawn_buff": 0}]

    white_moves = _get_raw_moves(game, "white")

    assert {"type": "move", "from_pos": [6, 3], "to_pos": [5, 3]} in white_moves
    assert all(m["from_pos"] == [6, 3] for m in white_moves)


def test_simulate_move_for_white_capture():
    game = _make_game(turn_count=2)
    game["board_state"][0][4] = [{"type": "black_king"}]
    game["board_state"][7][4] = [{"type": "white_king"}]
    game["board_state"][4][4] = [{"type": "white_pawn", "pawn_buff": 0}]
    game["board_state"][3][3] = [{"type": "black_pawn", "pawn_buff": 0}]
    game["board_state"][1][0] = [{"type": "black_pawn", "pawn_buff": 0}]
    snapshot = copy.deepcopy(game)

    move = {
        "type": "capture",
        "from_pos": [4, 4],
        "to_pos": [3, 3],
        "capture_at": [3, 3],
    }
    result = cpu_player.simulate_move(game, move, "white")

    assert game == snapshot
    assert result["captured_pieces"]["white"] == ["black_pawn"]
    assert result["board_state"][3][3][0]["type"] == "white_pawn"
    assert result["turn_count"] == 3


def test_purchase_moves_for_white_use_white_half():
    game = _make_game(turn_count=2)
    game["gold_count"] = {"white": 2, "black": 0}

    purchases = _get_purchase_moves(game, "white")

    assert purchases
    assert all(
        p["piece_type"] == "white_pawn" and p["to_pos"][0] >= 4 for p in purchases
    )


def test_get_bishop_debuff_targets():
    game = _make_game(turn_count=1)
    game["board_state"][5][5] = [{"type": "white_knight", "bishop_debuff": 3}]
    game["board_state"][5][6] = [
        {"type": "white_pawn", "pawn_buff": 0, "bishop_debuff": 2}
    ]
    game["board_state"][2][2] = [
        {"type": "black_pawn", "pawn_buff": 0, "bishop_debuff": 3}
    ]

    assert cpu_player.get_bishop_debuff_targets(game) == [
        {"from_pos": [5, 5], "piece_type": "white_knight"}
    ]


def test_capture_on_occupied_square_beats_adjacent_bishop_capture():
    """Moving onto an enemy piece next to an enemy bishop must capture the piece landed on."""
    game = _make_game(turn_count=1)
    game["board_state"][0][0] = [{"type": "black_king"}]
    game["board_state"][7][7] = [{"type": "white_king"}]
    game["board_state"][3][3] = [{"type": "black_rook"}]
    game["board_state"][3][5] = [{"type": "white_knight"}]
    game["board_state"][4][5] = [{"type": "white_bishop", "energize_stacks": 0}]

    rook_captures = [
        m
        for m in _get_raw_moves(game)
        if m["from_pos"] == [3, 3] and m["to_pos"] == [3, 5]
    ]

    assert rook_captures == [
        {"type": "capture", "from_pos": [3, 3], "to_pos": [3, 5], "capture_at": [3, 5]}
    ]
    assert _move_leaves_king_safe(game, rook_captures[0])
