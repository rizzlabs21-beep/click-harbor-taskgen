"""Check a `harbor run` jobs directory: every trial must have produced the expected reward.

Usage: python scripts/check_harbor_run.py <jobs_dir> <expected_reward> <expected_trial_count>
Used in CI: oracle agent must score 1 on every task, nop agent (does nothing) must score 0.
"""
import json
import sys
from pathlib import Path


def main(jobs_dir: str, expected: str, count: str) -> int:
    want, n = float(expected), int(count)
    trials = []
    for p in Path(jobs_dir).rglob("result.json"):
        data = json.loads(p.read_text())
        if "verifier_result" not in data and "agent_result" not in data:
            continue  # job-level summary, not a trial
        rewards = (data.get("verifier_result") or {}).get("rewards") or {}
        trials.append((data.get("task_name") or p.parent.name, rewards.get("reward"), data.get("exception_info")))
    bad = [t for t in trials if t[1] is None or float(t[1]) != want]
    for name, reward, exc in sorted(trials, key=lambda t: str(t[0])):
        print(f"{'ok ' if (name, reward, exc) not in bad else 'BAD'} {name}: reward={reward}" + (f" exception={exc}" if exc else ""))
    if len(trials) != n:
        print(f"expected {n} trials, found {len(trials)}")
        return 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
