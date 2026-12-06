import ast
import subprocess
from pathlib import Path

from taskgen.mutations import candidates, unified_patch

SRC = '''\
def f(a, b, flag=True):
    """Docstring with == and and or True."""
    # comment: a < b
    if a < b and not flag:
        return True
    x = [a, 0]
    return a == "x < y"


VALUE = 1 if True else 2
'''


def _write(tmp_path):
    p = tmp_path / "pkg" / "m.py"
    p.parent.mkdir()
    p.write_text(SRC)
    return "pkg/m.py"


def test_only_code_tokens_are_mutated(tmp_path):
    rel = _write(tmp_path)
    ms = candidates(tmp_path, rel)
    ops = {(m.old, m.new) for m in ms}
    assert ("<", "<=") in ops and ("and", "or") in ops and ("True", "False") in ops and ("==", "!=") in ops
    assert ("not ", "") in ops and ("0", "1") in ops
    # docstring (line 2), comment (line 3), keyword default (line 1), module level (line 10) untouched
    assert {m.line for m in ms} <= {4, 5, 6, 7}
    assert all(m.function == "f" for m in ms)


def test_every_candidate_parses_and_changes_one_span(tmp_path):
    rel = _write(tmp_path)
    for m in candidates(tmp_path, rel):
        out = m.apply(SRC)
        ast.parse(out)
        changed = [i for i, (a, b) in enumerate(zip(SRC.splitlines(), out.splitlines())) if a != b]
        assert changed == [m.line - 1]


def test_apply_rejects_stale_source(tmp_path):
    rel = _write(tmp_path)
    m = candidates(tmp_path, rel)[0]
    lines = SRC.splitlines(keepends=True)
    lines[m.line - 1] = "    pass\n"
    import pytest
    with pytest.raises(ValueError, match="expected"):
        m.apply("".join(lines))


def test_patches_round_trip_with_git_apply(tmp_path):
    rel = _write(tmp_path)
    m = candidates(tmp_path, rel)[0]
    bug, fix = unified_patch(tmp_path, m), unified_patch(tmp_path, m, reverse=True)
    (tmp_path / "bug.patch").write_text(bug)
    (tmp_path / "fix.patch").write_text(fix)
    subprocess.run(["git", "apply", "bug.patch"], cwd=tmp_path, check=True)
    assert (tmp_path / rel).read_text() == m.apply(SRC)
    subprocess.run(["git", "apply", "fix.patch"], cwd=tmp_path, check=True)
    assert (tmp_path / rel).read_text() == SRC
