"""Static evaluation for the CPU player.

Scores a game state in centipawns from one side's point of view using the rules as
implemented in this variant: material with variant piece values, piece-square tables,
piece statuses (stun, bishop debuff, energize), neutral monsters and their buffs,
gold, capture point advantage, and a mop-up term for driving a (nearly) bare king
to checkmate. See docs/cpu-eval-research.md for the reasoning.
"""

from __future__ import annotations

import functools
import itertools

from typing import Optional

from src.board import iter_pieces
from src.types import GameState, Piece
from src.utils.game_scoring import (
    PAWN_FORWARD_CAPTURE_ADVANTAGE,
    PAWN_IMMUNITY_ADVANTAGE,
)
from src.utils.monsters import MONSTER_INFO

MATE_SCORE = 100_000

SIDES = ("white", "black")

# --- Material -------------------------------------------------------------------
# Knights cannot jump and rooks start with a range of 3, so both are worth less
# than in standard chess. Rook value grows with its range (see moves/rook.py).
PAWN_VALUE = 100
KNIGHT_VALUE = 270
BISHOP_VALUE = 330
QUEEN_VALUE = 900
ROOK_BASE_VALUE = 400
ROOK_VALUE_PER_EXTRA_RANGE = 25
ROOK_BASE_RANGE = 3
ROOK_MAX_RANGE = 7

# --- Piece status ---------------------------------------------------------------
STUN_PENALTY_FRACTION = 0.15
# Index = bishop_debuff stacks. At 3 the opponent may simply remove the piece.
BISHOP_DEBUFF_PENALTY_FRACTION = (0.0, 0.05, 0.25, 0.8)
ENERGIZE_VALUE_PER_STACK = 0.5
FULL_ENERGIZE_BONUS = 30
CHECK_PROTECTION_VALUE = 80
CHECK_PENALTY = 30

# --- Neutral monsters -----------------------------------------------------------
# A piece that can no longer leave a monster's zone before its kill mark fires is
# as good as lost.
DOOMED_PIECE_PENALTY_FRACTION = 0.9
SPAWN_SQUARE_WARNING_TURNS = 2
SPAWN_SQUARE_PENALTY_FRACTION = 0.8
KING_ON_SPAWN_SQUARE_PENALTY = 5_000
# Monsters are a priority: the buffs are valued well above their immediate effect so
# the CPU spends moves on them. Index = dragon stacks held by a side.
DRAGON_STACK_VALUE = (0, 220, 440, 660, 880, 1200)
BOARD_HERALD_VALUE = 220
BARON_BASE_VALUE = 400
BARON_VALUE_PER_PAWN = 25
# Each point of damage on a monster is progress towards the kill. Keep this below
# kill value / (max health - 1) so the final hit is always worth more than the damage.
MONSTER_DAMAGE_VALUE_PER_HP = 40
# The damage is credited to the sides with pieces this close to the monster (its zone
# plus one ring), so a piece that backs out after a hit keeps it while it stays near.
MONSTER_NEAR_DISTANCE = 2
# Bonus per square for bringing the closest piece towards a live monster.
MONSTER_APPROACH_VALUE = 8
MONSTER_APPROACH_RANGE = 5

# --- Economy --------------------------------------------------------------------
# A pawn costs 2 gold; unspent gold is worth less than the piece it could buy.
GOLD_VALUE = 35
# Pawn buff thresholds come from utils/game_scoring.py: an advantage of at least 2
# enables forward pawn captures, at least 3 also makes pawns immune to enemy pawns.
CAPTURE_ADVANTAGE_FORWARD_CAPTURE_VALUE = 30
CAPTURE_ADVANTAGE_IMMUNITY_VALUE = 60

# --- Mop-up (mating a nearly bare king) -------------------------------------------
# The search is too shallow to see a mate more than a move or two away, so once one
# side is down to its king (plus at most this many pawns) and the other is far ahead,
# the winner is paid for progress towards the mate instead.
MOP_UP_MAX_DEFENDER_PAWNS = 2
# Non-king material lead needed to switch the term on (roughly a rook).
MOP_UP_MIN_MATERIAL_LEAD = 400
# Per step of the losing king away from the centre (0 in the centre, 6 in a corner).
MOP_UP_EDGE_VALUE = 20
# Per king step the winner's king is closer to the losing king. Steps are counted
# around the zones of live monsters, which kings cannot enter; a walk longer than
# MOP_UP_MAX_KING_DISTANCE (or no way through) counts as that many steps.
MOP_UP_KING_PROXIMITY_VALUE = 20
MOP_UP_MAX_KING_DISTANCE = 10
# Per square each of the winner's other non-pawn pieces is closer to the losing king.
# Nearer than MOP_UP_PIECE_MIN_DISTANCE earns nothing extra, so pieces are not pushed
# next to the king where it can take them.
MOP_UP_PIECE_PROXIMITY_VALUE = 4
MOP_UP_PIECE_MAX_DISTANCE = 7
MOP_UP_PIECE_MIN_DISTANCE = 2
# Per square next to the losing king that it cannot step to: off the board, inside a
# live monster's zone, next to the winner's king, or on an open queen, rook or bishop
# line. An estimate from the piece positions alone (knights and pawns are ignored and
# no moves are generated); it is what makes the last quiet move before a mate visible.
MOP_UP_CONFINEMENT_VALUE = 15
# A king with no square at all is stalemated unless it is mated on the spot, and the
# search sees a mate in one by itself, so the last square earns nothing.
MOP_UP_MAX_DENIED_SQUARES = 7
# Piece name -> (moves along ranks and files, moves along diagonals).
LINE_MOVERS = {"queen": (True, True), "rook": (True, False), "bishop": (False, True)}
# The whole term stays far below MATE_SCORE and its move-to-move changes stay below a
# pawn, so it never outweighs winning material or a real mate. While it is on, the
# monster pursuit terms are off: chasing a buff only delays the mate.
KING_STEPS = tuple(
    (row_step, col_step)
    for row_step in (-1, 0, 1)
    for col_step in (-1, 0, 1)
    if (row_step, col_step) != (0, 0)
)

# --- Piece-square tables --------------------------------------------------------
# Indexed [rank][col] where rank 0 is the piece's own back rank.
_PAWN_TABLE = (
    (0, 0, 0, 0, 0, 0, 0, 0),
    (0, 0, 0, -5, -5, 0, 0, 0),
    (2, 4, 6, 10, 10, 6, 4, 2),
    (4, 8, 12, 18, 18, 12, 8, 4),
    (8, 12, 18, 26, 26, 18, 12, 8),
    (16, 22, 28, 36, 36, 28, 22, 16),
    (40, 45, 50, 55, 55, 50, 45, 40),
    (0, 0, 0, 0, 0, 0, 0, 0),
)
_KNIGHT_TABLE = (
    (-25, -20, -15, -15, -15, -15, -20, -25),
    (-20, -10, 0, 0, 0, 0, -10, -20),
    (-15, 0, 5, 8, 8, 5, 0, -15),
    (-15, 2, 8, 10, 10, 8, 2, -15),
    (-15, 0, 8, 10, 10, 8, 0, -15),
    (-15, 2, 5, 8, 8, 5, 2, -15),
    (-20, -10, 0, 2, 2, 0, -10, -20),
    (-25, -20, -15, -15, -15, -15, -20, -25),
)
_BISHOP_TABLE = (
    (-10, -5, -5, -5, -5, -5, -5, -10),
    (-5, 5, 0, 0, 0, 0, 5, -5),
    (-5, 5, 5, 5, 5, 5, 5, -5),
    (-5, 0, 5, 8, 8, 5, 0, -5),
    (-5, 2, 5, 8, 8, 5, 2, -5),
    (-5, 0, 2, 5, 5, 2, 0, -5),
    (-5, 0, 0, 0, 0, 0, 0, -5),
    (-10, -5, -5, -5, -5, -5, -5, -10),
)
_ROOK_TABLE = (
    (0, 0, 2, 5, 5, 2, 0, 0),
    (0, 0, 0, 2, 2, 0, 0, 0),
    (-2, 0, 0, 2, 2, 0, 0, -2),
    (-2, 0, 0, 2, 2, 0, 0, -2),
    (-2, 0, 0, 2, 2, 0, 0, -2),
    (0, 2, 2, 4, 4, 2, 2, 0),
    (5, 8, 8, 8, 8, 8, 8, 5),
    (0, 0, 0, 2, 2, 0, 0, 0),
)
_QUEEN_TABLE = (
    (-10, -5, -5, -2, -2, -5, -5, -10),
    (-5, 0, 2, 0, 0, 0, 0, -5),
    (-5, 2, 3, 3, 3, 3, 0, -5),
    (-2, 0, 3, 3, 3, 3, 0, -2),
    (-2, 0, 3, 3, 3, 3, 0, -2),
    (-5, 0, 3, 3, 3, 3, 0, -5),
    (-5, 0, 0, 0, 0, 0, 0, -5),
    (-10, -5, -5, -2, -2, -5, -5, -10),
)
_KING_TABLE = (
    (10, 15, 5, 0, 0, 5, 15, 10),
    (5, 5, -5, -10, -10, -5, 5, 5),
    (-15, -20, -20, -25, -25, -20, -20, -15),
    (-25, -30, -30, -35, -35, -30, -30, -25),
    (-30, -35, -35, -40, -40, -35, -35, -30),
    (-30, -35, -35, -40, -40, -35, -35, -30),
    (-30, -35, -35, -40, -40, -35, -35, -30),
    (-30, -35, -35, -40, -40, -35, -35, -30),
)
_TABLES = {
    "pawn": _PAWN_TABLE,
    "knight": _KNIGHT_TABLE,
    "bishop": _BISHOP_TABLE,
    "rook": _ROOK_TABLE,
    "queen": _QUEEN_TABLE,
    "king": _KING_TABLE,
}


def get_rook_range(turn_count: int) -> int:
    """Rook range for a given turn, mirroring moves/rook.py (capped at the board size)."""
    rook_range = ROOK_BASE_RANGE
    if turn_count >= 15:
        rook_range += (turn_count - 10) // 5
    return min(rook_range, ROOK_MAX_RANGE)


def get_material_value(piece_type: str, turn_count: int = 0) -> int:
    """Centipawn value of a piece type under this variant's rules (kings and monsters are 0)."""
    if "neutral" in piece_type:
        return 0
    if "pawn" in piece_type:
        return PAWN_VALUE
    if "knight" in piece_type:
        return KNIGHT_VALUE
    if "bishop" in piece_type:
        return BISHOP_VALUE
    if "rook" in piece_type:
        return ROOK_BASE_VALUE + ROOK_VALUE_PER_EXTRA_RANGE * (
            get_rook_range(turn_count) - ROOK_BASE_RANGE
        )
    if "queen" in piece_type:
        return QUEEN_VALUE
    return 0


def get_square_bonus(piece_type: str, row: int, col: int) -> int:
    """Piece-square bonus for a piece type on a board square."""
    side, _, name = piece_type.partition("_")
    table = _TABLES.get(name)
    if table is None:
        return 0
    rank = row if side == "black" else 7 - row
    return table[rank][col]


def _in_zone(row: int, col: int, center: list) -> bool:
    return abs(row - center[0]) <= 1 and abs(col - center[1]) <= 1


def _find_piece_of_type(square, piece_type: str):
    """Return the first piece on the square with exactly this type, or None."""
    for piece in square or []:
        if piece.get("type") == piece_type:
            return piece
    return None


def _get_live_monsters(board_state: list) -> list[dict]:
    """Return the monsters currently on the board with their position and health."""
    live = []
    for monster_type, info in MONSTER_INFO.items():
        row, col = info["position"]
        # Only the first matching piece counts, so each monster is listed once.
        piece = _find_piece_of_type(board_state[row][col], monster_type)
        if piece is None:
            continue
        live.append(
            {
                "type": monster_type,
                "position": info["position"],
                "health": piece.get("health", info["max_health"]),
                "max_health": info["max_health"],
            }
        )
    return live


def _get_spawn_squares_due_soon(turn_count: int) -> list[list]:
    """Squares where a monster will spawn within the warning window."""
    squares = []
    for upcoming in range(turn_count + 1, turn_count + SPAWN_SQUARE_WARNING_TURNS + 1):
        if upcoming % 10 == 0:
            squares.append(MONSTER_INFO["neutral_dragon"]["position"])
        if upcoming in (10, 20):
            squares.append(MONSTER_INFO["neutral_board_herald"]["position"])
        if upcoming > 20 and (upcoming - 20) % 15 == 0:
            squares.append(MONSTER_INFO["neutral_baron_nashor"]["position"])
    return squares


def _can_escape_kill_mark(piece: Piece, side: str, turn_count: int) -> bool:
    """Whether the piece's owner still gets a move before its monster kill mark fires.

    The mark fires on the update that brings turn_count to the marked value while the
    piece is still in the zone, so the owner needs a move that completes on or before
    that turn.
    """
    kill_mark = piece.get("neutral_kill_mark", -1)
    if kill_mark < turn_count:
        # No pending mark: one will be placed two turns out on the next update.
        return True
    side_to_move = "white" if turn_count % 2 == 0 else "black"
    next_owner_turn = turn_count if side_to_move == side else turn_count + 1
    return next_owner_turn + 1 <= kill_mark


def _can_leave_zone(piece: Piece, side: str, row: int, center: list) -> bool:
    """Whether the piece is able to step out of a monster's zone.

    Pawns only move forward, one square at a time or two with a dragon stack, so one
    inside a zone gets out only if that reaches past the zone's far row. Other pieces
    are assumed to have a way out.
    """
    if "pawn" not in piece["type"]:
        return True
    forward = 1 if side == "black" else -1
    first_row_outside = center[0] + 2 * forward
    steps_needed = (first_row_outside - row) * forward
    pawn_range = 2 if piece.get("dragon_buff", 0) >= 1 else 1
    return steps_needed <= pawn_range


def _is_doomed_in_zone(
    piece: Piece, side: str, row: int, center: list, turn_count: int
) -> bool:
    """Whether a piece inside a monster's zone will die there."""
    if not _can_leave_zone(piece, side, row, center):
        return True
    return not _can_escape_kill_mark(piece, side, turn_count)


def _score_piece(
    piece: Piece,
    side: str,
    row: int,
    col: int,
    turn_count: int,
    live_monsters: list[dict],
    spawn_squares: list[list],
) -> float:
    piece_type = piece["type"]
    value = get_material_value(piece_type, turn_count)
    score = value + get_square_bonus(piece_type, row, col)

    if "king" in piece_type:
        score += CHECK_PROTECTION_VALUE * (piece.get("check_protection") or 0)
        if [row, col] in spawn_squares:
            score -= KING_ON_SPAWN_SQUARE_PENALTY
        return score

    if piece.get("is_stunned"):
        score -= value * STUN_PENALTY_FRACTION

    debuff = min(piece.get("bishop_debuff", 0) or 0, 3)
    score -= value * BISHOP_DEBUFF_PENALTY_FRACTION[debuff]

    stacks = piece.get("energize_stacks", 0) or 0
    if "bishop" in piece_type and stacks:
        score += stacks * ENERGIZE_VALUE_PER_STACK
        if stacks >= 100:
            score += FULL_ENERGIZE_BONUS

    for monster in live_monsters:
        if not _in_zone(row, col, monster["position"]):
            continue
        if _is_doomed_in_zone(piece, side, row, monster["position"], turn_count):
            score -= value * DOOMED_PIECE_PENALTY_FRACTION
        break

    if [row, col] in spawn_squares:
        score -= value * SPAWN_SQUARE_PENALTY_FRACTION

    return score


def _score_side_globals(game_state: GameState, side: str, pawn_count: int) -> float:
    score = GOLD_VALUE * game_state.get("gold_count", {}).get(side, 0)

    buffs = (game_state.get("neutral_buff_log") or {}).get(side) or {}
    stacks = min((buffs.get("dragon") or {}).get("stacks", 0), 5)
    score += DRAGON_STACK_VALUE[stacks]
    if (buffs.get("board_herald") or {}).get("active"):
        score += BOARD_HERALD_VALUE
    if (buffs.get("baron_nashor") or {}).get("active"):
        score += BARON_BASE_VALUE + BARON_VALUE_PER_PAWN * pawn_count

    advantage = game_state.get("capture_point_advantage")
    if advantage and advantage[0] == side and pawn_count:
        if advantage[1] >= PAWN_IMMUNITY_ADVANTAGE:
            score += CAPTURE_ADVANTAGE_IMMUNITY_VALUE
        elif advantage[1] >= PAWN_FORWARD_CAPTURE_ADVANTAGE:
            score += CAPTURE_ADVANTAGE_FORWARD_CAPTURE_VALUE

    if (game_state.get("check") or {}).get(side):
        score -= CHECK_PENALTY

    return score


def _note_piece_near_monsters(
    monster_presence: dict,
    live_monsters: list[dict],
    row: int,
    col: int,
    piece: Piece,
    piece_side: str,
    turn_count: int,
) -> None:
    """Record how close this piece is to each live monster for its side.

    A piece that will die in the zone is ignored: it will not be around to finish the
    monster.
    """
    for monster in live_monsters:
        center = monster["position"]
        distance = max(abs(row - center[0]), abs(col - center[1]))
        if distance <= 1 and _is_doomed_in_zone(
            piece, piece_side, row, center, turn_count
        ):
            continue
        presence = monster_presence[monster["type"]][piece_side]
        presence["closest"] = min(presence["closest"], distance)
        if distance <= MONSTER_NEAR_DISTANCE:
            presence["near"] += 1


def _score_monster_pursuit(monster: dict, presence: dict, side: str) -> float:
    """Score `side`'s progress towards killing one live monster."""
    closest = presence[side]["closest"]
    # Inside the zone counts the same as the ring around it, so backing out is free.
    steps_away = max(closest, MONSTER_NEAR_DISTANCE)
    score = MONSTER_APPROACH_VALUE * max(0, MONSTER_APPROACH_RANGE - steps_away)

    missing_health = monster["max_health"] - monster["health"]
    near_total = sum(presence[current_side]["near"] for current_side in SIDES)
    if missing_health <= 0 or not near_total:
        return score

    near_share = presence[side]["near"] / near_total
    return score + MONSTER_DAMAGE_VALUE_PER_HP * missing_health * near_share


def is_nearly_bare_king(board_state: list, side: str) -> bool:
    """Whether `side` has only its king left, plus at most a couple of pawns."""
    pawn_count = 0
    for _, _, piece in iter_pieces(board_state):
        piece_type = piece.get("type", "")
        if not piece_type.startswith(side) or "king" in piece_type:
            continue
        if "pawn" not in piece_type:
            return False
        pawn_count += 1
    return pawn_count <= MOP_UP_MAX_DEFENDER_PAWNS


def _new_mop_up_tracker() -> dict:
    """Per-side facts the mop-up term needs, filled in during the board scan."""
    return {
        current_side: {"king": None, "material": 0, "pawns": 0, "pieces": []}
        for current_side in SIDES
    }


def _note_piece_for_mop_up(
    tracker: dict, side: str, piece_type: str, row: int, col: int, turn_count: int
) -> None:
    entry = tracker[side]
    if "king" in piece_type:
        entry["king"] = (row, col)
        return
    entry["material"] += get_material_value(piece_type, turn_count)
    if "pawn" in piece_type:
        entry["pawns"] += 1
    else:
        entry["pieces"].append((row, col, piece_type.partition("_")[2]))


def _get_mop_up_loser(tracker: dict) -> Optional[str]:
    """The side that is down to a (nearly) bare king against a decisive lead, if any."""
    for loser, winner in (SIDES, SIDES[::-1]):
        defender = tracker[loser]
        if defender["pieces"] or defender["pawns"] > MOP_UP_MAX_DEFENDER_PAWNS:
            continue
        lead = tracker[winner]["material"] - defender["material"]
        if lead < MOP_UP_MIN_MATERIAL_LEAD:
            continue
        if defender["king"] is None or tracker[winner]["king"] is None:
            continue
        return loser
    return None


def _step_king_frontier(square: tuple, distances: list, blocked_centers: tuple) -> list:
    """Give the unvisited squares a king can step to from `square` their distance."""
    reached = []
    for row_step, col_step in KING_STEPS:
        row, col = square[0] + row_step, square[1] + col_step
        if not (0 <= row < 8 and 0 <= col < 8) or distances[row * 8 + col] is not None:
            continue
        if any(_in_zone(row, col, center) for center in blocked_centers):
            continue
        distances[row * 8 + col] = distances[square[0] * 8 + square[1]] + 1
        reached.append((row, col))
    return reached


@functools.lru_cache(maxsize=None)
def _get_king_walk_distances(target: tuple, blocked_centers: tuple) -> tuple:
    """King steps from every square (index row * 8 + col) to `target`.

    The 3x3 zones around `blocked_centers` cannot be walked through. Squares with no
    way to the target, and walks that are too long, get MOP_UP_MAX_KING_DISTANCE.
    """
    distances = [None] * 64
    distances[target[0] * 8 + target[1]] = 0
    frontier = [target]
    while frontier:
        next_frontier = []
        for square in frontier:
            next_frontier.extend(
                _step_king_frontier(square, distances, blocked_centers)
            )
        frontier = next_frontier
    return tuple(
        (
            MOP_UP_MAX_KING_DISTANCE
            if distance is None
            else min(distance, MOP_UP_MAX_KING_DISTANCE)
        )
        for distance in distances
    )


def _is_line_attack(
    board_state: list, piece: tuple, target: tuple, losing_king: tuple, rook_range: int
) -> bool:
    """Whether a queen, rook or bishop at `piece` attacks `target` along an open line.

    The losing king does not block the line: it cannot hide behind itself by stepping
    straight back from a check.
    """
    row, col, name = piece
    row_gap, col_gap = target[0] - row, target[1] - col
    distance = max(abs(row_gap), abs(col_gap))
    along_lines, along_diagonals = LINE_MOVERS.get(name, (False, False))
    is_straight = row_gap == 0 or col_gap == 0
    is_diagonal = abs(row_gap) == abs(col_gap)
    if distance == 0 or not (is_straight or is_diagonal):
        return False
    if not (along_lines if is_straight else along_diagonals):
        return False
    if name == "rook" and distance > rook_range:
        return False
    row_step, col_step = row_gap // distance, col_gap // distance
    for step in range(1, distance):
        square = (row + step * row_step, col + step * col_step)
        if square != losing_king and board_state[square[0]][square[1]]:
            return False
    return True


def _is_square_denied(square: tuple, winner: dict, context: dict) -> bool:
    """Whether the losing king is (by this estimate) unable to step to `square`."""
    row, col = square
    if not (0 <= row < 8 and 0 <= col < 8):
        return True
    if any(_in_zone(row, col, center) for center in context["blocked_centers"]):
        return True
    # A king does not defend its own pieces in this variant: the losing king may take
    # a piece standing next to the winner's king unless another piece covers it.
    is_occupied = any(piece[:2] == square for piece in winner["pieces"])
    if not is_occupied and _in_zone(row, col, winner["king"]):
        return True
    return any(
        _is_line_attack(
            context["board_state"],
            piece,
            square,
            context["losing_king"],
            context["rook_range"],
        )
        for piece in winner["pieces"]
    )


def _count_denied_squares(winner: dict, context: dict) -> int:
    """How many of the eight squares around the losing king it cannot step to."""
    row, col = context["losing_king"]
    return sum(
        _is_square_denied((row + row_step, col + col_step), winner, context)
        for row_step, col_step in KING_STEPS
    )


def _score_mop_up(winner: dict, context: dict) -> float:
    """Bonus for the winning side's progress towards mating a (nearly) bare king.

    Positions only, no move generation: the losing king near an edge or corner, the
    winner's king next to it, the winner's pieces within reach and few squares left
    for the losing king. `context` holds the board, the losing king's square, the
    centres of the zones kings cannot enter and the current rook range.
    """
    losing_king = context["losing_king"]
    row, col = losing_king
    center_distance = max(3 - row, row - 4) + max(3 - col, col - 4)
    score = MOP_UP_EDGE_VALUE * center_distance

    king_row, king_col = winner["king"]
    king_distance = _get_king_walk_distances(losing_king, context["blocked_centers"])[
        king_row * 8 + king_col
    ]
    score += MOP_UP_KING_PROXIMITY_VALUE * (MOP_UP_MAX_KING_DISTANCE - king_distance)

    denied_squares = min(
        _count_denied_squares(winner, context), MOP_UP_MAX_DENIED_SQUARES
    )
    score += MOP_UP_CONFINEMENT_VALUE * denied_squares

    for piece_row, piece_col, _ in winner["pieces"]:
        distance = max(abs(piece_row - row), abs(piece_col - col))
        distance = max(distance, MOP_UP_PIECE_MIN_DISTANCE)
        score += MOP_UP_PIECE_PROXIMITY_VALUE * (MOP_UP_PIECE_MAX_DISTANCE - distance)
    return score


def _apply_mop_up(
    totals: dict,
    tracker: dict,
    loser: str,
    live_monsters: list[dict],
    game_state: GameState,
) -> None:
    """Add the mop-up term to the winner's total against `loser`'s nearly bare king.

    The kings' piece-square bonuses are for the middlegame (stay home, stay safe) and
    would pull against the mating plan, so they are taken back out here. So is the
    penalty for the loser being in check: a check that is not mate is no progress, and
    paying for it makes the winner check forever instead of closing in.
    """
    winner = SIDES[1] if loser == SIDES[0] else SIDES[0]
    blocked_centers = tuple(
        sorted({tuple(monster["position"]) for monster in live_monsters})
    )
    context = {
        "board_state": game_state["board_state"],
        "losing_king": tracker[loser]["king"],
        "blocked_centers": blocked_centers,
        "rook_range": get_rook_range(game_state["turn_count"]),
    }
    # Fade the term in as the defender's last pawns go, so crossing into the mop-up
    # regime is not worth far more than the pawn that was captured to get there.
    weight = 1 - tracker[loser]["pawns"] / (MOP_UP_MAX_DEFENDER_PAWNS + 1)
    totals[winner] += weight * _score_mop_up(tracker[winner], context)
    if (game_state.get("check") or {}).get(loser):
        totals[loser] += CHECK_PENALTY
    for current_side in SIDES:
        king_row, king_col = tracker[current_side]["king"]
        totals[current_side] -= get_square_bonus(
            f"{current_side}_king", king_row, king_col
        )


def evaluate(game_state: GameState, side: str = "black") -> int:
    """Score a game state in centipawns from `side`'s point of view.

    Positive means `side` is better. A decided game returns +/- MATE_SCORE and a draw 0.
    """
    opponent = "white" if side == "black" else "black"
    side_lost = game_state.get(f"{side}_defeat", False)
    opponent_lost = game_state.get(f"{opponent}_defeat", False)
    if side_lost and opponent_lost:
        return 0
    if side_lost:
        return -MATE_SCORE
    if opponent_lost:
        return MATE_SCORE

    board_state = game_state["board_state"]
    turn_count = game_state["turn_count"]
    live_monsters = _get_live_monsters(board_state)
    spawn_squares = _get_spawn_squares_due_soon(turn_count)

    totals = {"white": 0.0, "black": 0.0}
    pawn_counts = {"white": 0, "black": 0}
    non_king_counts = {"white": 0, "black": 0}
    lowest_marked_value = {"white": None, "black": None}
    mop_up_tracker = _new_mop_up_tracker()
    monster_presence = {
        monster["type"]: {
            current_side: {"closest": MONSTER_APPROACH_RANGE, "near": 0}
            for current_side in SIDES
        }
        for monster in live_monsters
    }

    for row, col, piece in iter_pieces(board_state):
        piece_type = piece.get("type", "")
        piece_side = piece_type.partition("_")[0]
        if piece_side not in totals:
            continue
        totals[piece_side] += _score_piece(
            piece, piece_side, row, col, turn_count, live_monsters, spawn_squares
        )
        _note_piece_for_mop_up(
            mop_up_tracker, piece_side, piece_type, row, col, turn_count
        )
        if "king" in piece_type:
            continue
        non_king_counts[piece_side] += 1
        if "pawn" in piece_type:
            pawn_counts[piece_side] += 1
        if piece.get("marked_for_death"):
            value = get_material_value(piece_type, turn_count)
            current = lowest_marked_value[piece_side]
            lowest_marked_value[piece_side] = (
                value if current is None else min(current, value)
            )
        if live_monsters:
            _note_piece_near_monsters(
                monster_presence, live_monsters, row, col, piece, piece_side, turn_count
            )

    # Only the two kings left is a draw.
    if non_king_counts["white"] == 0 and non_king_counts["black"] == 0:
        return 0

    for current_side in SIDES:
        totals[current_side] += _score_side_globals(
            game_state, current_side, pawn_counts[current_side]
        )
        # A side with marked pieces must surrender exactly one of them.
        if lowest_marked_value[current_side] is not None:
            totals[current_side] -= lowest_marked_value[current_side]

    mop_up_loser = _get_mop_up_loser(mop_up_tracker)
    if mop_up_loser is not None:
        _apply_mop_up(totals, mop_up_tracker, mop_up_loser, live_monsters, game_state)
        return int(round(totals[side] - totals[opponent]))

    # Reward closing in on live monsters and the damage already dealt to them.
    for monster, current_side in itertools.product(live_monsters, SIDES):
        totals[current_side] += _score_monster_pursuit(
            monster, monster_presence[monster["type"]], current_side
        )

    return int(round(totals[side] - totals[opponent]))
