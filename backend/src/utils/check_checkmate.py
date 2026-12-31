"""Check, checkmate, and stalemate detection with king safety analysis."""

from __future__ import annotations

import copy

from src.board import iter_pieces
from src.log import logger
from src.types import (
    GameState,
    MoveResult,
    MovedPiece,
    Piece,
    Position,
    UnsafePositions,
)
import src.moves as moves
from .monsters import MONSTER_INFO


UNSAFE_ZONE_DELTAS = [
    [0, 0],
    [1, 0],
    [0, 1],
    [-1, 0],
    [0, -1],
    [1, 1],
    [-1, -1],
    [1, -1],
    [-1, 1],
]


def _find_last_king_on_square(square: list | None) -> dict | None:
    """Return the last king piece on the square, or None if there is none."""
    king = None
    for piece in square or []:
        if "king" in piece.get("type"):
            king = piece
    return king


def _simulate_king_relocation(
    new_game_state: GameState,
    current_king_location: Position,
    possible_king_location: Position,
) -> GameState:
    """Build a next-turn state where the king's square has been moved to the given location."""
    # These states are only read by move generation, so the unmoved state is
    # shared and the simulated one copies just the board rows it rearranges
    # (deep copies here dominated the cost of every pipeline run).
    simulated_game_state = dict(new_game_state)
    simulated_game_state["board_state"] = [
        list(board_row) for board_row in new_game_state["board_state"]
    ]

    simulated_game_state["board_state"][possible_king_location[0]][
        possible_king_location[1]
    ] = simulated_game_state["board_state"][current_king_location[0]][
        current_king_location[1]
    ]
    simulated_game_state["board_state"][current_king_location[0]][
        current_king_location[1]
    ] = None

    simulated_game_state["turn_count"] += 1
    return simulated_game_state


def _add_squares_adjacent_to_enemy_king(
    output: dict, game_state: GameState, row: int, col: int, side: str
) -> None:
    """Mark squares next to this king that are also next to another king as unsafe for its side."""
    for delta in UNSAFE_ZONE_DELTAS:
        if delta == [0, 0]:
            continue
        position = (row + delta[0], col + delta[1])
        if position[0] < 0 or position[0] >= 8 or position[1] < 0 or position[1] >= 8:
            continue
        adjacent_square = game_state["board_state"][position[0]][position[1]] or []
        if any("king" in p.get("type") for p in adjacent_square):
            output[side] = output[side].union({position})


def _add_neutral_monster_zone(output: dict, row: int, col: int) -> None:
    """Mark the monster's square and every adjacent square as unsafe for both sides."""
    for delta in UNSAFE_ZONE_DELTAS:
        position = (row + delta[0], col + delta[1])
        if position[0] < 0 or position[0] >= 8 or position[1] < 0 or position[1] >= 8:
            continue
        output["white"] = output["white"].union({position})
        output["black"] = output["black"].union({position})


def _add_unsafe_positions_for_piece(
    output: dict,
    old_game_state: GameState,
    new_game_state: GameState,
    row: int,
    col: int,
    piece: dict,
) -> None:
    """Add the squares this piece makes unsafe for a king to the output sets."""
    piece_type = piece.get("type", "")
    if "king" not in piece_type and ("white" in piece_type or "black" in piece_type):
        side = piece["type"].split("_")[0]
        opposite_side = "white" if side == "black" else "black"
        moves_info = moves.get_moves(old_game_state, new_game_state, [row, col], piece)
        output[opposite_side] = output[opposite_side].union(
            {
                tuple(threatening_move)
                for threatening_move in moves_info["threatening_move"]
            }
        )
    elif "king" in piece_type:
        side = piece["type"].split("_")[0]
        _add_squares_adjacent_to_enemy_king(output, new_game_state, row, col, side)
    elif "neutral" in piece_type:
        _add_neutral_monster_zone(output, row, col)


def get_unsafe_positions_for_kings(
    old_game_state: GameState, new_game_state: GameState
) -> UnsafePositions:
    """Compute all squares attacked by each side's pieces plus neutral monster zones."""
    output = {"white": set(), "black": set()}

    # find king positions
    king_positions = {}
    for row, col, piece in iter_pieces(new_game_state["board_state"]):
        if "king" in piece.get("type"):
            side = piece["type"].split("_")[0]
            king_positions[side] = [row, col]

    possible_king_locations = {"white": [], "black": []}
    for side in king_positions:
        row, col = king_positions[side]

        piece = _find_last_king_on_square(new_game_state["board_state"][row][col])

        if piece is None:
            logger.error(
                f"Unable to find location of {side} king when calculating unsafe positions"
            )
            continue

        moves_info = moves.get_moves(old_game_state, new_game_state, [row, col], piece)

        positions = [
            tuple(possible_move) for possible_move in moves_info["possible_moves"]
        ]
        positions += [
            tuple(possible_capture[0])
            for possible_capture in moves_info["possible_captures"]
        ]
        positions += [tuple(move) for move in moves_info["threatening_move"]]

        possible_king_locations[side] = list(
            set(positions + possible_king_locations[side])
        )

    old_game_states = [old_game_state]
    new_game_states = [new_game_state]

    for side in possible_king_locations:
        if side not in king_positions:
            continue
        current_king_location = king_positions[side]

        for possible_king_location in possible_king_locations[side]:
            old_game_states.append(new_game_state)
            new_game_states.append(
                _simulate_king_relocation(
                    new_game_state, current_king_location, possible_king_location
                )
            )

    for i in range(len(old_game_states)):
        ogs = old_game_states[i]
        ngs = new_game_states[i]
        for row, col, piece in iter_pieces(ngs["board_state"]):
            _add_unsafe_positions_for_piece(output, ogs, ngs, row, col, piece)

    output = {
        side: [list(position_tuple) for position_tuple in output[side]]
        for side in output
    }
    return output


def _is_check_immune(king: Piece, turn_count: int) -> bool:
    """Whether a Divine Right charge is currently shielding this king from check.

    A charge spent on turn T covers the king's own turn T and lasts until the
    opponent has moved again (turn T + 2), when check applies normally.
    """
    immunity_turn = king.get("check_immunity_turn")
    if immunity_turn is None:
        return False
    return immunity_turn <= turn_count <= immunity_turn + 1


def _get_king(game_state: GameState, side: str) -> tuple:
    """Return ((row, col), piece) for the side's king, or (None, None) if it is absent."""
    for row, col, piece in iter_pieces(game_state["board_state"]):
        if piece.get("type", "") == f"{side}_king":
            return (row, col), piece
    return None, None


def _is_shielded_by_divine_right(game_state: GameState, side: str) -> bool:
    """Whether the side's king may step onto attacked squares (holds a charge or is on its free turn)."""
    _, king = _get_king(game_state, side)
    if king is None:
        return False
    return bool(king.get("check_protection", 0)) or _is_check_immune(
        king, game_state["turn_count"]
    )


def _are_kings_adjacent(game_state: GameState) -> bool:
    """Whether the two kings stand on touching squares."""
    white_position, _ = _get_king(game_state, "white")
    black_position, _ = _get_king(game_state, "black")
    if white_position is None or black_position is None:
        return False
    return (
        max(
            abs(white_position[0] - black_position[0]),
            abs(white_position[1] - black_position[1]),
        )
        <= 1
    )


def _get_squares_next_to_king(game_state: GameState, side: str) -> list:
    """Squares touching the side's king (may run off the board; only used for matching)."""
    position, _ = _get_king(game_state, side)
    if position is None:
        return []
    return [
        [position[0] + row_step, position[1] + col_step]
        for row_step in (-1, 0, 1)
        for col_step in (-1, 0, 1)
    ]


def _apply_check_to_kings_on_square(
    new_game_state: GameState,
    square: list,
    side: str,
    not_in_check: dict,
    mover_side: str,
    king_moved: bool,
) -> None:
    """Flag the side's king on this unsafe square as in check, unless Divine Right shields it.

    A Divine Right charge is spent when the opponent's move leaves the king attacked.
    It buys the king's side one free turn: any move is allowed, even one that leaves
    the king attacked. A king holding a charge may also spend it by stepping onto an
    attacked square itself; that covers the step only, so check applies as normal once
    the opponent has moved. Moving another piece never spends a charge. Kings may never
    touch: manage_check_status flags that as check before any charge is considered.
    """
    for piece in square:
        if piece.get("type", "") != f"{side}_king":
            continue
        if _is_check_immune(piece, new_game_state["turn_count"]):
            continue
        is_own_move = side == mover_side
        if piece.get("check_protection", 0) and (not is_own_move or king_moved):
            piece["check_protection"] -= 1
            # Spent on the king's own step, the charge covers that step only: back-date
            # the immunity by a turn so it runs out once the opponent has moved.
            immunity_offset = 1 if is_own_move else 0
            piece["check_immunity_turn"] = (
                new_game_state["turn_count"] - immunity_offset
            )
            continue
        new_game_state["check"][side] = True
        not_in_check[side] = False


def manage_check_status(old_game_state: GameState, new_game_state: GameState) -> None:
    """Update check flags based on king positions vs unsafe squares. Consumes Divine Right if applicable."""
    unsafe_positions = get_unsafe_positions_for_kings(old_game_state, new_game_state)
    not_in_check = {"white": True, "black": True}
    # The side whose turn it was when this update was submitted.
    mover_side = "white" if old_game_state["turn_count"] % 2 == 0 else "black"
    king_moved = _get_king(old_game_state, mover_side)[0] != (
        _get_king(new_game_state, mover_side)[0]
    )
    # Divine Right never lets the kings touch: both count as in check, shield or not.
    if _are_kings_adjacent(new_game_state):
        new_game_state["check"] = {"white": True, "black": True}
        not_in_check = {"white": False, "black": False}
    for side in unsafe_positions:
        for unsafe_position in unsafe_positions[side]:
            square = (
                new_game_state["board_state"][unsafe_position[0]][unsafe_position[1]]
                or []
            )
            _apply_check_to_kings_on_square(
                new_game_state, square, side, not_in_check, mover_side, king_moved
            )

    for side in not_in_check:
        if not_in_check[side]:
            new_game_state["check"][side] = False


def _has_marked_for_death_pieces(game_state: GameState, side: str) -> bool:
    """Check if the given side has any pieces marked for death on the board."""
    for _, _, piece in iter_pieces(game_state["board_state"]):
        if side in piece.get("type", "") and piece.get("marked_for_death", False):
            return True
    return False


def end_game_on_checkmate(old_game_state: GameState, new_game_state: GameState) -> None:
    """Set defeat flag if the side to move is in checkmate."""
    side_that_should_be_moving_next_turn = (
        "white" if old_game_state["turn_count"] % 2 else "black"
    )

    if _has_marked_for_death_pieces(
        new_game_state, side_that_should_be_moving_next_turn
    ):
        return

    if (
        new_game_state["check"][side_that_should_be_moving_next_turn]
        and not can_king_move(old_game_state, new_game_state)
        and not can_other_pieces_prevent_check(
            side_that_should_be_moving_next_turn, old_game_state, new_game_state
        )
    ):
        logger.info(
            f"{side_that_should_be_moving_next_turn.upper()} DEFEAT set to True: Checkmate - King in check with no escape moves and no pieces can prevent check"
        )
        new_game_state[f"{side_that_should_be_moving_next_turn}_defeat"] = True


def can_king_move(
    old_game_state: GameState, new_game_state: GameState, turn_incremented: bool = False
) -> bool:
    """Return True if the king for the side to move has any legal moves."""
    new_game_turn_count = new_game_state["turn_count"]
    if not turn_incremented:
        side_that_should_be_moving_next_turn = (
            "white" if not new_game_turn_count % 2 else "black"
        )
    else:
        side_that_should_be_moving_next_turn = (
            "white" if new_game_turn_count % 2 else "black"
        )

    output = False
    for i, j, piece in iter_pieces(new_game_state["board_state"]):
        if piece.get("type", "") == f"{side_that_should_be_moving_next_turn}_king":
            moves_info = moves.get_moves_for_king(
                new_game_state, old_game_state, [i, j]
            )
            moves_info = trim_king_moves(
                moves_info,
                old_game_state,
                new_game_state,
                side_that_should_be_moving_next_turn,
            )
            output = len(moves_info["possible_moves"]) > 0
    return output


def _can_piece_prevent_check(
    side: str, new_game_state: GameState, row: int, col: int, moves_info: MoveResult
) -> bool:
    """Return True if any move or capture by the piece at [row, col] takes its side out of check."""
    for possible_move in moves_info["possible_moves"]:
        new_game_state_copy = copy.deepcopy(new_game_state)
        simulated_game_state = copy.deepcopy(new_game_state)

        simulated_game_state["board_state"][possible_move[0]][possible_move[1]] = (
            simulated_game_state["board_state"][row][col]
        )
        simulated_game_state["board_state"][row][col] = None
        manage_check_status(new_game_state_copy, simulated_game_state)
        if not simulated_game_state["check"][side]:
            return True

    for possible_capture in moves_info["possible_captures"]:
        new_game_state_copy = copy.deepcopy(new_game_state)
        simulated_game_state = copy.deepcopy(new_game_state)

        simulated_game_state["board_state"][possible_capture[0][0]][
            possible_capture[0][1]
        ] = simulated_game_state["board_state"][row][col]
        simulated_game_state["board_state"][possible_capture[1][0]][
            possible_capture[1][1]
        ] = None
        manage_check_status(new_game_state_copy, simulated_game_state)
        if not simulated_game_state["check"][side]:
            return True
    return False


def can_other_pieces_prevent_check(
    side: str, old_game_state: GameState, new_game_state: GameState
) -> bool:
    """Return True if any non-king piece can block or capture to escape check."""
    for row, col, piece in iter_pieces(new_game_state["board_state"]):
        if "king" in piece.get("type") or side not in piece.get("type"):
            continue
        moves_info = moves.get_moves(old_game_state, new_game_state, [row, col], piece)
        if _can_piece_prevent_check(side, new_game_state, row, col, moves_info):
            return True
    return False


def trim_king_moves(
    moves_info: MoveResult,
    old_game_state: GameState,
    new_game_state: GameState,
    side: str,
) -> MoveResult:
    """Remove king moves that land on unsafe squares, including castle moves through attacked squares."""
    unsafe_positions = get_unsafe_positions_for_kings(old_game_state, new_game_state)
    if _is_shielded_by_divine_right(new_game_state, side):
        # Divine Right lets the king step onto attacked squares, but never next to the
        # enemy king; castling rules still apply
        enemy_side = "black" if side == "white" else "white"
        trimmed_moves_info = trim_moves(
            moves_info, _get_squares_next_to_king(new_game_state, enemy_side)
        )
    else:
        trimmed_moves_info = trim_moves(moves_info, unsafe_positions[side])

    # Filter castle moves where king passes through or lands on an attacked square
    unsafe_set = set(tuple(p) for p in unsafe_positions[side])
    start_row = 7 if side == "white" else 0
    i = 0
    while i < len(trimmed_moves_info.get("castle_moves", [])):
        target_col = trimmed_moves_info["castle_moves"][i][1]
        is_queenside = target_col == 2
        transit_cols = [3, 2] if is_queenside else [5, 6]
        if any((start_row, col) in unsafe_set for col in transit_cols):
            trimmed_moves_info["castle_moves"].pop(i)
        else:
            i += 1

    return trimmed_moves_info


def trim_moves(
    moves_info: MoveResult, unsafe_position_for_one_side: list[Position]
) -> MoveResult:
    """Remove moves and captures whose destinations are in the unsafe positions list."""
    moves_info_copy = copy.deepcopy(moves_info)
    unsafe_positions_set = set(
        [tuple(position) for position in unsafe_position_for_one_side]
    )

    i = 0
    while i < len(moves_info_copy["possible_moves"]):
        if tuple(moves_info_copy["possible_moves"][i]) in unsafe_positions_set:
            moves_info_copy["possible_moves"].pop(i)
        else:
            i += 1

    i = 0
    while i < len(moves_info_copy["possible_captures"]):
        if tuple(moves_info_copy["possible_captures"][i][0]) in unsafe_positions_set:
            moves_info_copy["possible_captures"].pop(i)
        else:
            i += 1

    return moves_info_copy


def _is_any_piece_marked_for_death(square: list) -> bool:
    """Return True if any piece on the square is marked for death."""
    for piece in square:
        if piece.get("marked_for_death", False):
            return True
    return False


def invalidate_game_if_player_moves_and_is_in_check(
    is_valid_game_state: bool,
    old_game_state: GameState,
    new_game_state: GameState,
    moved_pieces: list[MovedPiece],
) -> bool:
    """Invalidate if a side moved while still in check (unless resolving marked-for-death)."""
    are_pieces_marked_for_death_in_old_game = False
    are_pieces_marked_for_death_in_new_game = False

    for row in range(len(old_game_state["board_state"])):
        for col in range(len(old_game_state["board_state"][row])):
            old_square = old_game_state["board_state"][row][col] or []
            new_square = new_game_state["board_state"][row][col] or []

            are_pieces_marked_for_death_in_old_game = (
                are_pieces_marked_for_death_in_old_game
                or _is_any_piece_marked_for_death(old_square)
            )
            are_pieces_marked_for_death_in_new_game = (
                are_pieces_marked_for_death_in_new_game
                or _is_any_piece_marked_for_death(new_square)
            )

    for moved_piece in moved_pieces:
        # A captured piece (no current position) is not an action by its side. A piece with
        # no previous position was bought, which is an action and must also end the check.
        if (
            moved_piece["current_position"][0] is None
            or moved_piece["current_position"][1] is None
        ):
            continue
        side = moved_piece["side"]
        if side == "neutral":
            continue
        if (
            new_game_state["check"][side]
            and not is_check_due_to_neutral_monster_spawn_this_turn(
                old_game_state, new_game_state, side
            )
            and not (
                are_pieces_marked_for_death_in_old_game
                and not are_pieces_marked_for_death_in_new_game
            )
        ):
            logger.error(f"{side} moved but is in check")
            is_valid_game_state = False
    return is_valid_game_state


def is_check_due_to_neutral_monster_spawn_this_turn(
    old_game_state: GameState, new_game_state: GameState, side: str
) -> bool:
    """Return True if the check was caused by a neutral monster spawning this turn."""
    if old_game_state["check"][side]:
        return False

    simulated_game_state = copy.deepcopy(new_game_state)

    for monster in MONSTER_INFO:
        position = MONSTER_INFO[monster]["position"]
        square = simulated_game_state["board_state"][position[0]][position[1]] or []
        filtered_square = [piece for piece in square if "neutral" in piece.get("type")]
        simulated_game_state["board_state"][position[0]][position[1]] = filtered_square

    manage_check_status(new_game_state, simulated_game_state)
    return simulated_game_state["check"][side]


def set_next_king_as_position_in_play_if_in_check(
    old_game_state: GameState, new_game_state: GameState
) -> bool:
    """Force position_in_play to the checked king. Returns False if king was set, True otherwise."""
    side_moving_next_turn = (
        "white" if not bool(new_game_state["turn_count"] % 2) else "black"
    )

    # The turn can pass to a side whose check is already a state old (a queen reset lets
    # the checking side act again), so a turn change also forces the king selection.
    turn_passed = old_game_state["turn_count"] != new_game_state["turn_count"]
    if not (
        new_game_state["check"][side_moving_next_turn]
        and (
            not old_game_state["check"][side_moving_next_turn]
            or turn_passed
            or not is_position_in_play_valid_to_save_king(
                old_game_state, new_game_state
            )
        )
    ):
        return True

    for i, j, piece in iter_pieces(new_game_state["board_state"]):
        if piece["type"] == f"{side_moving_next_turn}_king":
            new_game_state["position_in_play"] = [i, j]
            return False
    return True


def is_position_in_play_valid_to_save_king(
    old_game_state: GameState, new_game_state: GameState
) -> bool:
    """Return True if the piece at position_in_play can resolve check (capture or block)."""
    position_in_play = new_game_state["position_in_play"]
    if position_in_play == [None, None]:
        return False

    row, col = position_in_play
    square = new_game_state["board_state"][row][col]
    piece = next((p for p in square or [] if "neutral" not in p.get("type", "")), None)

    if not piece:
        return False

    side = piece["type"].split("_")[0]
    moves_info = moves.get_moves(
        old_game_state, new_game_state, position_in_play, piece
    )

    for possible_move in moves_info["possible_moves"]:
        simulated_state = copy.deepcopy(new_game_state)
        simulated_state["board_state"][possible_move[0]][possible_move[1]] = (
            simulated_state["board_state"][row][col]
        )
        simulated_state["board_state"][row][col] = None
        manage_check_status(copy.deepcopy(new_game_state), simulated_state)
        if not simulated_state["check"][side]:
            return True

    for possible_capture in moves_info["possible_captures"]:
        simulated_state = copy.deepcopy(new_game_state)
        simulated_state["board_state"][possible_capture[0][0]][
            possible_capture[0][1]
        ] = simulated_state["board_state"][row][col]
        simulated_state["board_state"][possible_capture[1][0]][
            possible_capture[1][1]
        ] = None
        simulated_state["board_state"][row][col] = None
        manage_check_status(copy.deepcopy(new_game_state), simulated_state)
        if not simulated_state["check"][side]:
            return True

    return False
