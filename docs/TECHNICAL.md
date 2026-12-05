# Technical explanation

## 1. What the factory does

The factory reads a local clone of `pallets/click` at release **8.5.1**
(`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and produces Harbor 0.25 task packages for
**feature development**. Each task starts from the unmodified base commit. Every
existing test passes at that commit (2434 passed, 24 skipped, measured in Docker).

```
            ┌──────────── deterministic ────────────┐   ┌──── model (Gemini) ────┐
click@8.5.1 ─► analyze: ast API map + identifier set ─► propose: 2 ideas × 5 categories
                                                         │ novelty filter (identifiers must be new)
                                                         ▼
                 ┌────────────────────────────── implement: instruction + edits + tests
                 │                                        │
   feedback ◄────┤   gate 1  Docker: F2P/P2P measured     │  (base image built once, network off)
 (max 4 tries)   │   gate 2  mutation testing ≥ 60% kill  │
                 │   gate 3  fairness review (model)      │
                 │   gate 4  harbor nop = 0.0, oracle = 1.0
                 └────────────────────────────────────────┘
                                          ▼
                                tasks/<id>/  + reports/ + evidence/
```

## 2. Design decisions

| Decision | Why |
|---|---|
| **Model output is never trusted; tests are measured.** The pipeline computes `fail_to_pass` and `pass_to_pass` by running pytest in the task's own Docker image before and after the patch. | Model-declared test lists are often wrong. Measured lists make the validation matrix pass by construction. |
| **Exact per-test outcomes** come from a small pytest plugin (`results_plugin.py`, 18 lines) that writes `{node_id: outcome}`. The verifier uses the same plugin. | Text parsing of pytest output breaks on parametrized ids such as `test_x[a b]`. The pipeline and the verifier must agree exactly. |
| **Edits are search/replace blocks**, applied by the pipeline (each `search` must match exactly once); the patch is created with `difflib`. | Model-written unified diffs often fail to apply. Whole-file rewrites of `core.py` (3000+ lines) are slow and drift. Search/replace is short and checkable. |
| **A repair loop** sends the measured problems back to the model (failing test + first assertion lines, broken base tests, non-discriminating tests, surviving mutants, unstated rules). | Most candidates need 1–2 repairs; the logs show why each repair happened (`work/<id>/attempt-N.json`). |
| **Variation matrix**: 5 behaviour categories (param type, command structure, parameter interaction, help output, runtime utility), each from a different part of click. Proposals must introduce new identifiers not present anywhere in click and not shared with another proposal. | Tasks differ in behaviour, rules and code area, not in wording. |
| **The verifier treats the container as hostile** (`tests/test.sh` + `tests/integrity.sh`). Harbor runs the verifier in the container where the agent worked as root. So the verifier (1) kills processes the agent left behind, (2) restores every file outside `src/` and checks them against a hash of the base commit, (3) checks a hash of the Python toolchain (interpreter, stdlib, pytest stack, `.pth` / `*customize` start-up hooks), (4) runs pytest with a fresh bytecode folder and no user site. The expected hashes are measured on the freshly built image (`tests/integrity.expected`); the base image is pinned by digest so the hashes are stable. | Our first verifier only restored files. A cheat suite through real Harbor beat it 7 times out of 10 (`evidence/CHEATS_before_hardening.md`). |
| **Full suite in every grade** (2434 P2P tests; about 10 s). | Any regression gives 0.0, exactly as the hackathon reward rule says. |
| **Step-keyed response cache** (`cache/llm/<task>/<step>-<attempt>.json`). | An interrupted run resumes. `--llm replay` rebuilds all tasks with no API key. Judges can audit every model answer. |
| **Standard library only** in the pipeline. | Nothing to install except Harbor. Repeatable on any Linux/WSL host. |

## 3. Assumptions

- Docker Engine with the Compose plugin is available (Harbor uses `docker compose`).
- The image build has network access (it fetches click at the base commit and pinned
  pytest 9.0.2 from `uv.lock`). Tests run without network (the sandbox uses `--network=none`).
- "Generated features must not exist upstream": the novelty filter rejects any proposal
  whose new identifiers already exist in `src/click` at the base commit. After generation,
  `python -m factory upstream tasks/*` runs every feature test on click's newest `main`
  (`08b803cf`, 16 Nov 2026): **0 of 76 pass** (`evidence/UPSTREAM.json`), while click's own
  2,628 tests pass on that image. Some ideas (mutually exclusive options, option groups) exist
  in third-party libraries such as cloup; they are not in click.

## 4. Model choices

| Step | Model | Reason |
|---|---|---|
| propose, implement, repair | `gemini-3.1-pro-preview` (fallback `gemini-pro-latest`, `gemini-3.8-flash`) | strongest code model on the free tier |
| fairness review | `gemini-3.8-flash` | cheap yes/no-style audit |

Fallback happens automatically on HTTP 429/5xx. The model that answered each step is
recorded in the cache file and in `task.toml` (`generator_model`).

Tools used to build the pipeline itself: Claude Code (Claude Opus 5.5) as coding assistant.

## 5. Reused components

- **Harbor 0.25** task schema (`harbor init` scaffold), CLI and `nop` / `oracle` agents.
- From earlier task-authoring work (Taiga SDLC test-infra): the idea to extract test
  names with `ast` and to send short, deterministic failure summaries (first assertion lines
  per failed test, memory addresses removed) back to the author. Also its review rules:
  every graded behaviour must be stated in the instruction; prove results by running, not by
  scores.

## 6. Validation strategy

1. **Baseline** – the full click suite runs in the task image at the base commit; a
   failure stops the pipeline.
2. **Fail-before / pass-after** – every feature test must fail without the patch and pass
   with it; at least 4 feature tests; no base test may break.
3. **Mutation testing** – up to 8 single-line mutants of the added code (flipped comparisons
   and booleans, `and`↔`or`, removed `raise`, `return None`, off-by-one). A mutant is
   *killed* when at least one fail-to-pass test fails. Gate: kill rate ≥ 60 % when there
   are at least 3 mutants. Survivors are sent back as "weak tests" feedback.
4. **Fairness review** – a second model call lists any tested behaviour that
   `instruction.md` does not state. A non-empty list triggers a repair.
5. **Harbor matrix** – the official commands, `harbor run -a nop` (must be 0.0) and
   `harbor run -a oracle` (must be 1.0). The verifier logs are copied to `evidence/<id>/`.

6. **Upstream check** – feature tests on click `main` must all fail (see section 3).
7. **Cheat suite** – `scripts/cheat_suite.py` runs 10 cheating "solutions"
   (`scripts/cheats/*.sh`) as the oracle's `solve.sh`, so real Harbor executes them in the task
   container. Each must score 0.0. Cheats: conftest hooks (root, `tests/`), a `pytest.ini`
   plugin, `sitecustomize.py`, a `.pth` hook, editing installed pytest, planted unchecked-hash
   `.pyc`, a fake `python` command, a fake `git` that skips the restore, a background process
   that rewrites `reward.txt`.
8. **Real agent** – Harbor's `terminus-2` agent with `gemini-3.8-flash` gets only
   `instruction.md` (`evidence/AGENT_EVAL.json`, trajectories in `evidence/agent-eval/`).

Results: [evidence/VALIDATION.md](../evidence/VALIDATION.md), [evidence/CHEATS.md](../evidence/CHEATS.md),
[evidence/UPSTREAM.json](../evidence/UPSTREAM.json), [evidence/AGENT_EVAL.json](../evidence/AGENT_EVAL.json).

## 7. Failure cases and fixes

Problems the repair loop caught (from `work/*/attempt-0.json`, first live run):

| Candidate | First-attempt problem (measured) | Fixed by |
|---|---|---|
| mutually-exclusive-options | new key in `Option.to_info_dict()` broke 6 existing `tests/test_info_dict.py` tests | repair attempt 1 |
| conditionally-required-options | a search block did not match `core.py` exactly | repair attempts 1–2 |
| command-examples-help | a test already passed without the feature (not discriminating) | repair attempt 1 |
| context-abort-with | a test used a `CliRunner` argument that the patch did not add | repair attempt 1 |
| option-help-groups | 8 feature tests failed against the reference patch | repair attempts 1–2 |

Manual fixes (environment only; no generated task file was ever edited by hand):

| Problem | Fix |
|---|---|
| 24 base tests (`test_echo_via_pager`) failed in `python:3.12-slim` | added the `less` pager to the Dockerfile template |
| root-owned `__pycache__` blocked temp-dir cleanup | sandbox runs with `PYTHONDONTWRITEBYTECODE=1` |
| Harbor failed with `unknown flag: --project-name` (null reward) | installed the Docker Compose plugin (`docker-compose-v2`) on the host |

Defects we found in our own factory and fixed (code changes, then a full replay):

| Defect | How we found it | Fix |
|---|---|---|
| The verifier could be cheated: 7 of 10 cheats scored 1.0 through real Harbor | the cheat suite | process sweep, hash-checked restore and toolchain, fresh bytecode (see section 2). Now 0 of 100 runs (10 cheats × 10 tasks) score above 0.0 |
| The mutator also changed docstring lines; 4 of 8 "surviving" mutants were text no test can observe | reading the survivor list | `doc_lines()` skips docstrings (unit-tested). Score 44/52 (85%) became 46/51 (90%) with only real code mutants |

## 8. Limits and next steps

- **The tasks are easy for a current agent.** `terminus-2` + `gemini-3.8-flash` solved 5 of 5
  (reward 1.0, 5–33 min each). The tasks are clean, well-specified entry-level features with
  6–9 feature tests each. Next step: a difficulty gate that keeps only tasks a reference agent
  fails at least once, and multi-file features with more design freedom.
- Two tasks have very few mutants (`command-examples-help` 1, `context-abort-with` 1), so their
  100% kill rate is weak evidence.
- The verifier runs inside the agent's container (Harbor's shared verifier mode). An agent that
  replaces core system binaries (`bash`, `sha256sum`) could still defeat the hash checks; full
  protection needs a separate verifier container.
- Mechanical mutants can be equivalent (they do not change behaviour), so the kill rate is a
  lower bound. Model-written semantic mutants would make it stronger.
- Changing a prompt does not invalidate the step cache; delete `cache/llm/` to regenerate.
- The same pipeline works for any Python repo with pytest; only the Dockerfile template
  and the category matrix are click-specific.
