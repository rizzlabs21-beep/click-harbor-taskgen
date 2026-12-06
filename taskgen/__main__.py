"""CLI: python -m taskgen generate|verify"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .pipeline import PipelineError, generate
from .upstream import BaselineError
from .verify import verify_all


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="taskgen", description="Generate Harbor tasks from pallets/click at a pinned baseline.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="generate and validate task packages")
    g.add_argument("--out", type=Path, default=Path("tasks"))
    g.add_argument("--count", type=int, default=10)
    g.add_argument("--seed", type=int, default=0)
    g.add_argument("--max-candidates", type=int, default=200)
    g.add_argument("--cache", type=Path, default=Path(".cache"))
    v = sub.add_parser("verify", help="check packages with Harbor and run the oracle")
    v.add_argument("tasks", type=Path, nargs="?", default=Path("tasks"))
    v.add_argument("--cache", type=Path, default=Path(".cache"))
    v.add_argument("--no-oracle", action="store_true", help="skip running test.sh/solve.sh")
    v.add_argument("--report", type=Path, default=None)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "generate":
            if a.count < 1 or a.max_candidates < 1:
                ap.error("--count and --max-candidates must be at least 1")
            m = generate(a.out, a.count, a.seed, a.cache, a.max_candidates)
            print(f"Generated {len(m['tasks'])} task(s) in {a.out} ({m['seconds']}s). Verdicts: {m['verdicts']}")
            return 0 if m["tasks"] else 1
        rep = verify_all(a.tasks, a.cache, run_oracle=not a.no_oracle)
        if a.report:
            a.report.write_text(json.dumps(rep, indent=2))
        print("All packages valid." if rep["ok"] else "Some packages failed verification.")
        return 0 if rep["ok"] else 1
    except (BaselineError, PipelineError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
