# click-harbor-taskgen

**An automated pipeline that turns the [pallets/click](https://github.com/pallets/click) repository into verified [Harbor](https://github.com/harbor-framework/harbor) v0.25 bug-fixing tasks.**

Built for the Innodata AI Hackathon. The designated repository is **pallets/click**, pinned to the verified baseline commit **`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`**, which is the commit tag `8.5.1` points to. The pipeline checks this every time it runs.

## What it does

```
clone pallets/click ─► verify baseline commit + tag ─► run Click's own test suite (must be green)
   ─► enumerate one-token mutations in src/click/*.py ─► run the suite on each mutation
   ─► quality gates ─► write a Harbor task package ─► verify with Harbor + oracle run
```

Every task is derived from real Click code and graded by Click's own tests:

1. **Mutation.** One token in the library source is changed: a comparison operator, `and`/`or`, a returned `True`/`False`, a small integer, or a removed `not`.
   - Strings, comments, docstrings, type annotations, keyword defaults and module-level code are never touched.
   - Every mutation must still parse.
2. **Detection.** The full upstream suite is run on the mutation. The task's **fail-to-pass** tests are those that pass at baseline but now fail. Every other baseline-passing test is **pass-to-pass** and must not regress.
3. **Quality gates.** A candidate is rejected if:
   - no test catches it (`not_detected`)
   - more than 25 tests fail (`too_broad`)
   - test collection or import breaks (`breaks_collection`)
   - it hangs (`timeout`)
   - its failures don't reproduce on a re-run (`flaky_or_unselectable`)
   - it fails exactly the same tests as an accepted task (`duplicate_behaviour`)

   At most one task is accepted per function. Operators are drawn round-robin from a seeded order, so the same seed always gives the same dataset.
4. **Packaging.** Each accepted mutation becomes a Harbor task (layout below).
5. **Verification.** Each package is loaded with Harbor's own `TaskConfig` and `Task` models and checked with `harbor lint`. Then its own `solve.sh` and `test.sh` are run:
   - The bugged code must score **0**, even after the tests are deleted.
   - The reference solution must score **1**.

## Task package layout (Harbor schema 1.4)

```
click-<file>-l<line>c<col>-<operator>/
├── instruction.md          # failing test names + error messages; no hint of the location
├── task.toml               # schema_version 1.4, separate verifier, artifacts = ["/app/src"]
├── environment/
│   ├── Dockerfile          # python:3.12-slim, clones click at the pinned commit, applies bug.patch,
│   └── bug.patch           #   installs, then re-initialises git so the change can't be diffed
├── solution/
│   ├── solve.sh            # oracle: git apply fix.patch
│   └── fix.patch
└── tests/
    ├── test.sh             # verifier: writes /logs/verifier/reward.txt
    ├── grade.py            # fail-to-pass + pass-to-pass grading from the JUnit report
    ├── expected.json
    ├── pytest.ini          # baseline pytest settings, frozen
    └── click_tests/        # pristine copy of Click's test suite at the baseline
```

**Grading is tamper-resistant.** The verifier runs in a **separate container** (`environment_mode = "separate"`, which `harbor lint` recommends). It receives only the agent's `/app/src` as an artifact and uses the pristine tests and pytest config shipped in `tests/`. Editing tests, `conftest.py`, `pyproject.toml` or installed packages can't change the grade. `reward.txt` is written as `0` first, so a crash never scores.

## Quick start

Requires Python 3.12+, git and [uv](https://docs.astral.sh/uv/). Docker is needed only for `harbor run`.

```bash
uv venv -p 3.12 .venv && uv pip install -r requirements.txt   # harbor==0.25.0, pytest==8.4.2

# Generate tasks (clones click into .cache/ on first run)
.venv/bin/python -m taskgen generate --count 10 --seed 0 --out tasks

# Verify packages: Harbor models, harbor lint, oracle run of test.sh/solve.sh
.venv/bin/python -m taskgen verify tasks --report verification-report.json

# Run them in Docker with Harbor
.venv/bin/harbor run -p tasks -a oracle -y      # every task should score 1
.venv/bin/harbor run -p tasks -a nop -y         # every task should score 0
.venv/bin/harbor run -p tasks -a claude-code -m anthropic/claude-sonnet-4-5   # evaluate a real agent
```

`generate` options: `--count`, `--seed`, `--max-candidates` (cap on mutations tried) and `--cache`. It writes `tasks/manifest.json` with the baseline, seed, every verdict count and each accepted mutation.

## Tests

```bash
.venv/bin/python -m pytest -q          # unit tests: mutations, baseline checks, grading, CLI
.venv/bin/python -m pytest -q -m e2e   # end-to-end on real click: generate, verify, reproducibility
```

CI (`ci/github-actions-ci.yml`; copy it to `.github/workflows/ci.yml` to enable it on GitHub) runs both test suites and `taskgen verify`. It then runs **`harbor run` in Docker** with the `oracle` agent, which must score 1 on every task, and the `nop` agent, which must score 0.

## Project layout

| Path | Role |
|---|---|
| `taskgen/config.py` | Upstream URL, pinned commit and tag, Harbor version, quality-gate limits |
| `taskgen/upstream.py` | Clone and verify the baseline (commit, tag, clean tree) |
| `taskgen/mutations.py` | Token-level mutation engine and git-apply patches |
| `taskgen/testrun.py` | Run Click's pytest suite and parse per-test JUnit results |
| `taskgen/pipeline.py` | Generation and quality gates |
| `taskgen/package.py` | Harbor package writer (Dockerfile, test.sh, grade.py, solve.sh, task.toml) |
| `taskgen/verify.py` | Harbor model validation, `harbor lint`, oracle emulation |
| `tasks/` | The generated dataset |
| `scripts/check_harbor_run.py` | Checks rewards in a `harbor run` jobs folder (used in CI) |

## Limitations

- The task image uses public network at runtime so agents can reach their model APIs. That means an agent could, in principle, download the original Click release. Use Harbor's network allowlist for strict evaluations.
- Difficulty labels are a heuristic based on how many upstream tests detect the bug.
- The base image is pinned by tag (`python:3.12-slim`), not by digest.

## License

[MIT](LICENSE)

## Third-party code

`tasks/*/tests/click_tests/` and the patches contain code from pallets/click, licensed BSD-3-Clause (see `THIRD_PARTY_CLICK_LICENSE.txt`).
