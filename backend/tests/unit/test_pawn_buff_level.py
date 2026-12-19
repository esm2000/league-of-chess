"""Unit tests for turning a capture point advantage into a pawn buff level."""

import pytest

from src.utils.game_scoring import get_pawn_buff_level


@pytest.mark.parametrize(
    "advantage, expected_level",
    [
        (0, 0),
        (1, 0),
        (1.98, 0),
        (2, 1),
        (2.83, 1),
        (3, 2),
        (4.25, 2),
    ],
)
def test_pawn_buff_level_follows_the_advantage_thresholds(advantage, expected_level):
    assert get_pawn_buff_level(advantage) == expected_level
