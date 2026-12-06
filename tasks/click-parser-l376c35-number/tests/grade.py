"""Grade a pytest JUnit report against the expected fail-to-pass / pass-to-pass sets."""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def nodeid(root, classname, name):
    parts = classname.split(".")
    for i in range(len(parts), 0, -1):
        path = Path(*parts[:i]).with_suffix(".py")
        if (root / path).exists():
            return "::".join([path.as_posix(), *parts[i:], name])
    return classname + "::" + name


def main(junit, expected, app, logdir):
    logdir = Path(logdir)
    exp = json.loads(Path(expected).read_text())
    passed = set()
    if Path(junit).exists():
        for tc in ET.parse(junit).getroot().iter("testcase"):
            if not any(c.tag in ("failure", "error", "skipped") for c in tc):
                passed.add(nodeid(Path(app), tc.get("classname", ""), tc.get("name", "")))
    f2p = [t for t in exp["fail_to_pass"] if t not in passed]
    p2p = [t for t in exp["pass_to_pass"] if t not in passed]
    ok = not f2p and not p2p
    (logdir / "grading.json").write_text(json.dumps({
        "resolved": ok,
        "fail_to_pass": {"total": len(exp["fail_to_pass"]), "still_failing": f2p},
        "pass_to_pass": {"total": len(exp["pass_to_pass"]), "regressed": p2p[:50], "regressed_count": len(p2p)},
    }, indent=2))
    (logdir / "reward.txt").write_text("1\n" if ok else "0\n")
    print(f"resolved={ok} fail_to_pass_remaining={len(f2p)} pass_to_pass_regressions={len(p2p)}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
