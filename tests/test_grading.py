"""The verifier's grade.py: reward 1 only for a full fix with no regressions."""
import json
import subprocess
import sys
from pathlib import Path

from taskgen.package import GRADE_PY


def _junit(cases):
    rows = []
    for name, status in cases:
        inner = {"failed": '<failure message="boom"/>', "error": '<error message="err"/>', "skipped": "<skipped/>"}.get(status, "")
        rows.append(f'<testcase classname="tests.test_a" name="{name}">{inner}</testcase>')
    return f'<testsuites><testsuite>{"".join(rows)}</testsuite></testsuites>'


def _grade(tmp_path, cases, f2p, p2p, write_junit=True):
    (tmp_path / "tests").mkdir(exist_ok=True)
    (tmp_path / "tests" / "test_a.py").write_text("")
    (tmp_path / "grade.py").write_text(GRADE_PY)
    (tmp_path / "expected.json").write_text(json.dumps({"fail_to_pass": f2p, "pass_to_pass": p2p}))
    if write_junit:
        (tmp_path / "junit.xml").write_text(_junit(cases))
    subprocess.run([sys.executable, "grade.py", "junit.xml", "expected.json", str(tmp_path), str(tmp_path)], cwd=tmp_path, check=True, capture_output=True)
    return (tmp_path / "reward.txt").read_text().strip(), json.loads((tmp_path / "grading.json").read_text())


T = "tests/test_a.py::"


def test_full_fix_scores_one(tmp_path):
    r, g = _grade(tmp_path, [("t1", "passed"), ("t2", "passed")], [T + "t1"], [T + "t2"])
    assert r == "1" and g["resolved"]


def test_unfixed_bug_scores_zero(tmp_path):
    r, g = _grade(tmp_path, [("t1", "failed"), ("t2", "passed")], [T + "t1"], [T + "t2"])
    assert r == "0" and g["fail_to_pass"]["still_failing"] == [T + "t1"]


def test_regression_scores_zero(tmp_path):
    r, g = _grade(tmp_path, [("t1", "passed"), ("t2", "error")], [T + "t1"], [T + "t2"])
    assert r == "0" and g["pass_to_pass"]["regressed_count"] == 1


def test_skipped_or_missing_target_scores_zero(tmp_path):
    r, _ = _grade(tmp_path, [("t1", "skipped"), ("t2", "passed")], [T + "t1"], [T + "t2"])
    assert r == "0"
    r, _ = _grade(tmp_path, [("t2", "passed")], [T + "t1"], [T + "t2"])
    assert r == "0"


def test_missing_report_scores_zero(tmp_path):
    r, _ = _grade(tmp_path, [], [T + "t1"], [], write_junit=False)
    assert r == "0"
