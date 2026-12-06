"""Slow: real pipeline against pallets/click at the pinned baseline (needs network on first run).

Generates one task, then checks it with Harbor's models, `harbor lint`, and an oracle run of
the package's own test.sh / solve.sh. Run with: pytest -m e2e
"""
import json
from pathlib import Path

import pytest

from taskgen import config
from taskgen.pipeline import generate
from taskgen.verify import verify_all

pytestmark = pytest.mark.e2e
CACHE = Path(__file__).resolve().parents[1] / ".cache"


def test_generate_and_verify_one_task(tmp_path):
    m = generate(tmp_path / "tasks", count=1, seed=7, cache_dir=CACHE, max_candidates=40, log=lambda *_: None)
    assert len(m["tasks"]) == 1
    assert m["upstream"]["commit"] == config.BASELINE_COMMIT
    task = tmp_path / "tasks" / m["tasks"][0]["task"]
    exp = json.loads((task / "tests" / "expected.json").read_text())
    assert 1 <= len(exp["fail_to_pass"]) <= config.MAX_FAILING
    report = verify_all(tmp_path / "tasks", CACHE, log=lambda *_: None)
    assert report["lint"]["ok"], report["lint"]
    entry = report["tasks"][task.name]
    assert entry["ok"], entry
    assert entry["oracle"]["reward_with_bug"] == "0" and entry["oracle"]["reward_after_solution"] == "1"


def test_same_seed_is_reproducible(tmp_path):
    a = generate(tmp_path / "a", count=1, seed=3, cache_dir=CACHE, max_candidates=40, log=lambda *_: None)
    b = generate(tmp_path / "b", count=1, seed=3, cache_dir=CACHE, max_candidates=40, log=lambda *_: None)
    assert [t["mutation"] for t in a["tasks"]] == [t["mutation"] for t in b["tasks"]]
    ta = tmp_path / "a" / a["tasks"][0]["task"]
    tb = tmp_path / "b" / b["tasks"][0]["task"]
    for f in ["instruction.md", "task.toml", "environment/Dockerfile", "environment/bug.patch", "tests/expected.json"]:
        assert (ta / f).read_text() == (tb / f).read_text(), f
