"""Run click's own pytest suite against a working tree and collect per-test outcomes."""
from __future__ import annotations

import os
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class TestResult:
    outcomes: dict[str, str] = field(default_factory=dict)   # nodeid -> passed|failed|error|skipped
    messages: dict[str, str] = field(default_factory=dict)   # nodeid -> short failure message
    returncode: int = 0
    timed_out: bool = False
    collection_error: bool = False
    stdout_tail: str = ""

    @property
    def passed(self) -> set[str]:
        return {k for k, v in self.outcomes.items() if v == "passed"}


def write_pytest_ini(repo: Path, dest: Path) -> Path:
    """Freeze the baseline's [tool.pytest.ini_options] into a standalone ini (so graders don't trust /app/pyproject.toml)."""
    opts = tomllib.loads((repo / "pyproject.toml").read_text())["tool"]["pytest"]["ini_options"]
    lines = ["[pytest]"]
    for k, v in opts.items():
        if k == "testpaths":
            continue
        if isinstance(v, list):
            lines.append(f"{k} =")
            lines += [f"    {x}" for x in v]
        else:
            lines.append(f"{k} = {v}")
    dest.write_text("\n".join(lines) + "\n")
    return dest


def _nodeid(root: Path, classname: str, name: str) -> str:
    parts = classname.split(".")
    for i in range(len(parts), 0, -1):
        path = Path(*parts[:i]).with_suffix(".py")
        if (root / path).exists():
            return "::".join([path.as_posix(), *parts[i:], name])
    return f"{classname}::{name}"


def parse_junit(xml_path: Path, root: Path) -> tuple[dict[str, str], dict[str, str]]:
    outcomes, messages = {}, {}
    for tc in ET.parse(xml_path).getroot().iter("testcase"):
        nid = _nodeid(root, tc.get("classname", ""), tc.get("name", ""))
        status = "passed"
        for child in tc:
            if child.tag in ("failure", "error"):
                status = "failed" if child.tag == "failure" else "error"
                messages[nid] = (child.get("message") or "").strip().splitlines()[0][:300] if (child.get("message") or "").strip() else child.tag
            elif child.tag == "skipped":
                status = "skipped"
        outcomes[nid] = status
    return outcomes, messages


def run_suite(work: Path, ini: Path, out_xml: Path, select: list[str] | None = None, timeout: int = 180,
              python: str = sys.executable) -> TestResult:
    """Run pytest in `work` with its src/ first on sys.path. `select` limits to given node ids."""
    env = {**os.environ, "PYTHONPATH": str(work / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    cmd = [python, "-m", "pytest", "-c", str(ini), "--rootdir", str(work), "-p", "no:cacheprovider", "-q",
           f"--junitxml={out_xml}", *(select or ["tests"])]
    if out_xml.exists():
        out_xml.unlink()
    try:
        r = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return TestResult(returncode=-1, timed_out=True)
    res = TestResult(returncode=r.returncode, stdout_tail=r.stdout[-2000:])
    if out_xml.exists():
        res.outcomes, res.messages = parse_junit(out_xml, work)
    # pytest exit 2 = interrupted / collection errors; 4 = usage error
    res.collection_error = r.returncode in (2, 3, 4) or "error" in res.outcomes.values() and "ERROR collecting" in r.stdout
    return res


def which_click(work: Path, python: str = sys.executable) -> str:
    env = {**os.environ, "PYTHONPATH": str(work / "src")}
    return subprocess.run([python, "-c", "import click; print(click.__file__)"], env=env, capture_output=True, text=True, cwd=work).stdout.strip()
