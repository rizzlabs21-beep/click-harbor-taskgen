"""Validate generated task packages: Harbor structure/schema, and an oracle run of the real scripts.

The oracle run executes the package's own tests/test.sh and solution/solve.sh on a fresh
export of the baseline with the bug patch applied, the same steps the Dockerfile performs.
Docker itself is not used here; `harbor run -a oracle` is the container-level check.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from . import config
from .upstream import export_tree, fetch_baseline

REQUIRED = ["instruction.md", "task.toml", "environment/Dockerfile", "environment/bug.patch",
            "solution/solve.sh", "solution/fix.patch", "tests/test.sh", "tests/grade.py",
            "tests/expected.json", "tests/pytest.ini", "tests/click_tests"]


def check_structure(task: Path) -> list[str]:
    errors = [f"missing {r}" for r in REQUIRED if not (task / r).exists()]
    for sh in ("tests/test.sh", "solution/solve.sh"):
        p = task / sh
        if p.exists() and not os.access(p, os.X_OK):
            errors.append(f"{sh} is not executable")
    if errors:
        return errors
    cfg = tomllib.loads((task / "task.toml").read_text())
    if cfg.get("schema_version") != config.TASK_SCHEMA_VERSION:
        errors.append(f"schema_version is {cfg.get('schema_version')!r}")
    if cfg.get("metadata", {}).get("baseline_commit") != config.BASELINE_COMMIT:
        errors.append("task.toml does not record the baseline commit")
    if config.BASELINE_COMMIT not in (task / "environment/Dockerfile").read_text():
        errors.append("Dockerfile does not pin the baseline commit")
    if "/logs/verifier" not in (task / "tests/test.sh").read_text():
        errors.append("test.sh does not write to /logs/verifier")
    exp = json.loads((task / "tests/expected.json").read_text())
    if not exp.get("fail_to_pass"):
        errors.append("no fail-to-pass tests")
    instr = (task / "instruction.md").read_text()
    for line in (task / "environment/bug.patch").read_text().splitlines():
        if line.startswith(("+", "-")) and not line.startswith(("+++", "---")) and len(line[1:].strip()) > 8 and line[1:].strip() in instr:
            errors.append("instruction leaks the changed source line")
    return errors


def check_harbor(task: Path) -> list[str]:
    """Load the package with Harbor's own models (requires harbor installed)."""
    try:
        from harbor.models.task.config import TaskConfig
        from harbor.models.task.task import Task
    except ImportError:
        return ["harbor is not installed; cannot validate with Harbor's models"]
    errors = []
    try:
        TaskConfig.model_validate(tomllib.loads((task / "task.toml").read_text()))
    except Exception as e:  # pydantic ValidationError
        errors.append(f"task.toml rejected by Harbor TaskConfig: {e}")
    try:
        if not Task.is_valid_dir(task):
            errors.append("Harbor Task.is_valid_dir returned False")
        Task(task)
    except Exception as e:
        errors.append(f"Harbor could not load the task: {e}")
    return errors


def harbor_lint(tasks: list[Path]) -> tuple[bool, list[dict]]:
    exe = shutil.which("harbor") or str(Path(sys.executable).with_name("harbor"))
    r = subprocess.run([exe, "lint", "--json", *map(str, tasks)], capture_output=True, text=True)
    try:
        findings = json.loads(r.stdout or "[]")
    except json.JSONDecodeError:
        return False, [{"error": (r.stderr or r.stdout)[-500:]}]
    return r.returncode == 0, findings


def _sh(script: Path, env: dict, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(script)], env={**os.environ, **env}, cwd=cwd, capture_output=True, text=True, timeout=900)


def _reward(logs: Path) -> str:
    p = logs / "reward.txt"
    return p.read_text().strip() if p.exists() else "missing"


def _image_tree(repo: Path, task: Path, dest: Path) -> Path:
    """Same steps as environment/Dockerfile: baseline export + bug.patch."""
    app = export_tree(repo, dest)
    r = subprocess.run(["git", "apply", str(task / "environment/bug.patch")], cwd=app, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"bug.patch does not apply: {r.stderr.strip()}")
    return app


def _grade(task: Path, repo: Path, agent_app: Path, tmp: Path, tag: str) -> str:
    """Emulate Harbor's separate verifier: fresh image tree + the agent's /app/src as an artifact."""
    verifier_app = _image_tree(repo, task, tmp / f"verifier-{tag}")
    submitted = tmp / f"artifacts-{tag}" / "app" / "src"
    if (agent_app / "src").exists():
        shutil.copytree(agent_app / "src", submitted)
    logs = tmp / f"logs-{tag}"
    _sh(task / "tests/test.sh", {"APP_DIR": str(verifier_app), "TESTS_DIR": str(task / "tests"), "LOG_DIR": str(logs),
                                 "SUBMITTED_SRC": str(submitted), "PYTHON": sys.executable}, verifier_app)
    return _reward(logs)


def oracle(task: Path, repo: Path) -> dict:
    """Bugged state must score 0 even if the agent deletes the failing tests; applying solve.sh must score 1."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        try:
            agent = _image_tree(repo, task, tmp / "agent")
        except RuntimeError as e:
            return {"ok": False, "error": str(e)}
        shutil.rmtree(agent / "tests")  # a tampering agent: must not help
        before = _grade(task, repo, agent, tmp, "bug")

        s = _sh(task / "solution/solve.sh", {"APP_DIR": str(agent), "SOLUTION_DIR": str(task / "solution")}, agent)
        if s.returncode:
            return {"ok": False, "reward_with_bug": before, "error": f"solve.sh failed: {s.stderr.strip()[-300:]}"}
        after = _grade(task, repo, agent, tmp, "fixed")
        logs1 = tmp / "logs-fixed"
        grading = json.loads((logs1 / "grading.json").read_text()) if (logs1 / "grading.json").exists() else None
        return {"ok": before == "0" and after == "1", "reward_with_bug": before, "reward_after_solution": after, "grading": grading}


def verify_all(tasks_dir: Path, cache_dir: Path = Path(".cache"), run_oracle: bool = True, log=print) -> dict:
    tasks_dir, cache_dir = tasks_dir.resolve(), cache_dir.resolve()
    tasks = sorted(p for p in tasks_dir.iterdir() if (p / "task.toml").exists())
    if not tasks:
        raise SystemExit(f"no task packages found in {tasks_dir}")
    repo = fetch_baseline(cache_dir) if run_oracle else None
    report = {"tasks": {}, "lint": None}
    lint_ok, findings = harbor_lint(tasks)
    report["lint"] = {"ok": lint_ok, "findings": findings}
    log(f"harbor lint: {'passed' if lint_ok else 'FAILED'} ({len(findings)} findings)")
    for t in tasks:
        errs = check_structure(t) + check_harbor(t)
        entry = {"structure_errors": errs}
        if run_oracle and not errs:
            entry["oracle"] = oracle(t, repo)
        entry["ok"] = not errs and (not run_oracle or entry["oracle"]["ok"])
        report["tasks"][t.name] = entry
        o = entry.get("oracle", {})
        log(f"{'PASS' if entry['ok'] else 'FAIL'} {t.name}" + (f"  reward with bug={o.get('reward_with_bug')} after solution={o.get('reward_after_solution')}" if o else "") + (f"  {errs}" if errs else "") + (f"  {o.get('error')}" if o.get("error") else ""))
    report["ok"] = lint_ok and all(e["ok"] for e in report["tasks"].values())
    return report
