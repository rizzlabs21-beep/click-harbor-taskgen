"""Write one Harbor v0.25 task package (schema 1.4) for an accepted mutation."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from . import config
from .mutations import Mutation, OPERATOR_NAMES, unified_patch

DOCKERFILE = """\
FROM {image}

# bash and git are needed by Harbor and by the reference solution.
RUN apt-get update && apt-get install -y --no-install-recommends bash git ca-certificates \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Designated upstream at the verified baseline commit ({tag}).
RUN git init -q . \\
    && git remote add origin {url} \\
    && git fetch -q --depth 1 origin {commit} \\
    && git checkout -q FETCH_HEAD \\
    && test "$(git rev-parse HEAD)" = "{commit}" \\
    && rm -rf .git

# Introduce the regression, then hide history so the change cannot be diffed.
COPY bug.patch /tmp/bug.patch
RUN git apply /tmp/bug.patch && rm /tmp/bug.patch \\
    && pip install --no-cache-dir -e . "pytest=={pytest}" \\
    && git init -q . && git add -A \\
    && git -c user.name=taskgen -c user.email=taskgen@localhost commit -q -m "Click {tag} snapshot"
"""

TEST_SH = """\
#!/bin/bash
# Harbor verifier (separate mode). Runs in a fresh copy of the task image. Only the
# agent's library source is brought over (task.toml: artifacts = ["/app/src"]), so
# edits to tests, pytest config or installed packages cannot affect the grade.
# Writes 1 to reward.txt only if every target test passes with no regressions.
set -uo pipefail
APP_DIR="${APP_DIR:-/app}"
TESTS_DIR="${TESTS_DIR:-/tests}"
LOG_DIR="${LOG_DIR:-/logs/verifier}"
SUBMITTED_SRC="${SUBMITTED_SRC:-/logs/artifacts/app/src}"
PYTHON="${PYTHON:-python}"

mkdir -p "$LOG_DIR"
echo 0 > "$LOG_DIR/reward.txt"   # any crash below still scores 0

if [ ! -f "$SUBMITTED_SRC/click/__init__.py" ]; then
  echo "No submitted source found at $SUBMITTED_SRC" | tee "$LOG_DIR/pytest.log"
  exit 0
fi
rm -rf "$APP_DIR/src"
cp -r "$SUBMITTED_SRC" "$APP_DIR/src"

# Edits to the test suite never count: put the baseline tests back.
rm -rf "$APP_DIR/tests"
cp -r "$TESTS_DIR/click_tests" "$APP_DIR/tests"
find "$APP_DIR" -name conftest.py -not -path "$APP_DIR/tests/*" -delete

cd "$APP_DIR"
PYTHONPATH="$APP_DIR/src" "$PYTHON" -m pytest -c "$TESTS_DIR/pytest.ini" --rootdir "$APP_DIR" \\
  -p no:cacheprovider -q --junitxml="$LOG_DIR/junit.xml" tests > "$LOG_DIR/pytest.log" 2>&1
echo "pytest exit code: $?" >> "$LOG_DIR/pytest.log"

"$PYTHON" "$TESTS_DIR/grade.py" "$LOG_DIR/junit.xml" "$TESTS_DIR/expected.json" "$APP_DIR" "$LOG_DIR"
"""

GRADE_PY = '''\
"""Grade a pytest JUnit report against the expected fail-to-pass / pass-to-pass sets."""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def nodeid(root, classname, name):
    parts = classname.split(".")
    for i in range(len(parts), 0, -1):
        path = Path(*parts[:i]).with_suffix(".py")
        if (root / path).exists():
            return "::".join([path.as_posix(), *parts[i:], name])
    return classname + "::" + name


def main(junit, expected, app, logdir):
    logdir = Path(logdir)
    exp = json.loads(Path(expected).read_text())
    passed = set()
    if Path(junit).exists():
        for tc in ET.parse(junit).getroot().iter("testcase"):
            if not any(c.tag in ("failure", "error", "skipped") for c in tc):
                passed.add(nodeid(Path(app), tc.get("classname", ""), tc.get("name", "")))
    f2p = [t for t in exp["fail_to_pass"] if t not in passed]
    p2p = [t for t in exp["pass_to_pass"] if t not in passed]
    ok = not f2p and not p2p
    (logdir / "grading.json").write_text(json.dumps({
        "resolved": ok,
        "fail_to_pass": {"total": len(exp["fail_to_pass"]), "still_failing": f2p},
        "pass_to_pass": {"total": len(exp["pass_to_pass"]), "regressed": p2p[:50], "regressed_count": len(p2p)},
    }, indent=2))
    (logdir / "reward.txt").write_text("1\\n" if ok else "0\\n")
    print(f"resolved={ok} fail_to_pass_remaining={len(f2p)} pass_to_pass_regressions={len(p2p)}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
'''

SOLVE_SH = """\
#!/bin/bash
# Reference solution (used by Harbor's oracle agent): reverts the injected regression.
set -euo pipefail
APP_DIR="${APP_DIR:-/app}"
SOLUTION_DIR="${SOLUTION_DIR:-/solution}"
cd "$APP_DIR"
git apply --verbose "$SOLUTION_DIR/fix.patch"
"""


def difficulty_for(n_failing: int) -> str:
    return "easy" if n_failing >= 8 else "medium" if n_failing >= 3 else "hard"


def instruction(fail_to_pass: list[str], messages: dict[str, str], shown: int = 10) -> str:
    lines = [
        "# Fix a regression in Click",
        "",
        f"`/app` contains the [Click](https://github.com/pallets/click) command-line library for Python "
        f"(release {config.BASELINE_TAG}). A recent change to the library source introduced a bug, and these tests "
        "from Click's own test suite now fail:",
        "",
    ]
    for t in fail_to_pass[:shown]:
        lines.append(f"- `{t}`")
        if messages.get(t):
            lines.append(f"  - Error: `{messages[t].replace('`', chr(39))}`")
    if len(fail_to_pass) > shown:
        lines.append(f"- …and {len(fail_to_pass) - shown} more test(s) with the same root cause.")
    lines += [
        "",
        "Find and fix the bug in the library source under `/app/src/click/`.",
        "",
        "Requirements:",
        "",
        "- Make the failing tests pass without breaking any other test in the suite.",
        "- Fix the library itself. Do not change, add or delete files under `/app/tests/`; the original tests are restored before grading.",
        "- Keep the fix minimal and in the spirit of the existing code.",
        "",
        "Run the tests with: `cd /app && python -m pytest tests -q`",
        "",
    ]
    return "\n".join(lines)


def task_toml(name: str, m: Mutation, n_failing: int, n_files: int) -> str:
    diff = difficulty_for(n_failing)
    return f'''schema_version = "{config.TASK_SCHEMA_VERSION}"
# The agent's edited library source is collected and graded in a separate verifier container.
artifacts = ["/app/src"]

[task]
name = "{name}"
version = "1.0.0"
description = "Fix a regression injected into {config.UPSTREAM_NAME} {config.BASELINE_TAG}; {n_failing} upstream test(s) fail."
authors = []
keywords = ["click", "python", "bug-fix", "regression"]

[metadata]
difficulty = "{diff}"
difficulty_explanation = "Heuristic from how many upstream tests detect the bug ({n_failing} test(s) in {n_files} file(s)); fewer failing tests means less signal for locating it."
category = "software_engineering"
tags = ["click", "python", "debugging", "{m.operator}"]
upstream_repo = "{config.UPSTREAM_URL}"
baseline_commit = "{config.BASELINE_COMMIT}"
baseline_tag = "{config.BASELINE_TAG}"
generator = "click-harbor-taskgen"

[verifier]
timeout_sec = 900.0
environment_mode = "separate"

[agent]
timeout_sec = 1800.0

[environment]
network_mode = "public"
build_timeout_sec = 900.0
os = "linux"
cpus = 1
memory_mb = 2048
storage_mb = 4096
'''


def write_task(out_root: Path, work: Path, ini: Path, m: Mutation, fail_to_pass: list[str], pass_to_pass: list[str],
               messages: dict[str, str]) -> Path:
    slug = m.id.lower().replace("_", "-")
    name = f"{config.TASK_ORG}/click-{slug}"
    d = out_root / f"click-{slug}"
    if d.exists():
        shutil.rmtree(d)
    (d / "environment").mkdir(parents=True)
    (d / "solution").mkdir()
    (d / "tests").mkdir()

    (d / "instruction.md").write_text(instruction(fail_to_pass, messages))
    n_files = len({t.split("::")[0] for t in fail_to_pass})
    (d / "task.toml").write_text(task_toml(name, m, len(fail_to_pass), n_files))
    (d / "environment" / "Dockerfile").write_text(DOCKERFILE.format(image=config.BASE_IMAGE, url=config.UPSTREAM_URL, commit=config.BASELINE_COMMIT, tag=config.BASELINE_TAG, pytest=config.PYTEST_VERSION))
    (d / "environment" / "bug.patch").write_text(unified_patch(work, m))
    (d / "solution" / "fix.patch").write_text(unified_patch(work, m, reverse=True))
    (d / "solution" / "solve.sh").write_text(SOLVE_SH)
    (d / "tests" / "test.sh").write_text(TEST_SH)
    (d / "tests" / "grade.py").write_text(GRADE_PY)
    shutil.copy(ini, d / "tests" / "pytest.ini")
    shutil.copytree(work / "tests", d / "tests" / "click_tests", ignore=shutil.ignore_patterns("__pycache__"))
    (d / "tests" / "expected.json").write_text(json.dumps({"fail_to_pass": fail_to_pass, "pass_to_pass": pass_to_pass}, indent=1))
    (d / "README.md").write_text(
        f"# {name}\n\nGenerated by click-harbor-taskgen from {config.UPSTREAM_NAME} at `{config.BASELINE_COMMIT}` ({config.BASELINE_TAG}).\n\n"
        f"- Injected change: {OPERATOR_NAMES[m.operator].lower()} in `{m.function}` (`{m.file}` line {m.line}). Not shown to the agent.\n"
        f"- Fail-to-pass tests: {len(fail_to_pass)}; pass-to-pass tests: {len(pass_to_pass)}.\n")
    (d / ".gitignore").write_text("__pycache__/\n*.pyc\n")
    for sh in (d / "solution" / "solve.sh", d / "tests" / "test.sh"):
        os.chmod(sh, 0o755)
    return d
