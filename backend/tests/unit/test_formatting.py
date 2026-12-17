"""Enforce Black formatting across the backend."""

import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[2]


def test_backend_is_formatted_with_black():
    pytest.importorskip("black")
    result = subprocess.run(
        [sys.executable, "-m", "black", "--check", "--quiet", str(BACKEND_DIR)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        "Run `black backend` from the project root.\n" + result.stderr
    )
