"""End-to-end generation: baseline -> mutations -> run upstream tests -> quality gates -> Harbor packages."""
from __future__ import annotations

import glob
import json
import random
import time
from collections import Counter, defaultdict
from pathlib import Path

from . import config
from .mutations import Mutation, all_candidates
from .package import write_task
from .testrun import run_suite, which_click, write_pytest_ini
from .upstream import export_tree, fetch_baseline


class PipelineError(RuntimeError):
    pass


def _order(cands: list[Mutation], seed: int) -> list[Mutation]:
    """Seeded round-robin across operators so one operator cannot dominate the dataset."""
    rng = random.Random(seed)
    by_op: dict[str, list[Mutation]] = defaultdict(list)
    for m in cands:
        by_op[m.operator].append(m)
    for v in by_op.values():
        rng.shuffle(v)
    ops = sorted(by_op)
    rng.shuffle(ops)
    out = []
    while any(by_op.values()):
        for op in ops:
            if by_op[op]:
                out.append(by_op[op].pop())
    return out


def evaluate(work: Path, ini: Path, xml: Path, m: Mutation, baseline_passed: set[str]) -> tuple[str, dict]:
    """Apply m in place, run the suite, restore. Returns (verdict, details)."""
    path = work / m.file
    original = path.read_text(encoding="utf-8")
    try:
        path.write_text(m.apply(original), encoding="utf-8")
        res = run_suite(work, ini, xml, timeout=config.TEST_TIMEOUT_SEC)
        if res.timed_out:
            return "timeout", {}
        if res.collection_error or not res.outcomes:
            return "breaks_collection", {}
        missing = baseline_passed - set(res.outcomes)
        if missing:
            return "breaks_collection", {"missing": len(missing)}
        f2p = sorted(baseline_passed - res.passed)
        if len(f2p) < config.MIN_FAILING:
            return "not_detected", {}
        if len(f2p) > config.MAX_FAILING:
            return "too_broad", {"failing": len(f2p)}
        again = run_suite(work, ini, xml, select=f2p, timeout=config.TEST_TIMEOUT_SEC)
        if again.passed & set(f2p) or len(again.outcomes) < len(f2p):
            return "flaky_or_unselectable", {}
        return "accepted", {"fail_to_pass": f2p, "messages": {t: res.messages.get(t, "") for t in f2p}}
    finally:
        path.write_text(original, encoding="utf-8")


def generate(out_dir: Path, count: int = 10, seed: int = 0, cache_dir: Path = Path(".cache"),
             max_candidates: int = 200, log=print) -> dict:
    if count < 1:
        raise PipelineError("count must be at least 1")
    t0 = time.time()
    cache_dir, out_dir = cache_dir.resolve(), out_dir.resolve()
    repo = fetch_baseline(cache_dir)
    work = export_tree(repo, cache_dir / "work")
    ini = write_pytest_ini(work, cache_dir / "pytest.ini")
    xml = cache_dir / "junit.xml"

    loaded = which_click(work)
    if not loaded.startswith(str(work / "src")):
        raise PipelineError(f"tests would import click from {loaded!r}, not the baseline checkout")

    log(f"Baseline {config.UPSTREAM_NAME}@{config.BASELINE_COMMIT[:12]} ({config.BASELINE_TAG}): running upstream test suite")
    base = run_suite(work, ini, xml, timeout=config.TEST_TIMEOUT_SEC * 2)
    failing = [k for k, v in base.outcomes.items() if v in ("failed", "error")]
    if base.timed_out or base.returncode != 0 or failing:
        raise PipelineError(f"baseline test suite is not green (exit {base.returncode}, {len(failing)} failing): {failing[:5]}")
    baseline_passed = base.passed
    log(f"Baseline green: {len(baseline_passed)} passing tests")

    files = sorted(str(Path(f).relative_to(work)) for f in glob.glob(str(work / config.SOURCE_GLOB)))
    files = [f for f in files if f not in config.EXCLUDE_FILES]
    cands = _order(all_candidates(work, files), seed)
    log(f"{len(cands)} mutation candidates in {len(files)} source files")

    out_dir.mkdir(parents=True, exist_ok=True)
    stats: Counter = Counter()
    per_fn: Counter = Counter()
    seen_sets: set[tuple[str, ...]] = set()
    accepted = []
    tried = 0
    for m in cands:
        if len(accepted) >= count or tried >= max_candidates:
            break
        if per_fn[(m.file, m.function)] >= config.MAX_PER_FUNCTION:
            continue
        tried += 1
        verdict, info = evaluate(work, ini, xml, m, baseline_passed)
        if verdict == "accepted" and tuple(info["fail_to_pass"]) in seen_sets:
            verdict = "duplicate_behaviour"
        stats[verdict] += 1
        log(f"[{tried:>3}] {m.id:<40} {verdict}{'' if verdict != 'accepted' else ' (' + str(len(info['fail_to_pass'])) + ' failing tests)'}")
        if verdict != "accepted":
            continue
        f2p = info["fail_to_pass"]
        seen_sets.add(tuple(f2p))
        per_fn[(m.file, m.function)] += 1
        p2p = sorted(baseline_passed - set(f2p))
        d = write_task(out_dir, work, ini, m, f2p, p2p, info["messages"])
        accepted.append({"task": d.name, "mutation": m.to_dict(), "fail_to_pass": len(f2p), "pass_to_pass": len(p2p)})

    manifest = {
        "generator": "click-harbor-taskgen",
        "harbor_version": config.HARBOR_VERSION,
        "upstream": {"repo": config.UPSTREAM_URL, "commit": config.BASELINE_COMMIT, "tag": config.BASELINE_TAG},
        "seed": seed, "requested": count, "candidates_total": len(cands), "candidates_tried": tried,
        "verdicts": dict(stats), "baseline_passing_tests": len(baseline_passed),
        "tasks": accepted, "seconds": round(time.time() - t0, 1),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    if len(accepted) < count:
        log(f"Only {len(accepted)} of {count} tasks passed the quality gates after {tried} candidates (raise --max-candidates).")
    return manifest
