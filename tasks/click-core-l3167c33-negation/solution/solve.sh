#!/bin/bash
# Reference solution (used by Harbor's oracle agent): reverts the injected regression.
set -euo pipefail
APP_DIR="${APP_DIR:-/app}"
SOLUTION_DIR="${SOLUTION_DIR:-/solution}"
cd "$APP_DIR"
git apply --verbose "$SOLUTION_DIR/fix.patch"
