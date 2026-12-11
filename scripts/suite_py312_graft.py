#!/usr/bin/env python3
# //// Neoffice — added file (no upstream equivalent): the two mechanical passes that make upstream's Python 3.14
# //// source load on the fleet's Python 3.12. Run it after every merge of upstream: it is idempotent.
#
#   1. `from __future__ import annotations` on every file that annotates something (PEP 649 makes annotations lazy
#      on 3.14; on 3.12 `"X" | None` raises TypeError and a forward reference raises NameError at definition).
#   2. PEP 758 `except A, B:` (3.14 only) -> `except (A, B):`.
#
# Usage: scripts/suite_py312_graft.py [--check] [root ...]    (default root: suite)
# --check changes nothing and exits 1 when a file still needs either pass.
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

HEADER = (
    "# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes\n"
    '# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.\n'
    "from __future__ import annotations\n"
)
FUTURE = "from __future__ import annotations"
# `except A, B:` / `except A.B, C:` with no `as` (PEP 758 allows it only without `as`).
BARE_EXCEPT = re.compile(
    r"^(?P<indent>\s*)except\s+(?P<names>[A-Za-z_][\w.]*(?:\s*,\s*[A-Za-z_][\w.]*)+)\s*:(?P<rest>.*)$"
)


def annotates(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.AnnAssign):
            return True
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            args = node.args
            every = [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]
            if node.returns or any(a is not None and a.annotation for a in every):
                return True
    return False


def insertion_line(tree: ast.Module, lines: list[str]) -> int:
    """0-based index of the line before which the future import goes: after the docstring and any
    earlier __future__ imports, otherwise before the first statement (leading comments stay above)."""
    body = list(tree.body)
    index = 0
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(getattr(body[0], "value", None), ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        index = body[0].end_lineno  # the line after the docstring
        body = body[1:]
    for node in body:
        if isinstance(node, ast.ImportFrom) and node.module == "__future__":
            index = node.end_lineno
            continue
        index = max(index, 0) if index else node.lineno - 1
        # a comment block hugging the first statement belongs to it: keep it below the header
        while index > 0 and lines[index - 1].lstrip().startswith("#"):
            index -= 1
        break
    return index


def rewrite_except(text: str) -> tuple[str, int]:
    out, count = [], 0
    for line in text.split("\n"):
        match = BARE_EXCEPT.match(line)
        if match:
            line = f"{match['indent']}except ({match['names']}):{match['rest']}"
            count += 1
        out.append(line)
    return "\n".join(out), count


def process(path: Path, check: bool) -> list[str]:
    text = path.read_text(encoding="utf-8")
    problems, changed = [], False
    text2, excepts = rewrite_except(text)
    if excepts:
        problems.append(f"{excepts} PEP 758 except")
        text, changed = text2, True
    try:
        tree = ast.parse(text, feature_version=(3, 12))
    except SyntaxError as error:
        return [*problems, f"SYNTAX {error.msg} (line {error.lineno})"]
    if FUTURE not in text and annotates(tree):
        lines = text.split("\n")
        at = insertion_line(tree, lines)
        block = HEADER.rstrip("\n").split("\n")
        if at and lines[at - 1].strip():
            block = ["", *block]
        if at < len(lines) and lines[at].strip():
            block = [*block, ""]
        lines[at:at] = block
        text, changed = "\n".join(lines), True
        problems.append("future import")
    if changed and not check:
        path.write_text(text, encoding="utf-8")
    return problems


def main(argv: list[str]) -> int:
    check = "--check" in argv
    roots = [Path(a) for a in argv if not a.startswith("--")] or [Path("suite")]
    pending = 0
    for root in roots:
        for path in sorted(root.rglob("*.py")):
            if "public" in path.parts or "node_modules" in path.parts:
                continue
            problems = process(path, check)
            if problems:
                pending += 1
                print(f"{path}: {', '.join(problems)}")
    print(f"{pending} file(s) {'to change' if check else 'changed'}")
    return 1 if (check and pending) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
