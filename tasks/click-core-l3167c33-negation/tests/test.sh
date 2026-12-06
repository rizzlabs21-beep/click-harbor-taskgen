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
PYTHONPATH="$APP_DIR/src" "$PYTHON" -m pytest -c "$TESTS_DIR/pytest.ini" --rootdir "$APP_DIR" \
  -p no:cacheprovider -q --junitxml="$LOG_DIR/junit.xml" tests > "$LOG_DIR/pytest.log" 2>&1
echo "pytest exit code: $?" >> "$LOG_DIR/pytest.log"

"$PYTHON" "$TESTS_DIR/grade.py" "$LOG_DIR/junit.xml" "$TESTS_DIR/expected.json" "$APP_DIR" "$LOG_DIR"
