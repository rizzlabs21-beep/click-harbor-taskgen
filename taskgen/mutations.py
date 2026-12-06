"""Deterministic, token-level source mutations.

Each mutation replaces one exact token span in a library source file, so the
resulting patch is a one-line, reviewable change. String literals, comments and
docstrings are never touched because only OP / NAME / NUMBER tokens are mutated.
"""
from __future__ import annotations

import ast
import difflib
import io
import tokenize
from dataclasses import dataclass, asdict
from pathlib import Path

COMPARE_SWAPS = {"<": "<=", "<=": "<", ">": ">=", ">=": ">", "==": "!=", "!=": "=="}
BOOL_OPS = {"and": "or", "or": "and"}
CONSTS = {"True": "False", "False": "True"}
NUMBERS = {"0": "1", "1": "0", "2": "1"}

OPERATOR_NAMES = {
    "compare": "Comparison operator changed",
    "boolop": "Boolean operator swapped",
    "constant": "Boolean constant flipped",
    "number": "Integer constant changed",
    "negation": "Negation removed",
}


@dataclass(frozen=True)
class Mutation:
    file: str          # repo-relative path, e.g. src/click/core.py
    line: int          # 1-based
    col: int           # 0-based start column of the replaced span
    end_col: int       # 0-based end column (exclusive)
    old: str
    new: str
    operator: str
    function: str      # enclosing def (qualified), or "<module>"

    @property
    def id(self) -> str:
        stem = Path(self.file).stem.lstrip("_")
        return f"{stem}-L{self.line}c{self.col}-{self.operator}"

    def to_dict(self) -> dict:
        return asdict(self) | {"id": self.id}

    def apply(self, source: str) -> str:
        lines = source.splitlines(keepends=True)
        ln = lines[self.line - 1]
        if ln[self.col:self.end_col] != self.old:
            raise ValueError(f"{self.id}: expected {self.old!r} at {self.line}:{self.col}, found {ln[self.col:self.end_col]!r}")
        lines[self.line - 1] = ln[: self.col] + self.new + ln[self.end_col:]
        return "".join(lines)


def _function_map(source: str) -> list[tuple[int, int, str]]:
    """(start, end, qualified name) for every function, innermost resolved by smallest span."""
    out: list[tuple[int, int, str]] = []

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = f"{prefix}{child.name}"
                if not isinstance(child, ast.ClassDef):
                    out.append((child.lineno, child.end_lineno or child.lineno, name))
                visit(child, name + ".")
            else:
                visit(child, prefix)

    visit(ast.parse(source), "")
    return out


def _enclosing(fmap: list[tuple[int, int, str]], line: int) -> str:
    best = None
    for s, e, n in fmap:
        if s <= line <= e and (best is None or e - s < best[1] - best[0]):
            best = (s, e, n)
    return best[2] if best else "<module>"


def _annotation_lines(source: str) -> set[int]:
    """Lines that are part of type annotations / TYPE_CHECKING blocks; mutating them does not change behaviour."""
    lines: set[int] = set()
    for node in ast.walk(ast.parse(source)):
        anns = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            anns = [a.annotation for a in [*node.args.args, *node.args.kwonlyargs, *node.args.posonlyargs] if a.annotation]
            if node.returns:
                anns.append(node.returns)
        elif isinstance(node, ast.AnnAssign):
            anns = [node.annotation]
        elif isinstance(node, ast.If) and "TYPE_CHECKING" in ast.unparse(node.test):
            lines.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
        for a in anns:
            lines.update(range(a.lineno, (a.end_lineno or a.lineno) + 1))
    return lines


def candidates(root: Path, rel: str) -> list[Mutation]:
    """All mutation candidates in one file, in source order."""
    source = (root / rel).read_text(encoding="utf-8")
    fmap = _function_map(source)
    skip = _annotation_lines(source)
    toks = [t for t in tokenize.generate_tokens(io.StringIO(source).readline)
            if t.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT)]
    depth, depths = 0, []
    for t in toks:
        depths.append(depth)
        if t.type == tokenize.OP and t.string in "([{":
            depth += 1
        elif t.type == tokenize.OP and t.string in ")]}":
            depth -= 1
    out: list[Mutation] = []
    for k, t in enumerate(toks):
        (line, col), (eline, ecol) = t.start, t.end
        if line != eline or line in skip:
            continue
        fn = _enclosing(fmap, line)
        if fn == "<module>":
            continue  # module-level constants tend to break imports wholesale, not focused bugs
        prev = toks[k - 1].string if k else ""
        nxt = toks[k + 1] if k + 1 < len(toks) else None
        mk = lambda new, op, c=col, e=ecol, old=t.string: out.append(Mutation(rel, line, c, e, old, new, op, fn))
        if t.type == tokenize.OP and t.string in COMPARE_SWAPS:
            mk(COMPARE_SWAPS[t.string], "compare")
        elif t.type == tokenize.NAME and t.string in BOOL_OPS:
            mk(BOOL_OPS[t.string], "boolop")
        elif t.type == tokenize.NAME and t.string in CONSTS and (
                prev in ("return", "is", "==", "!=", "else", "if", "and", "or", "not") or (prev == "=" and depths[k] == 0)):
            # `return True`, `x = False`, comparisons; keyword defaults like `flag=True` are left alone
            mk(CONSTS[t.string], "constant")
        elif t.type == tokenize.NUMBER and t.string in NUMBERS and prev in ("[", "+", "-", "(", ",", "==", "<", ">", "<=", ">=", "return"):
            mk(NUMBERS[t.string], "number")
        elif (t.type == tokenize.NAME and t.string == "not" and prev not in ("is",) and nxt is not None
              and nxt.string != "in" and nxt.start[0] == line):
            # delete "not " up to the next token
            mk("", "negation", col, nxt.start[1], source.splitlines()[line - 1][col:nxt.start[1]])
    # Every candidate must still parse; otherwise it is a syntax error, not a bug.
    valid = []
    for m in out:
        try:
            ast.parse(m.apply(source))
            valid.append(m)
        except (SyntaxError, ValueError):
            pass
    return valid


def all_candidates(root: Path, files: list[str]) -> list[Mutation]:
    return [m for f in files for m in candidates(root, f)]


def unified_patch(root: Path, m: Mutation, reverse: bool = False) -> str:
    """git-apply compatible one-file diff for the mutation (or its reversal)."""
    before = (root / m.file).read_text(encoding="utf-8")
    after = m.apply(before)
    a, b = (after, before) if reverse else (before, after)
    diff = difflib.unified_diff(a.splitlines(keepends=True), b.splitlines(keepends=True), f"a/{m.file}", f"b/{m.file}", n=3)
    text = "".join(diff)
    return f"diff --git a/{m.file} b/{m.file}\n{text}"
