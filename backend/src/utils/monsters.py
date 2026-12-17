"""Neutral monster spawning, damage, healing, and buff application."""

from __future__ import annotations

import copy

from src.board import iter_pieces
from src.log import logger
from src.types import (
    BoardState,
    GameState,
    MonsterInfoEntry,
    MovedPiece,
    Piece,
    Position,
)
from .board_analysis import get_neutral_monster_slain_positions


MONSTER_INFO: dict[str, MonsterInfoEntry] = {
    "neutral_dragon": {"position": [4, 7], "max_health": 5},
    "neutral_board_herald": {"position": [3, 0], "max_health": 5},
    "neutral_baron_nashor": {"position": [3, 0], "max_health": 10},
}


def _clear_monster_spawn_square(
    game_state: GameState, monster_position_row: int, monster_position_col: int
) -> None:
    """Send non-king pieces on a monster's spawn square to the graveyard and flag defeat for any king there."""
    i = 0
    while i < len(
        game_state["board_state"][monster_position_row][monster_position_col]
    ):
        piece = game_state["board_state"][monster_position_row][monster_position_col][i]
        if "king" not in piece.get("type", ""):
            game_state["graveyard"].append(piece.get("type", ""))
            game_state["board_state"][monster_position_row][monster_position_col].pop(i)
            continue
        if "white" in piece["type"]:
            logger.info(
                f"WHITE DEFEAT set to True: King killed by neutral monster spawn at position [{monster_position_row}][{monster_position_col}]"
            )
            game_state["white_defeat"] = True
        else:
            logger.info(
                f"BLACK DEFEAT set to True: King killed by neutral monster spawn at position [{monster_position_row}][{monster_position_col}]"
            )
            game_state["black_defeat"] = True
        i += 1


def spawn_neutral_monsters(game_state: GameState) -> None:
    """Spawn dragon, board herald, or baron nashor on their designated turns.

    Mutates:
        game_state: Places monster pieces on board, may set defeat flags if king is on spawn square.
    """
    turn_count = game_state["turn_count"]
    monster_info = copy.deepcopy(MONSTER_INFO)

    monsters = []
    if turn_count % 10 == 0 and turn_count > 0:
        monsters.append("neutral_dragon")
    if turn_count in [10, 20]:
        monsters.append("neutral_board_herald")
    if (turn_count - 20) % 15 == 0 and turn_count > 20:
        monsters.append("neutral_baron_nashor")

    if not monsters:
        return

    for monster in monsters:
        monster_piece = [
            {
                "type": monster,
                "health": monster_info[monster]["max_health"],
                "turn_spawned": turn_count,
            }
        ]
        monster_position_row = monster_info[monster]["position"][0]
        monster_position_col = monster_info[monster]["position"][1]
        if game_state["sword_in_the_stone_position"] == [
            monster_position_row,
            monster_position_col,
        ]:
            game_state["sword_in_the_stone_position"] = None
        if (
            game_state["board_state"][monster_position_row][monster_position_col]
            is None
        ):
            game_state["board_state"][monster_position_row][
                monster_position_col
            ] = monster_piece
        elif all(
            piece.get("type") != monster
            for piece in game_state["board_state"][monster_position_row][
                monster_position_col
            ]
        ):
            _clear_monster_spawn_square(
                game_state, monster_position_row, monster_position_col
            )
            game_state["board_state"][monster_position_row][
                monster_position_col
            ] = monster_piece


def _attack_piece_next_to_monster(
    game_state: GameState, piece: Piece, side: str, i: int, j: int
) -> bool:
    """Resolve a monster's attack on one player piece at [i][j]. Returns True if the piece was removed."""
    neutral_kill_mark = piece.get("neutral_kill_mark", -1)

    if neutral_kill_mark != game_state["turn_count"]:
        if game_state["turn_count"] - neutral_kill_mark > 2:
            piece["neutral_kill_mark"] = game_state["turn_count"] + 2
        return False

    if "king" in piece["type"]:
        if side == "black":
            logger.info(
                f"BLACK DEFEAT set to True: King killed by neutral monster attack at position [{i}][{j}]"
            )
        else:
            logger.info(
                f"WHITE DEFEAT set to True: King killed by neutral monster attack at position [{i}][{j}]"
            )
        game_state["black_defeat"] = side == "black"
        game_state["white_defeat"] = side == "white"
        return False

    game_state["board_state"][i][j].remove(piece)
    game_state["graveyard"].append(piece.get("type", ""))
    return True


def _attack_pieces_on_square(
    game_state: GameState, i: int, j: int, sides: list[str]
) -> None:
    """Carry out a monster's attack on every player piece on the square at [i][j], if it is on the board."""
    if i < 0 or i > 7 or j < 0 or j > 7:
        return
    if not game_state["board_state"][i][j]:
        return
    k = 0
    while k < len(game_state["board_state"][i][j]):
        piece = game_state["board_state"][i][j][k]
        side = piece["type"].split("_")[0]
        if side in sides and _attack_piece_next_to_monster(
            game_state, piece, side, i, j
        ):
            continue
        k += 1


def _attack_pieces_around_position(
    game_state: GameState, position: Position, sides: list[str]
) -> None:
    """Carry out a monster's attack on its own square and the eight squares around it."""
    for i in range(position[0] - 1, position[0] + 2):
        for j in range(position[1] - 1, position[1] + 2):
            _attack_pieces_on_square(game_state, i, j, sides)


def carry_out_neutral_monster_attacks(game_state: GameState) -> None:
    """Kill player pieces that have been adjacent to a monster for too long."""
    monster_info = copy.deepcopy(MONSTER_INFO)
    sides = list(game_state["captured_pieces"].keys())

    for monster in monster_info:
        potential_monster_position = game_state["board_state"][
            monster_info[monster]["position"][0]
        ][monster_info[monster]["position"][1]]
        if not potential_monster_position or not any(
            piece["type"] == monster for piece in potential_monster_position
        ):
            continue

        _attack_pieces_around_position(
            game_state, monster_info[monster]["position"], sides
        )


def _damage_neutral_monster(
    new_game_state: GameState,
    moved_pieces: list[MovedPiece],
    capture_positions: list[list[Position]],
    moved_piece: MovedPiece,
    neutral_monster: str,
) -> None:
    """Damage one monster if the moved piece ended next to (or on) it, removing the monster at 0 HP."""
    neutral_monster_info = MONSTER_INFO[neutral_monster]
    if not is_neutral_monster_spawned(neutral_monster, new_game_state["board_state"]):
        return
    row_diff = abs(
        moved_piece["current_position"][0] - neutral_monster_info["position"][0]
    )
    col_diff = abs(
        moved_piece["current_position"][1] - neutral_monster_info["position"][1]
    )
    damage = 2 if moved_piece["piece"].get("dragon_buff", 0) >= 2 else 1
    if not (row_diff in [-1, 0, 1] and col_diff in [-1, 0, 1]):
        return
    for i, piece in enumerate(
        new_game_state["board_state"][neutral_monster_info["position"][0]][
            neutral_monster_info["position"][1]
        ]
    ):
        if piece.get("type", "") != neutral_monster:
            continue
        new_game_state["board_state"][neutral_monster_info["position"][0]][
            neutral_monster_info["position"][1]
        ][i]["health"] = (piece["health"] - damage)

        if (
            new_game_state["board_state"][neutral_monster_info["position"][0]][
                neutral_monster_info["position"][1]
            ][i]["health"]
            < 1
        ):
            neutral_monster_piece = new_game_state["board_state"][
                neutral_monster_info["position"][0]
            ][neutral_monster_info["position"][1]].pop(i)
            new_game_state["captured_pieces"][moved_piece["side"]].append(
                neutral_monster
            )
            moved_pieces.append(
                {
                    "piece": neutral_monster_piece,
                    "side": "neutral",
                    "previous_position": neutral_monster_info["position"],
                    "current_position": [None, None],
                }
            )
            capture_positions.append(
                [moved_piece["current_position"], neutral_monster_info["position"]]
            )


def damage_neutral_monsters(
    new_game_state: GameState,
    moved_pieces: list[MovedPiece],
    capture_positions: list[list[Position]],
) -> None:
    """Deal damage to monsters from adjacent/co-occupying pieces. Kills monster at 0 HP.

    Mutates:
        new_game_state: Reduces monster health, removes dead monsters.
        moved_pieces: Appends killed monster entries.
        capture_positions: Appends captor-to-monster position pairs.
    """
    for moved_piece in moved_pieces:
        if (
            moved_piece["previous_position"][0] is None
            or moved_piece["current_position"][0] is None
        ):
            continue
        for neutral_monster in MONSTER_INFO:
            _damage_neutral_monster(
                new_game_state,
                moved_pieces,
                capture_positions,
                moved_piece,
                neutral_monster,
            )


def _find_index_of_piece_type(square: list[Piece], piece_type: str) -> int | None:
    """Return the index of the first piece of the given type on the square, or None."""
    for index in range(len(square)):
        if square[index].get("type") == piece_type:
            return index
    return None


def heal_neutral_monsters(old_game_state: GameState, new_game_state: GameState) -> None:
    """Regenerate monsters to full HP if not attacked for 3 turns."""
    turn_count = new_game_state["turn_count"]
    monster_info = copy.deepcopy(MONSTER_INFO)

    for monster in monster_info:
        position = monster_info[monster]["position"]
        max_health = monster_info[monster]["max_health"]
        last_turn_attacked = new_game_state["neutral_attack_log"].get(
            monster, {"turn": turn_count}
        )["turn"]

        old_square = old_game_state["board_state"][position[0]][position[1]] or []
        old_index = _find_index_of_piece_type(old_square, monster)

        if old_index is None:
            continue

        new_square = new_game_state["board_state"][position[0]][position[1]] or []
        new_index = _find_index_of_piece_type(new_square, monster)

        if new_index is None:
            new_game_state["neutral_attack_log"].pop(monster, None)

        elif old_square[old_index]["health"] > new_square[new_index]["health"]:
            new_game_state["neutral_attack_log"][monster] = {"turn": turn_count}

        elif (
            old_square[old_index]["health"] == new_square[new_index]["health"]
            and turn_count - last_turn_attacked >= 6
        ):
            new_square[new_index]["health"] = max_health


def is_neutral_monster_spawned(
    neutral_monster_type: str, board_state: BoardState
) -> bool:
    """Return True if the given monster type is present on its spawn square."""
    neutral_monster_position = MONSTER_INFO[neutral_monster_type]["position"]
    square = board_state[neutral_monster_position[0]][neutral_monster_position[1]]
    if not square:
        return False
    return any([piece.get("type", "") == neutral_monster_type for piece in square])


def _is_on_or_next_to_any_position(
    position: Position, target_positions: list[Position]
) -> bool:
    """Return True if position is within one square of any of the target positions."""
    for target_position in target_positions:
        if abs(position[0] - target_position[0]) in [0, 1] and abs(
            position[1] - target_position[1]
        ) in [0, 1]:
            return True
    return False


def is_neutral_monster_killed(moved_pieces: list[MovedPiece]) -> bool:
    """Return True if any neutral monster was killed this turn by an adjacent piece."""
    neutral_monster_slain_positions = get_neutral_monster_slain_positions(moved_pieces)

    for moved_piece in moved_pieces:
        if not neutral_monster_slain_positions:
            continue
        if (
            moved_piece["side"] == "neutral"
            or moved_piece["current_position"][0] is None
        ):
            continue
        if _is_on_or_next_to_any_position(
            moved_piece["current_position"], neutral_monster_slain_positions
        ):
            return True
    return False


def _record_buff_for_slain_monster(
    moved_piece: MovedPiece,
    capture_positions: list[list[Position]],
    new_game_state: GameState,
) -> bool:
    """Log the buff earned by the captor of a slain monster. Returns False if no captor can be found."""
    captor = None
    captor_position = None

    for capture_info in capture_positions:
        if capture_info[1] != moved_piece["previous_position"]:
            continue
        captor_position = capture_info[0]
        square = (
            new_game_state["board_state"][captor_position[0]][captor_position[1]] or []
        )

        if square:
            captor = square[0]

    if not captor:
        neutral_monster_type = moved_piece["piece"].get("type", "Unknown")
        logger.error(
            f'Unable to find captor of {neutral_monster_type} (slain at {moved_piece["previous_position"]})'
        )
        return False

    side = "white" if "white" in captor.get("type", "") else "black"
    neutral_monster_type = moved_piece["piece"]["type"].replace("neutral_", "")
    if neutral_monster_type == "dragon":
        if new_game_state["neutral_buff_log"][side]["dragon"]["stacks"] < 5:
            new_game_state["neutral_buff_log"][side]["dragon"]["stacks"] += 1

        new_game_state["neutral_buff_log"][side]["dragon"]["turn"] = new_game_state[
            "turn_count"
        ]
    elif neutral_monster_type == "baron_nashor":
        new_game_state["neutral_buff_log"][side]["baron_nashor"]["active"] = True
        new_game_state["neutral_buff_log"][side]["baron_nashor"]["turn"] = (
            new_game_state["turn_count"]
        )
    elif neutral_monster_type == "board_herald":
        new_game_state["neutral_buff_log"][side]["board_herald"]["active"] = True
        new_game_state["neutral_buff_log"][side]["board_herald"]["turn"] = (
            new_game_state["turn_count"]
        )

        # grant board herald buff to captor if neutral_monster slain was board_herald
        new_game_state["board_state"][captor_position[0]][captor_position[1]][0][
            "board_herald_buff"
        ] = True
    else:
        new_game_state["neutral_buff_log"][side][neutral_monster_type] = True
    return True


def _get_timed_buff_log(new_game_state: GameState, side: str, buff_name: str) -> dict:
    """Return a side's timed buff log entry, first replacing a legacy boolean entry with its dict form."""
    buff_log = new_game_state["neutral_buff_log"][side][buff_name]
    if isinstance(buff_log, bool):
        buff_log = {
            "active": buff_log,
            "turn": new_game_state["turn_count"] if buff_log else 0,
        }
        new_game_state["neutral_buff_log"][side][buff_name] = buff_log
    return buff_log


def _apply_or_expire_baron_nashor_buff(new_game_state: GameState, side: str) -> None:
    """Grant the baron nashor buff to a side's pawns while it is active and strip it once it expires."""
    baron_log = _get_timed_buff_log(new_game_state, side, "baron_nashor")
    if not baron_log["active"]:
        return

    # baron nashor buff lasts 4 game turns (8 half-turns)
    baron_expired = new_game_state["turn_count"] > baron_log["turn"] + 8
    if baron_expired:
        baron_log["active"] = False

    for _, _, piece in iter_pieces(new_game_state["board_state"]):
        if piece["type"] != f"{side}_pawn":
            continue
        if baron_expired:
            piece.pop("baron_nashor_buff", None)
        else:
            piece["baron_nashor_buff"] = True


def _expire_board_herald_buff(new_game_state: GameState, side: str) -> None:
    """Strip the board herald buff from a side's pieces once it expires."""
    board_herald_log = _get_timed_buff_log(new_game_state, side, "board_herald")
    if not board_herald_log["active"]:
        return

    # board herald buff lasts 4 game turns (8 half-turns)
    board_herald_expired = new_game_state["turn_count"] > board_herald_log["turn"] + 8
    if not board_herald_expired:
        return
    board_herald_log["active"] = False

    for _, _, piece in iter_pieces(new_game_state["board_state"]):
        if side in piece["type"]:
            piece.pop("board_herald_buff", None)


def _apply_dragon_buff(new_game_state: GameState, side: str) -> None:
    """Set dragon_buff on a side's pieces according to its dragon stacks."""
    if not new_game_state["neutral_buff_log"][side]["dragon"]["stacks"]:
        return

    for _, _, piece in iter_pieces(new_game_state["board_state"]):
        # the three stack ranges are mutually exclusive, so at most one branch can apply
        if (
            new_game_state["neutral_buff_log"][side]["dragon"]["stacks"] == 1
            and piece["type"] == f"{side}_pawn"
        ):
            piece["dragon_buff"] = new_game_state["neutral_buff_log"][side]["dragon"][
                "stacks"
            ]
        elif (
            new_game_state["neutral_buff_log"][side]["dragon"]["stacks"] >= 2
            and new_game_state["neutral_buff_log"][side]["dragon"]["stacks"] <= 4
            and side in piece["type"]
        ):
            piece["dragon_buff"] = new_game_state["neutral_buff_log"][side]["dragon"][
                "stacks"
            ]
        elif (
            new_game_state["neutral_buff_log"][side]["dragon"]["stacks"] == 5
            and side in piece["type"]
        ):
            # fifth dragon stack only lasts 3 turns
            # three turns is covered by 6 turns ahead)
            is_fifth_stack_active = (
                new_game_state["turn_count"]
                <= new_game_state["neutral_buff_log"][side]["dragon"]["turn"] + 6
            )
            piece["dragon_buff"] = 5 if is_fifth_stack_active else 4


def handle_neutral_monster_buffs(
    moved_pieces: list[MovedPiece],
    capture_positions: list[list[Position]],
    new_game_state: GameState,
    is_valid_game_state: bool,
) -> bool:
    """Apply and expire neutral monster buffs based on captures and turn timers.

    Mutates:
        new_game_state: Updates neutral_buff_log and applies/removes buff properties on pieces.
    """
    # mark new buffs for any side that has captured a neutral monster
    # and apply buff if board herald buff acquired
    for moved_piece in moved_pieces:
        if (
            moved_piece["side"] != "neutral"
            or moved_piece["current_position"][0] is not None
            or moved_piece["previous_position"][0] is None
        ):
            continue
        if not _record_buff_for_slain_monster(
            moved_piece, capture_positions, new_game_state
        ):
            is_valid_game_state = False

    # grant and expire neutral monster buffs using neutral buff log
    for side in new_game_state["neutral_buff_log"]:
        _apply_or_expire_baron_nashor_buff(new_game_state, side)
        _expire_board_herald_buff(new_game_state, side)
        _apply_dragon_buff(new_game_state, side)

    return is_valid_game_state
