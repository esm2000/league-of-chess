"""Piece-specific effects: bishop energize/debuffs, queen stuns, and adjacent captures."""

from __future__ import annotations

import traceback
from typing import Optional

from src.board import iter_pieces, iter_squares
from src.log import logger
from src.types import GameState, MoveResult, MovedPiece, Piece, Position
import src.moves as moves
from .check_checkmate import trim_king_moves


def _add_energize_stacks(piece: Piece, energize_stacks_to_add: int) -> None:
    """Add energize stacks to a piece, capped at 100."""
    if "energize_stacks" not in piece:
        piece["energize_stacks"] = energize_stacks_to_add
    else:
        piece["energize_stacks"] += energize_stacks_to_add

    if piece.get("energize_stacks", 0) > 100:
        piece["energize_stacks"] = 100


def _add_bishop_debuff_stack(piece: Piece, opposing_side: str) -> None:
    """Add one bishop_debuff stack (capped at 3) to a piece of the opposing side."""
    if opposing_side not in piece.get("type"):
        return
    if "bishop_debuff" not in piece:
        piece["bishop_debuff"] = 1
    elif piece["bishop_debuff"] < 3:
        piece["bishop_debuff"] += 1


def _apply_bishop_debuffs_to_threatened_pieces(
    new_game_state: GameState,
    possible_captures: list[list[Position]],
    opposing_side: str,
    positions_with_bishop_debuffs_applied: list[Position],
) -> None:
    """Debuff the pieces a bishop threatens, skipping positions already debuffed this turn."""
    for possible_capture_info in possible_captures:
        position_of_piece_in_danger = possible_capture_info[1]
        if position_of_piece_in_danger in positions_with_bishop_debuffs_applied:
            continue
        positions_with_bishop_debuffs_applied.append(position_of_piece_in_danger)
        if not new_game_state["board_state"][position_of_piece_in_danger[0]][
            position_of_piece_in_danger[1]
        ]:
            continue
        for piece in new_game_state["board_state"][position_of_piece_in_danger[0]][
            position_of_piece_in_danger[1]
        ]:
            _add_bishop_debuff_stack(piece, opposing_side)


def _apply_energize_stacks_and_debuffs_for_moved_bishop(
    old_game_state: GameState,
    new_game_state: GameState,
    moved_pieces: list[MovedPiece],
    i: int,
    positions_with_bishop_debuffs_applied: list[Position],
) -> None:
    """Award energize stacks to the bishop at moved_pieces[i] and debuff the pieces it now threatens."""
    moved_piece = moved_pieces[i]
    distance_moved = abs(
        moved_piece["previous_position"][0] - moved_piece["current_position"][0]
    )
    energize_stacks_to_add = 5 * distance_moved
    moves_info = moves.get_moves_for_bishop(
        curr_game_state=old_game_state,
        prev_game_state=old_game_state.get("previous_state"),
        curr_position=moved_piece["previous_position"],
    )
    for j, piece in enumerate(moved_pieces):
        if i == j or piece["current_position"][0] is not None:
            continue
        if any(
            capture_positions[0] == moved_piece["current_position"]
            and capture_positions[1] == piece["previous_position"]
            for capture_positions in moves_info["possible_captures"]
        ):
            energize_stacks_to_add += 10
    for piece in new_game_state["board_state"][moved_piece["current_position"][0]][
        moved_piece["current_position"][1]
    ]:
        if "bishop" in piece["type"]:
            _add_energize_stacks(piece, energize_stacks_to_add)

    future_moves_info = moves.get_moves_for_bishop(
        curr_game_state=new_game_state,
        prev_game_state=old_game_state,
        curr_position=moved_piece["current_position"],
    )
    opposing_side = "white" if moved_piece["side"] == "black" else "black"
    if future_moves_info["possible_captures"]:
        _apply_bishop_debuffs_to_threatened_pieces(
            new_game_state,
            future_moves_info["possible_captures"],
            opposing_side,
            positions_with_bishop_debuffs_applied,
        )


def apply_bishop_energize_stacks_and_bishop_debuffs(
    old_game_state: GameState, new_game_state: GameState, moved_pieces: list[MovedPiece]
) -> None:
    """Award energize stacks to moved bishops and apply bishop_debuff to threatened pieces."""
    positions_with_bishop_debuffs_applied = []
    for i, moved_piece in enumerate(moved_pieces):
        if (
            "bishop" in moved_piece["piece"]["type"]
            and moved_piece["previous_position"][0] is not None
            and moved_piece["current_position"][0] is not None
        ):
            _apply_energize_stacks_and_debuffs_for_moved_bishop(
                old_game_state,
                new_game_state,
                moved_pieces,
                i,
                positions_with_bishop_debuffs_applied,
            )


def _stun_enemy_pieces_on_square(
    old_game_state: GameState, square: Optional[list[Piece]], queen_side: str
) -> None:
    """Stun every non-king, non-neutral enemy of the queen on one square."""
    for piece in square or ():
        side = piece["type"].split("_")[0]
        if queen_side != side and "king" not in piece["type"] and side != "neutral":
            piece["is_stunned"] = True
            piece["turn_stunned_for"] = old_game_state["turn_count"] + 1


def _stun_pieces_adjacent_to_moved_queen(
    old_game_state: GameState,
    new_game_state: GameState,
    moved_pieces: list[MovedPiece],
    i: int,
) -> None:
    """Stun the enemies around the queen at moved_pieces[i], unless her move was a capture."""
    moved_piece = moved_pieces[i]
    queen_side = moved_piece["side"]
    moves_info = moves.get_moves_for_queen(
        curr_game_state=old_game_state,
        prev_game_state=old_game_state.get("previous_state"),
        curr_position=moved_piece["previous_position"],
    )
    for j, piece in enumerate(moved_pieces):
        if i == j or piece["current_position"][0] is not None:
            continue
        if any(
            capture_positions[0] == moved_piece["current_position"]
            and capture_positions[1] == piece["previous_position"]
            for capture_positions in moves_info["possible_captures"]
        ):
            return
    directions = [[0, 1], [1, 0], [0, -1], [-1, 0], [1, 1], [-1, 1], [1, -1], [-1, -1]]
    for direction in directions:
        row, col = (
            moved_piece["current_position"][0] + direction[0],
            moved_piece["current_position"][1] + direction[1],
        )
        if row < 0 or col < 0 or row > 7 or col > 7:
            continue
        _stun_enemy_pieces_on_square(
            old_game_state, new_game_state["board_state"][row][col], queen_side
        )


def apply_queen_stun(
    old_game_state: GameState, new_game_state: GameState, moved_pieces: list[MovedPiece]
) -> None:
    """Stun all adjacent enemy pieces (except kings) when a queen moves without capturing."""
    for i, moved_piece in enumerate(moved_pieces):
        if (
            "queen" in moved_piece["piece"]["type"]
            and moved_piece["previous_position"][0] is not None
            and moved_piece["current_position"][0] is not None
        ):
            _stun_pieces_adjacent_to_moved_queen(
                old_game_state, new_game_state, moved_pieces, i
            )


def _capture_pieces_on_adjacent_square(
    new_game_state: GameState,
    moved_pieces: list[MovedPiece],
    moved_piece: MovedPiece,
    capture_position: Position,
) -> None:
    """Remove the pieces on capture_position that moved_piece can capture and record them as captured."""
    square = new_game_state["board_state"][capture_position[0]][capture_position[1]]
    piece_pointer = 0
    while piece_pointer < len(square):
        piece = square[piece_pointer]
        if not (
            (moved_piece["side"] == "white" and "black" in piece["type"])
            or (moved_piece["side"] == "black" and "white" in piece["type"])
            or "neutral" in piece["type"]
            and piece["health"] == 1
        ):
            piece_pointer += 1
            continue
        if "health" in piece:
            piece["health"] = 0
        square.pop(piece_pointer)
        if not square:
            new_game_state["board_state"][capture_position[0]][
                capture_position[1]
            ] = None
        moved_pieces.append(
            {
                "piece": piece,
                "side": piece["type"].split("_")[0],
                "previous_position": capture_position,
                "current_position": [None, None],
            }
        )
        new_game_state["captured_pieces"][moved_piece["side"]].append(piece["type"])
        piece_pointer += 1


def _was_piece_captured_from_position(
    moved_pieces: list[MovedPiece], position: Position
) -> bool:
    """Return True if moved_pieces already records a piece captured from this position."""
    for mp in moved_pieces:
        if mp["current_position"][0] is None and mp["previous_position"] == position:
            return True
    return False


def _facilitate_adjacent_captures_for_moved_piece(
    old_game_state: GameState,
    new_game_state: GameState,
    moved_pieces: list[MovedPiece],
    moved_piece: MovedPiece,
) -> None:
    """Execute the adjacent captures that one moved piece's move entitles it to."""
    try:
        moves_info = moves.get_moves(
            old_game_state.get("previous_state"),
            old_game_state,
            moved_piece["previous_position"],
            moved_piece["piece"],
        )
        if "king" in moved_piece["piece"].get("type"):
            moves_info = trim_king_moves(
                moves_info,
                old_game_state.get("previous_state"),
                old_game_state,
                moved_piece["side"],
            )
    except Exception as e:
        logger.error(
            f"Unable to determine move for {moved_piece['piece']} due to: {traceback.format_exc()}"
        )
        return

    possible_captures = moves_info["possible_captures"]
    for possible_capture in possible_captures:
        if possible_capture[0] != moved_piece["current_position"]:
            continue
        if not _was_piece_captured_from_position(moved_pieces, possible_capture[1]):
            _capture_pieces_on_adjacent_square(
                new_game_state, moved_pieces, moved_piece, possible_capture[1]
            )


def facilitate_adjacent_capture(
    old_game_state: GameState, new_game_state: GameState, moved_pieces: list[MovedPiece]
) -> None:
    """Execute adjacent captures (bishop energize, marked-for-death) by removing captured pieces.

    Mutates:
        new_game_state: Removes captured pieces from board, adds to captured_pieces.
        moved_pieces: Appends entries for newly captured pieces.
    """
    moved_pieces_pointer = 0
    while moved_pieces_pointer < len(moved_pieces):
        moved_piece = moved_pieces[moved_pieces_pointer]
        if (
            moved_piece["previous_position"][0] is None
            or moved_piece["current_position"][1] is None
            or moved_piece["side"] == "neutral"
        ):
            moved_pieces_pointer += 1
            continue

        _facilitate_adjacent_captures_for_moved_piece(
            old_game_state, new_game_state, moved_pieces, moved_piece
        )
        moved_pieces_pointer += 1


def _add_adjacent_bishop_captures_for_move(
    curr_game_state: GameState,
    opposing_side: str,
    possible_moves_dict: MoveResult,
    possible_move: Position,
    adjacent_squares: list[list[int]],
) -> None:
    """Add a capture for each enemy bishop adjacent to one possible move square."""
    for adjacent_square in adjacent_squares:
        potential_bishop_square = [
            possible_move[0] + adjacent_square[0],
            possible_move[1] + adjacent_square[1],
        ]
        if (
            potential_bishop_square[0] < 0
            or potential_bishop_square[0] > 7
            or potential_bishop_square[1] < 0
            or potential_bishop_square[1] > 7
        ):
            continue
        if curr_game_state["board_state"][potential_bishop_square[0]][
            potential_bishop_square[1]
        ] and any(
            piece.get("type", "") == f"{opposing_side}_bishop"
            for piece in curr_game_state["board_state"][potential_bishop_square[0]][
                potential_bishop_square[1]
            ]
        ):
            possible_moves_dict["possible_captures"].append(
                [possible_move, potential_bishop_square]
            )


def enable_adjacent_bishop_captures(
    curr_game_state: GameState, side: str, possible_moves_dict: MoveResult
) -> MoveResult:
    """Add captures for enemy bishops adjacent to any of the piece's possible move squares."""
    adjacent_squares = [
        [0, 1],
        [1, 1],
        [1, 0],
        [1, -1],
        [0, -1],
        [-1, -1],
        [-1, 0],
        [-1, 1],
    ]
    opposing_side = "white" if side == "black" else "black"
    for possible_move in possible_moves_dict["possible_moves"]:
        _add_adjacent_bishop_captures_for_move(
            curr_game_state,
            opposing_side,
            possible_moves_dict,
            possible_move,
            adjacent_squares,
        )
    return possible_moves_dict


def _get_pieces_with_three_bishop_stacks_from_state(
    game_state: GameState,
) -> list[dict]:
    """Return a copy and the position of every piece carrying three bishop_debuff stacks."""
    output = []
    for i, j, piece in iter_pieces(game_state["board_state"]):
        if piece.get("bishop_debuff", 0) == 3:
            output.append({"piece": piece.copy(), "position": [i, j]})
    return output


def _did_piece_get_full_bishop_debuffs_this_turn(
    old_game_state: GameState, new_piece_info: dict
) -> bool:
    """Return True if the piece went from two to three bishop_debuff stacks this turn."""
    row = new_piece_info["position"][0]
    col = new_piece_info["position"][1]
    square = old_game_state["board_state"][row][col]
    if not square:
        return False
    for piece in square:
        if (
            piece["type"] == new_piece_info["piece"]["type"]
            and new_piece_info["piece"].get("bishop_debuff", 0) == 3
            and piece.get("bishop_debuff", 0) == 2
        ):
            return True
    return False


def _did_piece_get_spared_this_turn_from_special_bishop_capture(
    new_game_state: GameState, old_piece_info: dict
) -> bool:
    """Return True if the piece is still on its square with its bishop_debuff stacks cleared."""
    row = old_piece_info["position"][0]
    col = old_piece_info["position"][1]
    square = new_game_state["board_state"][row][col]
    if not square:
        return False

    for piece in square:
        if (
            piece["type"] == old_piece_info["piece"]["type"]
            and piece.get("bishop_debuff", 0) == 0
        ):
            return True
    return False


def _more_than_one_side_has_pieces_captured(
    old_game_state: GameState, new_game_state: GameState
) -> bool:
    """Return True if both sides' captured_pieces lists changed length this turn."""
    return len(old_game_state["captured_pieces"]["white"]) != len(
        new_game_state["captured_pieces"]["white"]
    ) and len(old_game_state["captured_pieces"]["black"]) != len(
        new_game_state["captured_pieces"]["black"]
    )


def _have_pieces_have_been_captured(
    old_game_state: GameState, new_game_state: GameState
) -> bool:
    """Return True if either side's captured_pieces list changed length this turn."""
    return len(old_game_state["captured_pieces"]["white"]) != len(
        new_game_state["captured_pieces"]["white"]
    ) or len(old_game_state["captured_pieces"]["black"]) != len(
        new_game_state["captured_pieces"]["black"]
    )


def _can_bishop_on_square_make_special_capture(
    old_game_state: GameState,
    new_game_state: GameState,
    square: list[Piece],
    position: Position,
    opposite_side: str,
) -> bool:
    """Return True if a bishop of opposite_side on this square could reach the bishop special capture position."""
    is_found = False
    for piece in square:
        if piece.get("type", "") != f"{opposite_side}_bishop":
            continue
        moves_info = moves.get_moves_for_bishop(
            old_game_state, old_game_state.get("previous_state"), position
        )
        if new_game_state["bishop_special_captures"][0]["position"] in moves_info[
            "possible_moves"
        ] or new_game_state["bishop_special_captures"][0]["position"] in [
            possible_capture[1] for possible_capture in moves_info["possible_captures"]
        ]:
            is_found = True
    return is_found


def _find_bishop_special_capture_positions(
    old_game_state: GameState, new_game_state: GameState, opposite_side: str
) -> list[Position] | None:
    """Return [bishop position, captured position] for the first bishop able to make the special capture, or None."""
    for row, col, square in iter_squares(new_game_state["board_state"]):
        if square and _can_bishop_on_square_make_special_capture(
            old_game_state, new_game_state, square, [row, col], opposite_side
        ):
            return [
                [row, col],
                new_game_state["bishop_special_captures"][0]["position"],
            ]
    return None


def _grant_energize_stacks_for_bishop_debuff_capture(
    old_game_state: GameState,
    new_game_state: GameState,
    entry: MovedPiece,
    opposite_side: str,
    new_capture_position: list[Position],
) -> bool:
    """Give 10 energize stacks to the last moved bishop for its debuff capture. Returns False if it could not have made it."""
    try:
        moves_info = moves.get_moves_for_bishop(
            curr_game_state=old_game_state,
            prev_game_state=old_game_state.get("previous_state"),
            curr_position=entry["current_position"],
        )

        if new_capture_position[1] not in [
            possible_capture[1] for possible_capture in moves_info["possible_captures"]
        ]:
            raise Exception("Last moved bishop cannot capture the captured piece")
    except Exception as e:
        logger.error(
            f'Unable to find a {opposite_side} bishop to give energize stacks for bishop debuff capture at {entry["current_position"]}: {e}'
        )
        return False

    for piece in new_game_state["board_state"][entry["current_position"][0]][
        entry["current_position"][1]
    ]:
        _add_energize_stacks(piece, 10)
    return True


def _handle_bishop_debuff_capture(
    old_game_state: GameState,
    new_game_state: GameState,
    is_valid_game_state: bool,
    capture_positions: list[list[Position]],
    pieces_with_three_bishop_stacks_this_turn: list[dict],
) -> tuple[bool, bool]:
    """Validate a capture made through full bishop debuff stacks and reward the bishop responsible.

    Returns:
        (is_valid_game_state, should_increment_turn_count)
    """
    if not new_game_state["bishop_special_captures"]:
        logger.error(
            "Bishop special capture positions not properly marked even though piece has been captured"
        )
        logger.debug(
            "Not incrementing turn count: bishop special captures not properly marked"
        )
        return False, False

    captured_side = new_game_state["bishop_special_captures"][0]["type"].split("_")[0]
    opposite_side = "white" if captured_side == "black" else "black"
    new_capture_position = _find_bishop_special_capture_positions(
        old_game_state, new_game_state, opposite_side
    )
    should_increment_turn_count = len(pieces_with_three_bishop_stacks_this_turn) == 0
    if new_capture_position is None:
        logger.error(
            f'Unable to find a {opposite_side} bishop that could capture {new_game_state["bishop_special_captures"][0]["type"]}'
        )
        return False, should_increment_turn_count

    capture_positions.append(new_capture_position)
    # find bishop responsible and apply energize stacks in this scenario
    for entry in new_game_state["latest_movement"]["record"]:
        if entry["piece"]["type"] != f"{opposite_side}_bishop":
            continue
        if not _grant_energize_stacks_for_bishop_debuff_capture(
            old_game_state, new_game_state, entry, opposite_side, new_capture_position
        ):
            is_valid_game_state = False
    return is_valid_game_state, should_increment_turn_count


def handle_pieces_with_full_bishop_debuff_stacks(
    old_game_state: GameState,
    new_game_state: GameState,
    moved_pieces: list[MovedPiece],
    is_valid_game_state: bool,
    capture_positions: list[list[Position]],
) -> tuple[bool, bool]:
    """Handle bishop 3-stack debuff resolution: spare, capture, or invalidate.

    Returns:
        (is_valid_game_state, should_increment_turn_count)

    Mutates:
        new_game_state: May clear position_in_play, update energize stacks.
        capture_positions: May append bishop debuff capture positions.
    """
    should_increment_turn_count = True
    pieces_with_three_bishop_stacks_this_turn = (
        _get_pieces_with_three_bishop_stacks_from_state(new_game_state)
    )
    sides_from_with_three_bishop_stacks_this_turn = [
        piece_info["piece"]["type"].split("_")[0]
        for piece_info in pieces_with_three_bishop_stacks_this_turn
    ]
    pieces_with_three_bishop_stacks_last_turn = (
        _get_pieces_with_three_bishop_stacks_from_state(old_game_state)
    )

    if pieces_with_three_bishop_stacks_this_turn:
        new_game_state["position_in_play"] = [None, None]
        # scenario 0 - catch all - more than one side has 3 bishop debuffs
        #            - invalidate game
    if (
        "white" in sides_from_with_three_bishop_stacks_this_turn
        and "black" in sides_from_with_three_bishop_stacks_this_turn
    ):
        logger.error("More than one side has full bishop debuff stacks")
        is_valid_game_state = False
        should_increment_turn_count = False
        logger.debug(
            "Not incrementing turn count: more than one side has full bishop debuff stacks"
        )
        # scenario 1 - (can be any) pieces on the board have third bishop debuff and did not have all three last turn
        #            - or they had all three last turn but another piece with a third bishop debuff was dealt with instead
        #            - turn count is not being incremented
    elif any(
        [
            _did_piece_get_full_bishop_debuffs_this_turn(old_game_state, piece_info)
            for piece_info in pieces_with_three_bishop_stacks_this_turn
        ]
    ):
        should_increment_turn_count = False
        logger.debug(
            "Not incrementing turn count: piece got full bishop debuffs this turn"
        )
        # scenario 2 - illegal move is attempted instead of dealing with bishop debuffs
        #            - search through moved pieces and invalidate game state if any pieces moved (valid old position and new position) if there's any third bishop buff active in old_game_state
    elif (
        pieces_with_three_bishop_stacks_last_turn
        and len(
            [
                moved_piece
                for moved_piece in moved_pieces
                if moved_piece["previous_position"][0] is not None
                and moved_piece["current_position"][0] is not None
            ]
        )
        > 0
    ):
        logger.error(
            "Illegal move was attempted instead of dealing with full bishop debuff stacks"
        )
        is_valid_game_state = False
        should_increment_turn_count = False
        logger.debug(
            "Not incrementing turn count: illegal move instead of dealing with bishop debuffs"
        )
        # scenario 3 - a piece that had third bishop debuff in the previous game state has no debuffs present in the current game state
        #            - player spared piece
        #            - turn count is being incremented
        #            - (technically allow sparing of multiple pieces since this isn't game breaking behavior)
    elif pieces_with_three_bishop_stacks_last_turn and all(
        [
            _did_piece_get_spared_this_turn_from_special_bishop_capture(
                new_game_state, piece_info
            )
            for piece_info in pieces_with_three_bishop_stacks_last_turn
        ]
    ):
        # Spare resolution has no moved_pieces, so increment_turn_count() in the
        # pipeline would skip. Increment directly and tell pipeline not to re-increment.
        new_game_state["turn_count"] += 1
        should_increment_turn_count = False
        # scenario 4 - more than one piece has been captured
    elif (
        pieces_with_three_bishop_stacks_this_turn
        or pieces_with_three_bishop_stacks_last_turn
    ) and _more_than_one_side_has_pieces_captured(old_game_state, new_game_state):
        logger.error(
            "More than one side has pieces captured after dealing with full bishop debuff stacks"
        )
        is_valid_game_state = False
        should_increment_turn_count = False
        logger.debug(
            "Not incrementing turn count: more than one side has pieces captured after bishop debuffs"
        )
        # scenario 5 - there is a piece in the moved_pieces array that shows that a piece was captured (via bishop debuffs)
        #            - player captured piece and game has to ensure that state is not invalidated later on
        #              by appending captured piece's position to capture_positions
        #            - turn count is being incremented only if there are no other pieces to spare or capture
    elif pieces_with_three_bishop_stacks_last_turn and _have_pieces_have_been_captured(
        old_game_state, new_game_state
    ):
        is_valid_game_state, should_increment_turn_count = (
            _handle_bishop_debuff_capture(
                old_game_state,
                new_game_state,
                is_valid_game_state,
                capture_positions,
                pieces_with_three_bishop_stacks_this_turn,
            )
        )

    return is_valid_game_state, should_increment_turn_count


def clean_bishop_special_captures(new_game_state: GameState) -> None:
    """Clear bishop_special_captures for the next turn."""
    new_game_state["bishop_special_captures"] = []
