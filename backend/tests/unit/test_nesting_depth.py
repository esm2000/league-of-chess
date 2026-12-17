"""Enforce the nesting limit: no function may be nested more than three levels deep.

The function body is level 1, a block inside it (if / for / while / with / try) is
level 2, and a block inside that is level 3. Anything deeper must be un-nested by
extraction (move the inner block into its own function) or inversion (flip the
condition and return or continue early). elif and else sit at the level of their if.
"""

import ast
from pathlib import Path

MAX_NESTING_DEPTH = 3
BACKEND_DIR = Path(__file__).resolve().parents[2]
# Paths (relative to backend/) that must respect the limit.
CHECKED_PATHS = ["src", "tests", "mocks", "server.py"]

FUNCTION_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)
SCOPE_NODES = FUNCTION_NODES + (ast.ClassDef,)
LOOP_AND_WITH_NODES = (ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith)


def _get_if_bodies(node):
    """Bodies of an if statement, treating an elif chain as branches of the same level."""
    bodies = [node.body]
    orelse = node.orelse
    while len(orelse) == 1 and isinstance(orelse[0], ast.If):
        bodies.append(orelse[0].body)
        orelse = orelse[0].orelse
    if orelse:
        bodies.append(orelse)
    return bodies


def _get_try_bodies(node):
    bodies = [node.body] + [handler.body for handler in node.handlers]
    return bodies + [body for body in (node.orelse, node.finalbody) if body]


def _get_child_bodies(node):
    """Statement lists that sit one level deeper than `node`, or [] if it opens no block."""
    if isinstance(node, SCOPE_NODES):
        return []
    if isinstance(node, ast.If):
        return _get_if_bodies(node)
    if isinstance(node, ast.Try):
        return _get_try_bodies(node)
    if isinstance(node, LOOP_AND_WITH_NODES):
        return [node.body] + ([node.orelse] if getattr(node, "orelse", None) else [])
    return []


def get_nesting_depth(statements, level=1):
    """Return (deepest level, line number where it is reached) for a list of statements."""
    deepest = (level, statements[0].lineno)
    for statement in statements:
        for body in _get_child_bodies(statement):
            deepest = max(deepest, get_nesting_depth(body, level + 1))
    return deepest


def find_violations(path):
    """Return a description of every function in the file that exceeds the limit."""
    violations = []
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if not isinstance(node, FUNCTION_NODES):
            continue
        depth, line = get_nesting_depth(node.body)
        if depth > MAX_NESTING_DEPTH:
            relative_path = path.relative_to(BACKEND_DIR)
            violations.append(
                f"{relative_path}:{node.lineno} {node.name} reaches depth {depth} at line {line}"
            )
    return violations


def _get_python_files():
    files = []
    for checked_path in CHECKED_PATHS:
        path = BACKEND_DIR / checked_path
        files += [path] if path.is_file() else sorted(path.rglob("*.py"))
    return files


def _depth_of_source(source):
    function = ast.parse(source).body[0]
    return get_nesting_depth(function.body)[0]


def test_depth_counts_the_function_body_as_level_one():
    assert _depth_of_source("def f(a, b):\n    return a + b\n") == 1


def test_depth_counts_nested_blocks():
    source = (
        "def f(a, b):\n"
        "    if b > a:\n"
        "        total = 0\n"
        "        for number in range(a, b):\n"
        "            total += number\n"
        "        return total\n"
        "    else:\n"
        "        return 0\n"
    )
    assert _depth_of_source(source) == 3


def test_elif_does_not_add_a_level():
    source = (
        "def f(a):\n"
        "    if a == 1:\n"
        "        return 1\n"
        "    elif a == 2:\n"
        "        return 2\n"
        "    else:\n"
        "        return 3\n"
    )
    assert _depth_of_source(source) == 2


def test_no_function_is_nested_deeper_than_the_limit():
    violations = []
    for path in _get_python_files():
        violations += find_violations(path)
    assert not violations, "Functions nested too deeply:\n" + "\n".join(violations)
