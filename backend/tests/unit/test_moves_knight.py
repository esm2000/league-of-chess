import copy
import itertools
import src.moves as moves
from mocks.empty_game import empty_game
from mocks.starting_game import starting_game


def test_knight_movement():
    ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|##|__|##|__|##|
    ## 3 |##|__|##|wk|##|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|

    ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|##|__|##|__|##|
    ## 3 |##|__|##|bk|##|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|
    for side in ["white", "black"]:
        curr_game_state = copy.deepcopy(empty_game)
        curr_game_state["board_state"][3][3] = [{"type": f"{side}_knight"}]

        prev_game_state = copy.deepcopy(curr_game_state)

        curr_position = [3, 3]

        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, prev_game_state, curr_position
        )
        assert sorted(
            [[1, 4], [2, 5], [4, 5], [5, 2], [5, 4], [4, 1], [2, 1], [1, 2]]
        ) == sorted(possible_moves_and_captures["possible_moves"])
        assert len(possible_moves_and_captures["possible_captures"]) == 0


def test_knight_capture():
    #     ##    0  1  2  3  4  5  6  7
    #     ## 0 |__|##|__|##|__|##|__|##|
    #     ## 1 |##|__|bp|__|bp|__|##|__|
    #     ## 2 |__|bp|__|##|__|bp|__|##|
    #     ## 3 |##|__|##|wk|##|__|##|__|
    #     ## 4 |__|bp|__|##|__|bp|__|##|
    #     ## 5 |##|__|bp|__|bp|__|##|__|
    #     ## 6 |__|##|__|##|__|##|__|##|
    #     ## 7 |##|__|##|__|##|__|##|__|

    #     ##    0  1  2  3  4  5  6  7
    #     ## 0 |__|##|__|##|__|##|__|##|
    #     ## 1 |##|__|wp|__|wp|__|##|__|
    #     ## 2 |__|wp|__|##|__|wp|__|##|
    #     ## 3 |##|__|##|bk|##|__|##|__|
    #     ## 4 |__|wp|__|##|__|wp|__|##|
    #     ## 5 |##|__|wp|__|wp|__|##|__|
    #     ## 6 |__|##|__|##|__|##|__|##|
    #     ## 7 |##|__|##|__|##|__|##|__|
    for side in ["white", "black"]:
        opposite_side = "white" if side == "black" else "black"
        curr_game_state = copy.deepcopy(empty_game)
        curr_game_state["board_state"][3][3] = [{"type": f"{side}_knight"}]

        curr_game_state["board_state"][1][4] = [{"type": f"{opposite_side}_pawn"}]
        curr_game_state["board_state"][2][5] = [{"type": f"{opposite_side}_pawn"}]
        curr_game_state["board_state"][4][5] = [{"type": f"{opposite_side}_pawn"}]
        curr_game_state["board_state"][5][2] = [{"type": f"{opposite_side}_pawn"}]
        curr_game_state["board_state"][5][4] = [{"type": f"{opposite_side}_pawn"}]
        curr_game_state["board_state"][4][1] = [{"type": f"{opposite_side}_pawn"}]
        curr_game_state["board_state"][2][1] = [{"type": f"{opposite_side}_pawn"}]
        curr_game_state["board_state"][1][2] = [{"type": f"{opposite_side}_pawn"}]

        prev_game_state = copy.deepcopy(curr_game_state)
        prev_game_state["board_state"][2][1] = None
        prev_game_state["board_state"][1][1] = [{"type": f"{opposite_side}_pawn"}]

        curr_position = [3, 3]

        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, prev_game_state, curr_position
        )
        assert sorted(
            [[1, 4], [2, 5], [4, 5], [5, 2], [5, 4], [4, 1], [2, 1], [1, 2]]
        ) == sorted(possible_moves_and_captures["possible_moves"])
        assert sorted(
            [
                [[1, 4], [1, 4]],
                [[2, 5], [2, 5]],
                [[4, 5], [4, 5]],
                [[5, 2], [5, 2]],
                [[5, 4], [5, 4]],
                [[4, 1], [4, 1]],
                [[2, 1], [2, 1]],
                [[1, 2], [1, 2]],
            ]
        ) == sorted(possible_moves_and_captures["possible_captures"])


def get_knight_path_squares(curr_pos, dest):
    """Return the two L-shaped paths' intermediate squares from curr_pos to dest."""
    rel = [dest[0] - curr_pos[0], dest[1] - curr_pos[1]]
    if abs(rel[0]) == 2:
        path_1 = [
            [curr_pos[0] + rel[0] // 2, curr_pos[1]],
            [curr_pos[0] + rel[0], curr_pos[1]],
        ]
        path_2 = [
            [curr_pos[0], curr_pos[1] + rel[1]],
            [curr_pos[0] + rel[0] // 2, curr_pos[1] + rel[1]],
        ]
    else:
        path_1 = [
            [curr_pos[0], curr_pos[1] + rel[1] // 2],
            [curr_pos[0], curr_pos[1] + rel[1]],
        ]
        path_2 = [
            [curr_pos[0] + rel[0], curr_pos[1]],
            [curr_pos[0] + rel[0], curr_pos[1] + rel[1] // 2],
        ]
    return path_1, path_2


def _get_knight_blocking_positions(curr_position, enemy_position):
    path_1_blocking_positions = []
    path_2_blocking_positions = []
    negative_row = True if enemy_position[0] - curr_position[0] < 0 else False
    negative_column = True if enemy_position[1] - curr_position[1] < 0 else False
    if abs(enemy_position[0] - curr_position[0]) == 2:
        path_1_blocking_positions.append([-1 if negative_row else 1, 0])
        path_1_blocking_positions.append([-2 if negative_row else 2, 0])
        path_2_blocking_positions.append([0, -1 if negative_column else 1])
        path_2_blocking_positions.append(
            [-1 if negative_row else 1, -1 if negative_column else 1]
        )
    elif abs(enemy_position[1] - curr_position[1]) == 2:
        path_1_blocking_positions.append([0, -1 if negative_column else 1])
        path_1_blocking_positions.append([0, -2 if negative_column else 2])
        path_2_blocking_positions.append([-1 if negative_row else 1, 0])
        path_2_blocking_positions.append(
            [-1 if negative_row else 1, -1 if negative_column else 1]
        )

    for blocking_index, blocking_position in enumerate(path_1_blocking_positions):
        path_1_blocking_positions[blocking_index] = [
            blocking_position[0] + curr_position[0],
            blocking_position[1] + curr_position[1],
        ]

    for blocking_index, blocking_position in enumerate(path_2_blocking_positions):
        path_2_blocking_positions[blocking_index] = [
            blocking_position[0] + curr_position[0],
            blocking_position[1] + curr_position[1],
        ]
    return path_1_blocking_positions, path_2_blocking_positions


def _assert_knight_not_blocked_on_one_path(
    side, curr_position, enemy_position, blocking_positions
):
    opposite_side = "white" if side == "black" else "black"
    for blocking_position in blocking_positions:
        curr_game_state = copy.deepcopy(empty_game)
        curr_game_state["board_state"][3][3] = [{"type": f"{side}_knight"}]
        curr_game_state["board_state"][enemy_position[0]][enemy_position[1]] = [
            {"type": f"{opposite_side}_pawn"}
        ]
        curr_game_state["board_state"][blocking_position[0]][blocking_position[1]] = [
            {"type": f"{opposite_side}_pawn"}
        ]

        prev_game_state = copy.deepcopy(curr_game_state)

        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, prev_game_state, curr_position
        )
        assert enemy_position in possible_moves_and_captures["possible_moves"]
        assert [enemy_position, enemy_position] in possible_moves_and_captures[
            "possible_captures"
        ]


def _get_accessible_knight_destinations(
    curr_position, enemy_position, enemy_positions, blocker_set
):
    expected_accessible = []
    for other_dest in enemy_positions:
        if other_dest == enemy_position:
            continue
        p1, p2 = get_knight_path_squares(curr_position, other_dest)
        p1_blocked = any(tuple(sq) in blocker_set for sq in p1)
        p2_blocked = any(tuple(sq) in blocker_set for sq in p2)
        if not (p1_blocked and p2_blocked):
            expected_accessible.append(other_dest)
    return expected_accessible


def _assert_knight_blocked_on_both_paths(
    side,
    curr_position,
    enemy_position,
    enemy_positions,
    path_1_blocking_positions,
    path_2_blocking_positions,
):
    opposite_side = "white" if side == "black" else "black"
    for path_1_blocking_index, path_2_blocking_index in itertools.product(
        range(2), range(2)
    ):
        path_1_blocking_position = path_1_blocking_positions[path_1_blocking_index]
        path_2_blocking_position = path_2_blocking_positions[path_2_blocking_index]

        curr_game_state = copy.deepcopy(empty_game)
        curr_game_state["board_state"][3][3] = [{"type": f"{side}_knight"}]
        for enemy_position_ in enemy_positions:
            curr_game_state["board_state"][enemy_position_[0]][enemy_position_[1]] = [
                {"type": f"{opposite_side}_pawn"}
            ]

        curr_game_state["board_state"][path_1_blocking_position[0]][
            path_1_blocking_position[1]
        ] = [{"type": f"{opposite_side}_pawn"}]
        curr_game_state["board_state"][path_2_blocking_position[0]][
            path_2_blocking_position[1]
        ] = [{"type": f"{opposite_side}_pawn"}]

        prev_game_state = copy.deepcopy(curr_game_state)

        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, prev_game_state, curr_position
        )
        expected_positions = copy.deepcopy(enemy_positions)
        expected_positions.remove(enemy_position)

        assert enemy_position not in possible_moves_and_captures["possible_moves"]
        assert [enemy_position, enemy_position] not in possible_moves_and_captures[
            "possible_captures"
        ]

        # compute exactly which other destinations are collaterally blocked by the two blockers
        blocker_set = {tuple(path_1_blocking_position), tuple(path_2_blocking_position)}
        expected_accessible = _get_accessible_knight_destinations(
            curr_position, enemy_position, enemy_positions, blocker_set
        )

        assert sorted(possible_moves_and_captures["possible_moves"]) == sorted(
            expected_accessible
        )
        assert sorted(possible_moves_and_captures["possible_captures"]) == sorted(
            [[pos, pos] for pos in expected_accessible]
        )


def test_knight_blocked():
    ##    0  1  2  3  4  5  6  7       0  1  2  3  4  5  6  7      0  1  2  3  4  5  6  7       0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|  0 |__|##|__|##|__|##|__|##| 0 |__|##|__|##|__|##|__|##| 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|bp|__|##|__|  1 |##|__|##|wp|bp|__|##|__| 1 |##|__|##|__|bp|__|##|__| 1 |##|__|##|bp|bp|__|##|__|
    ## 2 |__|##|__|wp|__|##|__|##|  2 |__|##|__|##|__|##|__|##| 2 |__|##|__|bp|bp|##|__|##| 2 |__|##|__|##|bp|##|__|##|
    ## 3 |##|__|##|wk|##|__|##|__|  3 |##|__|##|wk|##|__|##|__| 3 |##|__|##|wk|##|__|##|__| 3 |##|__|##|wk|##|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|  4 |__|##|__|##|__|##|__|##| 4 |__|##|__|##|__|##|__|##| 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|  5 |##|__|##|__|##|__|##|__| 5 |##|__|##|__|##|__|##|__| 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|  6 |__|##|__|##|__|##|__|##| 6 |__|##|__|##|__|##|__|##| 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|  7 |##|__|##|__|##|__|##|__| 7 |##|__|##|__|##|__|##|__| 7 |##|__|##|__|##|__|##|__|

    #  not blocked                  not blocked                 blocked                     blocked

    # 3, 3 -> 1, 4 | squares in possible paths = [3, 4] [2, 4] [2, 3] [1, 3]

    # [1, 4] - [3, 3] = [-2, 1]

    # [2, 3] - [3, 3] = [-1, 0] # up 1 row (negative)
    # [1, 3] - [3, 3] = [-2, 0] # up 2 rows (negative)
    # [3, 4] - [3, 3] = [0, 1] # up 1 column (positive)
    # [2, 4] - [3, 3] = [-1, 1] #  # up 1 row (negative), up 1 column (positive)

    # 3, 3 -> 4, 1 | squares in possible paths = [3, 2] [3, 1] [4, 3] [4, 2]

    # [4, 1] - [3, 3] = [1, -2]

    # [3, 2] - [3, 3] = [0, -1]  # up 1 column (negative)
    # [3, 1] - [3, 3] = [0, -2]  # up 2 columns (negative)
    # [4, 3] - [3, 3] = [1, 0]   # up 1 row (positive)
    # [4, 2] - [3, 3] = [1, -1]  # up 1 row (positive), up 1 column (negative)

    enemy_positions = [[4, 1], [5, 2], [5, 4], [4, 5], [2, 5], [1, 4], [1, 2], [2, 1]]
    curr_position = [3, 3]

    for side in ["white", "black"]:
        for enemy_position in enemy_positions:
            path_1_blocking_positions, path_2_blocking_positions = (
                _get_knight_blocking_positions(curr_position, enemy_position)
            )

            # confirm that being blocked on one of the two paths to a square shouldn't block knight
            _assert_knight_not_blocked_on_one_path(
                side,
                curr_position,
                enemy_position,
                path_1_blocking_positions + path_2_blocking_positions,
            )
            # confirm that being blocked on two of the paths to a square should block a knight
            _assert_knight_blocked_on_both_paths(
                side,
                curr_position,
                enemy_position,
                enemy_positions,
                path_1_blocking_positions,
                path_2_blocking_positions,
            )


def test_knight_cant_capture_king():
    ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|bK|__|##|__|
    ## 2 |__|##|__|##|__|##|__|##|
    ## 3 |##|__|##|wk|##|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|

    ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|wK|__|##|__|
    ## 2 |__|##|__|##|__|##|__|##|
    ## 3 |##|__|##|bk|##|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|

    enemy_positions = [[1, 4], [2, 5], [4, 5], [5, 4], [5, 2], [4, 1], [2, 1], [1, 2]]
    curr_position = [3, 3]

    for side in ["white", "black"]:
        opposite_side = "white" if side == "black" else "black"
        for enemy_position in enemy_positions:
            curr_game_state = copy.deepcopy(empty_game)
            curr_game_state["board_state"][curr_position[0]][curr_position[0]] = [
                {"type": f"{side}_knight"}
            ]
            curr_game_state["board_state"][enemy_position[0]][enemy_position[1]] = [
                {"type": f"{opposite_side}_king"}
            ]

            prev_game_state = copy.deepcopy(curr_game_state)

            possible_moves_and_captures = moves.get_moves_for_knight(
                curr_game_state, prev_game_state, curr_position
            )
            expected_positions = copy.deepcopy(enemy_positions)
            expected_positions.remove(enemy_position)

            assert sorted(expected_positions) == sorted(
                possible_moves_and_captures["possible_moves"]
            )
            assert len(possible_moves_and_captures["possible_captures"]) == 0


def _assert_knight_overflow(side, row, col, relative_positions):
    curr_game_state = copy.deepcopy(empty_game)
    curr_game_state["board_state"][row][col] = [{"type": f"{side}_knight"}]
    prev_game_state = copy.deepcopy(curr_game_state)
    for relative_position in relative_positions:
        ending_position = [relative_position[0] + row, relative_position[1] + col]
        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, prev_game_state, [row, col]
        )
        if (
            ending_position[0] >= 8
            or ending_position[1] >= 8
            or ending_position[0] < 0
            or ending_position[1] < 0
        ):
            assert ending_position not in possible_moves_and_captures["possible_moves"]
        else:
            assert ending_position in possible_moves_and_captures["possible_moves"]
        assert len(possible_moves_and_captures["possible_captures"]) == 0


def test_knight_overflow():
    for side in ["white", "black"]:
        relative_positions = [
            [1, 2],
            [-1, 2],
            [1, -2],
            [-1, -2],
            [2, 1],
            [-2, 1],
            [2, -1],
            [-2, -1],
        ]
        rows_and_columns = [0, 1, 6, 7]

        for row, col in itertools.product(rows_and_columns, rows_and_columns):
            _assert_knight_overflow(side, row, col, relative_positions)


def test_knight_interactions_with_neutral_monster():
    ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|##|__|##|__|##|
    ## 3 |##|__|##|wk|##|__|##|__|
    ## 4 |__|##|__|##|__|nd|__|##|
    ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|

    ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|##|__|##|__|##|
    ## 3 |##|__|##|bk|##|__|##|__|
    ## 4 |__|##|__|##|__|nd|__|##|
    ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|

    relative_positions = [
        [1, 2],
        [-1, 2],
        [1, -2],
        [-1, -2],
        [2, 1],
        [-2, 1],
        [2, -1],
        [-2, -1],
    ]

    for side, health, monster, relative_position in itertools.product(
        ["white", "black"],
        [5, 1],
        ["dragon", "baron_nashor", "board_herald"],
        relative_positions,
    ):
        monster_position = [3 + relative_position[0], 3 + relative_position[1]]
        curr_game_state = copy.deepcopy(empty_game)
        curr_game_state["board_state"][3][3] = [{"type": f"{side}_knight"}]
        curr_game_state["board_state"][monster_position[0]][monster_position[1]] = [
            {"type": f"neutral_{monster}", "health": health}
        ]
        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, None, [3, 3]
        )
        assert monster_position in possible_moves_and_captures["possible_moves"]
        if health > 1:
            assert len(possible_moves_and_captures["possible_captures"]) == 0
        else:
            assert [
                [monster_position, monster_position]
            ] == possible_moves_and_captures["possible_captures"]


def test_knight_starting_position():
    curr_game_state = copy.deepcopy(starting_game)
    starting_positions = [[0, 1], [0, 6], [7, 1], [7, 6]]

    for starting_position in starting_positions:
        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, None, [starting_position[0], starting_position[1]]
        )
        assert len(possible_moves_and_captures["possible_moves"]) == 0
        assert len(possible_moves_and_captures["possible_captures"]) == 0


def test_knight_capturing_adjacent_bishop():
    ##    0  1  2  3  4  5  6  7        ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|      ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|bb|##|__|      ## 1 |##|__|##|__|##|wb|##|__|
    ## 2 |__|##|__|##|__|bp|__|##|      ## 2 |__|##|__|##|__|wp|__|##|
    ## 3 |##|__|##|wk|##|__|##|__|      ## 3 |##|__|##|bk|##|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|      ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|      ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|      ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|      ## 7 |##|__|##|__|##|__|##|__|

    for side in ["white", "black"]:
        opposite_side = "white" if side == "black" else "black"
        curr_game_state = copy.deepcopy(empty_game)
        curr_game_state["board_state"][3][3] = [{"type": f"{side}_knight"}]
        curr_game_state["board_state"][1][5] = [{"type": f"{opposite_side}_bishop"}]
        curr_game_state["board_state"][2][5] = [{"type": f"{opposite_side}_pawn"}]

        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, None, [3, 3]
        )

        # moving to [2, 5] would allow the capturing of [1, 5] and [2, 5]
        # moving to [1, 4] would allow the capturing of [1, 5]
        assert sorted(possible_moves_and_captures["possible_captures"]) == sorted(
            [[[2, 5], [2, 5]], [[2, 5], [1, 5]], [[1, 4], [1, 5]]]
        )


def test_knight_not_being_allowed_to_move_to_sword_in_stone_square():
    ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|ss|__|##|__|
    ## 2 |__|##|__|##|__|##|__|##|
    ## 3 |##|__|##|wk|##|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|

    ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|ss|__|##|__|
    ## 2 |__|##|__|__|__|##|__|##|
    ## 3 |##|__|##|bk|##|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|
    for side in ["white", "black"]:
        for sword_in_the_stone_position in [
            [1, 4],
            [2, 5],
            [4, 5],
            [5, 2],
            [5, 4],
            [4, 1],
            [2, 1],
            [1, 2],
        ]:
            curr_game_state = copy.deepcopy(empty_game)
            curr_game_state["turn_count"] = 0
            curr_game_state["board_state"][3][3] = [{"type": f"{side}_knight"}]
            curr_game_state["sword_in_the_stone_position"] = sword_in_the_stone_position

            prev_game_state = copy.deepcopy(curr_game_state)
            curr_position = [3, 3]

            possible_moves_and_captures = moves.get_moves_for_knight(
                curr_game_state, prev_game_state, curr_position
            )
            assert (
                sword_in_the_stone_position
                not in possible_moves_and_captures["possible_moves"]
            )


def test_knight_blocked_by_sword_in_stone_and_another_piece():
    # sword in stone buff should be able to block knight
    # (when used with another piece due to every possible move having two paths)

    ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|ss|bk|##|__|##|
    ## 3 |##|__|##|wk|##|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|

    ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|ss|wk|##|__|##|
    ## 3 |##|__|##|bk|##|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|
    for side in ["white", "black"]:
        opposite_side = "white" if side == "black" else "black"
        curr_game_state = copy.deepcopy(empty_game)
        curr_game_state["turn_count"] = 0
        curr_game_state["board_state"][3][3] = [{"type": f"{side}_knight"}]
        curr_game_state["sword_in_the_stone_position"] = [2, 2]
        curr_game_state["board_state"][2][4] = [{"type": f"{opposite_side}_knight"}]

        prev_game_state = copy.deepcopy(curr_game_state)
        curr_position = [3, 3]

        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, prev_game_state, curr_position
        )
        assert [2, 2] not in possible_moves_and_captures["possible_moves"]


def test_knight_partially_blocked_by_sword_in_stone():
    # even thought the sword in stone buff is blocking the knight,
    # it should still have access via an alternate route

    ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|ss|__|##|__|##|
    ## 3 |##|__|##|wk|##|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|

    ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|ss|__|##|__|##|
    ## 3 |##|__|##|bk|##|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|
    for side in ["white", "black"]:
        curr_game_state = copy.deepcopy(empty_game)
        curr_game_state["turn_count"] = 0
        curr_game_state["board_state"][3][3] = [{"type": f"{side}_knight"}]
        curr_game_state["sword_in_the_stone_position"] = [2, 2]

        prev_game_state = copy.deepcopy(curr_game_state)
        curr_position = [3, 3]

        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, prev_game_state, curr_position
        )
        expected_positions = [[1, 2], [1, 4], [2, 1], [2, 5]]
        for expected_position in expected_positions:
            assert expected_position in possible_moves_and_captures["possible_moves"]


def _assert_knight_threatening_move(side, king_position):
    opposite_side = "white" if side == "black" else "black"
    curr_game_state = copy.deepcopy(empty_game)
    curr_game_state["board_state"][3][3] = [{"type": f"{side}_knight"}]
    if king_position[0] is not None:
        curr_game_state["board_state"][king_position[0]][king_position[1]] = [
            {"type": f"{opposite_side}_king"}
        ]

    prev_game_state = copy.deepcopy(curr_game_state)

    curr_position = [3, 3]

    possible_moves_and_captures = moves.get_moves_for_knight(
        curr_game_state, prev_game_state, curr_position
    )

    assert [king_position, king_position] not in possible_moves_and_captures[
        "possible_captures"
    ]
    assert len(possible_moves_and_captures["possible_captures"]) == 0
    if king_position[0] is not None:
        assert [king_position] == possible_moves_and_captures["threatening_move"]
    else:
        assert [king_position] not in possible_moves_and_captures["threatening_move"]
        assert len(possible_moves_and_captures["threatening_move"]) == 0


def test_knight_threatening_move():
    ##    0  1  2  3  4  5  6  7        ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|      ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|      ## 1 |##|__|##|__|bK|__|##|__|
    ## 2 |__|##|__|##|__|##|__|##|      ## 2 |__|##|__|##|__|##|__|##|
    ## 3 |##|__|##|wk|##|__|##|__|      ## 3 |##|__|##|wk|__|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|      ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|      ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|      ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|      ## 7 |##|__|##|__|##|__|##|__|

    ##    0  1  2  3  4  5  6  7        ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|      ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|      ## 1 |##|__|##|__|wK|__|##|__|
    ## 2 |__|##|__|##|__|##|__|##|      ## 2 |__|##|__|##|__|##|__|##|
    ## 3 |##|__|##|bk|##|__|##|__|      ## 3 |##|__|##|bk|__|__|##|__|
    ## 4 |__|##|__|##|__|##|__|##|      ## 4 |__|##|__|##|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|      ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|      ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|      ## 7 |##|__|##|__|##|__|##|__|
    king_positions = [
        [None, None],
        [1, 4],
        [4, 5],
        [5, 4],
        [5, 2],
        [4, 1],
        [2, 1],
        [1, 2],
    ]
    for side in ["white", "black"]:
        for king_position in king_positions:
            _assert_knight_threatening_move(side, king_position)


def test_knight_with_three_or_more_dragon_buff_stacks_ignores_unit_collision_with_ally_pawns():
    ##    0  1  2  3  4  5  6  7        ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|      ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|      ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|wp|__|##|__|##|      ## 2 |__|##|__|bp|__|##|__|##|
    ## 3 |##|__|wp|wk|wp|__|##|__|      ## 3 |##|__|bp|bk|bp|__|##|__|
    ## 4 |__|##|__|wp|__|##|__|##|      ## 4 |__|##|__|bp|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|      ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|      ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|      ## 7 |##|__|##|__|##|__|##|__|

    # Ally pawns at [2,3], [3,4], [4,3], [3,2] block both paths to all 8 knight destinations.
    # With 3+ dragon buff stacks, ally pawn collisions should be ignored.
    for side in ["white", "black"]:
        for dragon_buff_stacks in [3, 4, 5]:
            curr_game_state = copy.deepcopy(empty_game)
            curr_game_state["board_state"][3][3] = [
                {"type": f"{side}_knight", "dragon_buff": dragon_buff_stacks}
            ]
            curr_game_state["board_state"][2][3] = [{"type": f"{side}_pawn"}]
            curr_game_state["board_state"][3][4] = [{"type": f"{side}_pawn"}]
            curr_game_state["board_state"][4][3] = [{"type": f"{side}_pawn"}]
            curr_game_state["board_state"][3][2] = [{"type": f"{side}_pawn"}]

            prev_game_state = copy.deepcopy(curr_game_state)

            possible_moves_and_captures = moves.get_moves_for_knight(
                curr_game_state, prev_game_state, [3, 3]
            )
            expected_destinations = [
                [1, 2],
                [1, 4],
                [2, 1],
                [2, 5],
                [4, 1],
                [4, 5],
                [5, 2],
                [5, 4],
            ]
            assert sorted(possible_moves_and_captures["possible_moves"]) == sorted(
                expected_destinations
            )
            assert len(possible_moves_and_captures["possible_captures"]) == 0


def test_knight_with_three_dragon_buff_stacks_does_not_ignore_unit_collision_with_ally_non_pawns():
    ##    0  1  2  3  4  5  6  7        ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|      ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|      ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|wr|__|##|__|##|      ## 2 |__|##|__|br|__|##|__|##|
    ## 3 |##|__|wr|wk|wr|__|##|__|      ## 3 |##|__|br|bk|br|__|##|__|
    ## 4 |__|##|__|wr|__|##|__|##|      ## 4 |__|##|__|br|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|      ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|      ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|      ## 7 |##|__|##|__|##|__|##|__|

    # With exactly 3 dragon buff stacks, ally non-pawn pieces should still block the knight.
    for side in ["white", "black"]:
        for ally_piece_type in ["knight", "bishop", "rook", "queen"]:
            curr_game_state = copy.deepcopy(empty_game)
            curr_game_state["board_state"][3][3] = [
                {"type": f"{side}_knight", "dragon_buff": 3}
            ]
            curr_game_state["board_state"][2][3] = [
                {"type": f"{side}_{ally_piece_type}"}
            ]
            curr_game_state["board_state"][3][4] = [
                {"type": f"{side}_{ally_piece_type}"}
            ]
            curr_game_state["board_state"][4][3] = [
                {"type": f"{side}_{ally_piece_type}"}
            ]
            curr_game_state["board_state"][3][2] = [
                {"type": f"{side}_{ally_piece_type}"}
            ]

            prev_game_state = copy.deepcopy(curr_game_state)

            possible_moves_and_captures = moves.get_moves_for_knight(
                curr_game_state, prev_game_state, [3, 3]
            )
            assert len(possible_moves_and_captures["possible_moves"]) == 0
            assert len(possible_moves_and_captures["possible_captures"]) == 0


def test_knight_with_three_dragon_buff_stacks_does_not_ignore_unit_collision_with_enemy_pawns():
    ##    0  1  2  3  4  5  6  7        ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|      ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|      ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|bp|__|##|__|##|      ## 2 |__|##|__|wp|__|##|__|##|
    ## 3 |##|__|bp|wk|bp|__|##|__|      ## 3 |##|__|wp|bk|wp|__|##|__|
    ## 4 |__|##|__|bp|__|##|__|##|      ## 4 |__|##|__|wp|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|      ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|      ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|      ## 7 |##|__|##|__|##|__|##|__|

    # With 3 dragon buff stacks, enemy pawns should still block the knight.
    for side in ["white", "black"]:
        opposite_side = "white" if side == "black" else "black"
        curr_game_state = copy.deepcopy(empty_game)
        curr_game_state["board_state"][3][3] = [
            {"type": f"{side}_knight", "dragon_buff": 3}
        ]
        curr_game_state["board_state"][2][3] = [{"type": f"{opposite_side}_pawn"}]
        curr_game_state["board_state"][3][4] = [{"type": f"{opposite_side}_pawn"}]
        curr_game_state["board_state"][4][3] = [{"type": f"{opposite_side}_pawn"}]
        curr_game_state["board_state"][3][2] = [{"type": f"{opposite_side}_pawn"}]

        prev_game_state = copy.deepcopy(curr_game_state)

        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, prev_game_state, [3, 3]
        )
        assert len(possible_moves_and_captures["possible_moves"]) == 0
        assert len(possible_moves_and_captures["possible_captures"]) == 0


def test_knight_with_three_dragon_buff_stacks_does_not_ignore_unit_collision_with_enemy_non_pawns():
    ##    0  1  2  3  4  5  6  7        ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|      ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|      ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|br|__|##|__|##|      ## 2 |__|##|__|wr|__|##|__|##|
    ## 3 |##|__|br|wk|br|__|##|__|      ## 3 |##|__|wr|bk|wr|__|##|__|
    ## 4 |__|##|__|br|__|##|__|##|      ## 4 |__|##|__|wr|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|      ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|      ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|      ## 7 |##|__|##|__|##|__|##|__|

    # With 3 dragon buff stacks, enemy non-pawn pieces should still block the knight.
    for side in ["white", "black"]:
        opposite_side = "white" if side == "black" else "black"
        for enemy_piece_type in ["knight", "bishop", "rook", "queen"]:
            curr_game_state = copy.deepcopy(empty_game)
            curr_game_state["board_state"][3][3] = [
                {"type": f"{side}_knight", "dragon_buff": 3}
            ]
            curr_game_state["board_state"][2][3] = [
                {"type": f"{opposite_side}_{enemy_piece_type}"}
            ]
            curr_game_state["board_state"][3][4] = [
                {"type": f"{opposite_side}_{enemy_piece_type}"}
            ]
            curr_game_state["board_state"][4][3] = [
                {"type": f"{opposite_side}_{enemy_piece_type}"}
            ]
            curr_game_state["board_state"][3][2] = [
                {"type": f"{opposite_side}_{enemy_piece_type}"}
            ]

            prev_game_state = copy.deepcopy(curr_game_state)

            possible_moves_and_captures = moves.get_moves_for_knight(
                curr_game_state, prev_game_state, [3, 3]
            )
            assert len(possible_moves_and_captures["possible_moves"]) == 0
            assert len(possible_moves_and_captures["possible_captures"]) == 0


def test_knight_with_four_or_more_dragon_buff_stacks_ignores_unit_collision_with_ally_pieces():
    ##    0  1  2  3  4  5  6  7        ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|      ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|      ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|wr|__|##|__|##|      ## 2 |__|##|__|br|__|##|__|##|
    ## 3 |##|__|wr|wk|wr|__|##|__|      ## 3 |##|__|br|bk|br|__|##|__|
    ## 4 |__|##|__|wr|__|##|__|##|      ## 4 |__|##|__|br|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|      ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|      ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|      ## 7 |##|__|##|__|##|__|##|__|

    # With 4+ dragon buff stacks, ALL ally pieces (including non-pawns) should be ignored.
    for side, dragon_buff_stacks, ally_piece_type in itertools.product(
        ["white", "black"], [4, 5], ["pawn", "knight", "bishop", "rook", "queen"]
    ):
        curr_game_state = copy.deepcopy(empty_game)
        curr_game_state["board_state"][3][3] = [
            {"type": f"{side}_knight", "dragon_buff": dragon_buff_stacks}
        ]
        curr_game_state["board_state"][2][3] = [{"type": f"{side}_{ally_piece_type}"}]
        curr_game_state["board_state"][3][4] = [{"type": f"{side}_{ally_piece_type}"}]
        curr_game_state["board_state"][4][3] = [{"type": f"{side}_{ally_piece_type}"}]
        curr_game_state["board_state"][3][2] = [{"type": f"{side}_{ally_piece_type}"}]

        prev_game_state = copy.deepcopy(curr_game_state)

        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, prev_game_state, [3, 3]
        )
        expected_destinations = [
            [1, 2],
            [1, 4],
            [2, 1],
            [2, 5],
            [4, 1],
            [4, 5],
            [5, 2],
            [5, 4],
        ]
        assert sorted(possible_moves_and_captures["possible_moves"]) == sorted(
            expected_destinations
        )
        assert len(possible_moves_and_captures["possible_captures"]) == 0


def test_knight_with_four_or_more_dragon_buff_stacks_does_not_ignore_unit_collision_with_enemy_pieces():
    ##    0  1  2  3  4  5  6  7        ##    0  1  2  3  4  5  6  7
    ## 0 |__|##|__|##|__|##|__|##|      ## 0 |__|##|__|##|__|##|__|##|
    ## 1 |##|__|##|__|##|__|##|__|      ## 1 |##|__|##|__|##|__|##|__|
    ## 2 |__|##|__|br|__|##|__|##|      ## 2 |__|##|__|wr|__|##|__|##|
    ## 3 |##|__|br|wk|br|__|##|__|      ## 3 |##|__|wr|bk|wr|__|##|__|
    ## 4 |__|##|__|br|__|##|__|##|      ## 4 |__|##|__|wr|__|##|__|##|
    ## 5 |##|__|##|__|##|__|##|__|      ## 5 |##|__|##|__|##|__|##|__|
    ## 6 |__|##|__|##|__|##|__|##|      ## 6 |__|##|__|##|__|##|__|##|
    ## 7 |##|__|##|__|##|__|##|__|      ## 7 |##|__|##|__|##|__|##|__|

    # With 4+ dragon buff stacks, enemy pieces should still block the knight.
    for side, dragon_buff_stacks, enemy_piece_type in itertools.product(
        ["white", "black"], [4, 5], ["pawn", "knight", "bishop", "rook", "queen"]
    ):
        opposite_side = "white" if side == "black" else "black"
        curr_game_state = copy.deepcopy(empty_game)
        curr_game_state["board_state"][3][3] = [
            {"type": f"{side}_knight", "dragon_buff": dragon_buff_stacks}
        ]
        curr_game_state["board_state"][2][3] = [
            {"type": f"{opposite_side}_{enemy_piece_type}"}
        ]
        curr_game_state["board_state"][3][4] = [
            {"type": f"{opposite_side}_{enemy_piece_type}"}
        ]
        curr_game_state["board_state"][4][3] = [
            {"type": f"{opposite_side}_{enemy_piece_type}"}
        ]
        curr_game_state["board_state"][3][2] = [
            {"type": f"{opposite_side}_{enemy_piece_type}"}
        ]

        prev_game_state = copy.deepcopy(curr_game_state)

        possible_moves_and_captures = moves.get_moves_for_knight(
            curr_game_state, prev_game_state, [3, 3]
        )
        assert len(possible_moves_and_captures["possible_moves"]) == 0
        assert len(possible_moves_and_captures["possible_captures"]) == 0
