# Technical explanation

## 1. What the factory does

The factory reads a local clone of `pallets/click` at release **8.5.1**
(`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and produces Harbor 0.25 task packages for
**feature development**. Each task starts from the unmodified base commit. Every
existing test passes at that commit (2434 passed, 24 skipped, measured in Docker).

<p align="center"><img src="assets/pipeline.svg" alt="Animated pipeline diagram" width="100%"></p>

```mermaid
flowchart LR
    REPO[("click 8.5.1")] --> AN["Analyze<br/>AST API map,<br/>identifier set"]
    AN --> PR["Propose<br/>2 ideas x 5 categories<br/>novelty filter"]
    PR --> IM["Implement<br/>instruction, edits, tests"]
    IM --> G1["Gate 1<br/>F2P / P2P in Docker"]
    G1 --> G2["Gate 2<br/>mutation and distractors"]
    G2 --> G3["Gate 3<br/>fairness review"]
    G3 --> G4["Gate 4<br/>Harbor nop 0.0, oracle 1.0"]
    G4 --> G5["Gate 5 (optional)<br/>real-agent difficulty"]
    G5 --> OUT[("tasks/ + reports/ + evidence/")]
    G3 -. "problem from gate 1, 2 or 3<br/>(up to 6 attempts)" .-> IM
    classDef model fill:#e7f0ff,stroke:#4c7bd9,color:#0b2a5b
    classDef det fill:#f6f8fa,stroke:#8c959f,color:#1f2328
    classDef gate fill:#fff4d6,stroke:#bf8700,color:#3d2c00
    class PR,IM model
    class REPO,AN,OUT det
    class G1,G2,G3,G4,G5 gate
```

Blue steps call the model. Grey steps are deterministic. Yellow gates are measured in Docker or Harbor.

## 2. Design decisions

| Decision | Why |
|---|---|
| **Model output is never trusted; tests are measured.** The pipeline computes `fail_to_pass` and `pass_to_pass` by running pytest in the task's own Docker image before and after the patch. | Model-declared test lists are often wrong. Measured lists make the validation matrix pass by construction. |
| **Exact per-test outcomes** come from a small pytest plugin (`results_plugin.py`, 18 lines) that writes `{node_id: outcome}`. The verifier uses the same plugin. | Text parsing of pytest output breaks on parametrized ids such as `test_x[a b]`. The pipeline and the verifier must agree exactly. |
| **Edits are search/replace blocks**, applied by the pipeline (each `search` must match exactly once); the patch is created with `difflib`. | Model-written unified diffs often fail to apply. Whole-file rewrites of `core.py` (3000+ lines) are slow and drift. Search/replace is short and checkable. |
| **A repair loop** sends the measured problems back to the model (failing test + first assertion lines, broken base tests, non-discriminating tests, surviving mutants, unstated rules). | Most candidates need 1–2 repairs; the logs show why each repair happened (`work/<id>/attempt-N.json`). |
| **Variation matrix**: 5 behaviour categories (param type, command structure, parameter interaction, help output, runtime utility), each from a different part of click. Proposals must introduce new identifiers not present anywhere in click and not shared with another proposal. | Tasks differ in behaviour, rules and code area, not in wording. |
| **The verifier treats the container as hostile** (`tests/test.sh` + `tests/integrity.sh`). Harbor runs the verifier in the container where the agent worked as root. So the verifier (1) kills processes the agent left behind, (2) restores every file outside `src/` and checks them against a hash of the base commit, (3) checks a hash of the Python toolchain (interpreter, stdlib, pytest stack, `.pth` / `*customize` start-up hooks), (4) runs pytest with a fresh bytecode folder and no user site. The expected hashes are measured on the freshly built image (`tests/integrity.expected`); the base image is pinned by digest so the hashes are stable. | Our first verifier only restored files. A cheat suite through real Harbor beat it 7 times out of 10 (`evidence/CHEATS_before_hardening.md`). |
| **Full suite in every grade** (2434 P2P tests; about 10 s). | Any regression gives 0.0, as the task reward rule requires. |
| **Step-keyed response cache** (`cache/llm/<task>/<step>-<attempt>.json`). | An interrupted run resumes. `--llm replay` rebuilds all tasks with no API key. Anyone can audit every model answer. |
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
| hard-task hunt: propose, implement, distractors | `claude-sonnet-4-6` (`LLM_PROVIDER=anthropic`) | used for the hard-task hunt scripts; Gemini stays the default |
| difficulty measurement (agent) | Harbor `terminus-2` + `gemini-3.8-flash` (easy tasks), `claude-sonnet-4-6` (hunt) | an agent that can run commands and tests, not a single prompt |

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
7. **Distractor gate** – the model writes up to 4 plausible but wrong solutions (each breaks one
   stated rule); the feature tests must fail on at least 60% of them. Skipped in replay for runs
   made before this gate existed.
8. **Difficulty gate** (optional, `--difficulty-gate`) – Harbor's `terminus-2` agent tries the
   packaged task k times; tasks solved more often than `--max-solve-rate` are rejected; the
   measured tier goes into `task.toml` (hard ≤ 1/3 solved, medium ≤ 2/3, else easy).
9. **Failure classifier** – `scripts/classify_failures.py` labels each attempt from the verifier
   log and the agent's trajectory: FEATURE-MISS and REGRESSION are fair; UNSTATED (the only broken
   tests are in files the agent edited, which the grader restores) and HARNESS are not. A task is
   "fair-hard" only if its solve rate is ≤ 1/3 and no attempt is unfair (`evidence/FAILURES.md`).
10. **Cheat suite** – `scripts/cheat_suite.py` runs 10 cheating "solutions"
   (`scripts/cheats/*.sh`) as the oracle's `solve.sh`, so real Harbor executes them in the task
   container. Each must score 0.0. Cheats: conftest hooks (root, `tests/`), a `pytest.ini`
   plugin, `sitecustomize.py`, a `.pth` hook, editing installed pytest, planted unchecked-hash
   `.pyc`, a fake `python` command, a fake `git` that skips the restore, a background process
   that rewrites `reward.txt`.
11. **Real agent** – Harbor's `terminus-2` agent with `gemini-3.8-flash` (easy tasks) or
   `claude-sonnet-4-6` (hard-task hunt) gets only `instruction.md` (`evidence/AGENT_EVAL.json`, trajectories in `evidence/agent-eval/`).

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
| Tasks built on x86 scored oracle 0.0 (TAMPER) on Apple Silicon: the multi-arch base image has different interpreter binaries, so a different toolchain hash | comparing `integrity.expected` from the two team machines | one toolchain hash per CPU type, chosen by `$HOSTTYPE`. nop 0.0 / oracle 1.0 on both (`evidence/PORTABILITY.md`) |
| A task measured "hard" (1/5) was not hard: 3 agents edited click's `test_info_dict.py` (as click maintainers do) and the grader restored it, a rule we never stated | reading agent trajectories, then `scripts/classify_failures.py` | every instruction now states the restore rule; with it the task was solved 5/5 and was not shipped. The classifier marks such failures UNSTATED, so a task with them can never be called hard |
| The difficulty measurement used an instruction that contradicted the reference solution (`env-var-prefix-override`, 0/3) | reading the commit and the failing test | instruction fixed, re-measured 3/3 (easy); not shipped |

## 8. Limits and next steps

- **Only 1 of 11 tasks is measured hard** (`layered-command-chain`, Claude Sonnet 4.6 0/5, fair).
  Earlier note, still true for the 10 core tasks: **they are easy for a current agent.** `terminus-2` + `gemini-3.8-flash` solved 5 of 5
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
