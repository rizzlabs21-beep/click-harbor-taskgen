"""Pinned upstream and pipeline settings. Everything that affects output lives here."""

UPSTREAM_URL = "https://github.com/pallets/click.git"
UPSTREAM_NAME = "pallets/click"
# Verified baseline: the commit the annotated tag 8.5.1 points to (checked at clone time).
BASELINE_TAG = "8.5.1"
BASELINE_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"

HARBOR_VERSION = "0.25.0"
TASK_SCHEMA_VERSION = "1.4"
TASK_ORG = "click-taskgen"

# Image used inside every generated task (agent + verifier share it).
BASE_IMAGE = "python:3.12-slim"
PYTEST_VERSION = "8.4.2"

# Library source files eligible for mutation (relative to repo root).
SOURCE_GLOB = "src/click/*.py"
EXCLUDE_FILES = {"src/click/__init__.py", "src/click/_winconsole.py", "src/click/_compat.py"}

# Quality gates for an accepted task.
MIN_FAILING = 1          # at least one test must catch the bug
MAX_FAILING = 25         # more than this = the bug breaks everything; not a focused task
TEST_TIMEOUT_SEC = 180   # a mutation causing a hang is rejected
MAX_PER_FUNCTION = 1     # diversity: at most one task per enclosing function
