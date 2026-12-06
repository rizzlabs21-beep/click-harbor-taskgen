"""Clone the designated upstream repository and verify the pinned baseline commit."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from . import config


class BaselineError(RuntimeError):
    pass


def _git(*args: str, cwd: Path | None = None) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise BaselineError(f"git {' '.join(args)} failed: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


def fetch_baseline(cache_dir: Path, url: str = config.UPSTREAM_URL, commit: str = config.BASELINE_COMMIT,
                   tag: str | None = config.BASELINE_TAG) -> Path:
    """Return a clean checkout of `commit`, cloning on first use. Raises BaselineError if it can't be verified."""
    repo = cache_dir / f"click-{commit[:12]}"
    if not (repo / ".git").exists():
        if repo.exists():
            shutil.rmtree(repo)
        repo.parent.mkdir(parents=True, exist_ok=True)
        _git("init", "-q", str(repo))
        _git("remote", "add", "origin", url, cwd=repo)
        _git("fetch", "-q", "--tags", "origin", cwd=repo)
        _git("checkout", "-q", commit, cwd=repo)
    verify_baseline(repo, commit, tag)
    return repo


def verify_baseline(repo: Path, commit: str = config.BASELINE_COMMIT, tag: str | None = config.BASELINE_TAG) -> dict:
    head = _git("rev-parse", "HEAD", cwd=repo)
    if head != commit:
        raise BaselineError(f"checkout is at {head}, expected baseline {commit}")
    if _git("status", "--porcelain", "--untracked-files=no", cwd=repo):
        raise BaselineError("baseline checkout has local modifications")
    info = {"commit": head, "url": _git("remote", "get-url", "origin", cwd=repo)}
    if tag:
        tagged = _git("rev-list", "-n", "1", tag, cwd=repo)
        if tagged != commit:
            raise BaselineError(f"tag {tag} points to {tagged}, not {commit}")
        info["tag"] = tag
    return info


def export_tree(repo: Path, dest: Path) -> Path:
    """Copy the tracked files of the baseline (no .git) into dest."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    archive = subprocess.run(["git", "archive", "--format=tar", "HEAD"], cwd=repo, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive, check=True)
    return dest
