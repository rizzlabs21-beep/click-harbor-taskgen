import pytest

from taskgen.__main__ import main


def test_rejects_non_positive_count():
    with pytest.raises(SystemExit) as e:
        main(["generate", "--count", "0"])
    assert e.value.code == 2


def test_verify_requires_tasks(tmp_path):
    with pytest.raises(SystemExit, match="no task packages"):
        main(["verify", str(tmp_path), "--no-oracle"])
