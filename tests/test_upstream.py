import subprocess

import pytest

from taskgen.upstream import BaselineError, verify_baseline


def _repo(tmp_path):
    run = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True, text=True).stdout.strip()
    run("init", "-q")
    (tmp_path / "f.txt").write_text("a\n")
    run("add", "f.txt")
    run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "one")
    run("remote", "add", "origin", "https://example.invalid/repo.git")
    run("tag", "v1")
    return run("rev-parse", "HEAD"), run


def test_accepts_matching_commit_and_tag(tmp_path):
    sha, _ = _repo(tmp_path)
    info = verify_baseline(tmp_path, sha, "v1")
    assert info["commit"] == sha and info["tag"] == "v1"


def test_rejects_wrong_commit(tmp_path):
    _repo(tmp_path)
    with pytest.raises(BaselineError, match="expected baseline"):
        verify_baseline(tmp_path, "0" * 40, None)


def test_rejects_tag_pointing_elsewhere(tmp_path):
    sha, run = _repo(tmp_path)
    (tmp_path / "f.txt").write_text("b\n")
    run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "two")
    with pytest.raises(BaselineError, match="tag v1 points to"):
        verify_baseline(tmp_path, run("rev-parse", "HEAD"), "v1")


def test_rejects_modified_checkout(tmp_path):
    sha, _ = _repo(tmp_path)
    (tmp_path / "f.txt").write_text("changed\n")
    with pytest.raises(BaselineError, match="local modifications"):
        verify_baseline(tmp_path, sha, None)
