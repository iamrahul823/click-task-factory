# click-task-factory

An automated pipeline that reads a local clone of **pallets/click** at release **8.5.1**
(`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and produces validated **Harbor 0.25**
feature-development tasks. A model writes; Docker measures; nothing the model says is trusted.

**Most task factories ship tasks that agents solve. We also measure whether a task is hard,
and prove that the failure is fair.** `layered-command-chain`: Claude Sonnet 4.6 (Harbor
`terminus-2`) solved it 0 of 5 times, and every attempt misses a rule that the instruction
states. Our own audit also caught a task that only *looked* hard (1/5): the agents had followed
a rule we never stated. With that rule stated, the same task was solved 5/5. We show both
([evidence/FAILURES.md](evidence/FAILURES.md)).

Innodata AI Hackathon 2026, Track 1 (Coding Task Factory) · team DRISTI (Rahul, Divya J).

## Judging criteria at a glance

| Criterion (weight) | Claim | Evidence | Check it yourself |
|---|---|---|---|
| **Working implementation** (25%) | One command builds the 10 core tasks end to end. 0 hand-edited task files. Replay mode rebuilds them from the saved model answers, with no API key (10/10, 561 s). Pipeline: Python standard library only. **Runs on Intel/AMD and Apple Silicon** (nop 0.0 / oracle 1.0 on both). | `reports/run_*.json`, `cache/llm/`, `evidence/PORTABILITY.md` | `python3 -m factory run --per-category 2 --llm replay` |
| **Accuracy & validation** (25%) | 11/11 tasks: Harbor nop 0.0, oracle 1.0. F2P/P2P measured in Docker (2,434 regression tests per task). Mutation: 90%+ of code mutants caught. Distractor gate: the model writes plausible wrong solutions; the tests must reject them. Cheat suite: 10 cheats × 11 tasks through real Harbor, every run scores 0.0. | `evidence/VALIDATION.md`, `evidence/CHEATS.md`, `evidence/<task>/` | `python3 -m factory validate tasks/*` · `python3 scripts/cheat_suite.py tasks/*` |
| **Meaningful variation** (20%) | 5 behaviour categories, each a different area of click: parameter types, command structure, parameter interaction, help output, runtime utilities. Every proposal must add new identifiers. | `reports/run_*.md`, `task.toml` (`category`) | `python -m unittest discover -s factory_tests` (distinct tasks, ≥ 5 categories) |
| **Originality & engineering** (15%) | **Measured difficulty with a fairness proof.** `scripts/classify_failures.py` reads each agent attempt's verifier log *and* trajectory and labels it: feature miss, regression, unstated rule, or harness. A task counts as hard only if no failure is unfair. The hostile-container verifier: we found 7 holes in our own first verifier and closed them. | `evidence/FAILURES.md`, `evidence/CHEATS_before_hardening.md` | `python3 scripts/classify_failures.py` |
| **Practical impact & clarity** (15%) | Features are new: no feature test passes on click's newest `main`. Easy tasks are solved by real agents from `instruction.md` alone (5/5), so the instructions are complete. The hard task gives a clear training signal: a frontier agent fails a stated rule. | `evidence/UPSTREAM.json`, `evidence/AGENT_EVAL.json`, `evidence/agent-eval/` | `python3 -m factory upstream tasks/*` |

## How a task is made

```
click 8.5.1 ─► analyze (ast API map) ─► propose (Gemini, 2 ideas × 5 categories, names must be new)
                                              │
                ┌─────────────────────────────▼──────────────────────────────┐
                │ implement: instruction.md + search/replace edits + tests   │◄── measured problems
                │ gate 1  Docker: feature tests fail before, pass after;     │    (repair loop,
                │         all 2,434 click tests still pass                   │     max 4 tries)
                │ gate 2  mutation: ≥ 60% of single-line bugs caught         │
                │         distractors: plausible wrong solutions must fail   │
                │ gate 3  fairness: a second model finds no unstated rule    │
                │ gate 4  harbor nop = 0.0, harbor oracle = 1.0              │
                │ gate 5  (optional) difficulty: real agent, k attempts      │
                └─────────────────────────────┬──────────────────────────────┘
                                              ▼
   tasks/<id>/  then: upstream check · cheat suite · failure classifier (fair or not?)
```

## Quick start

Requirements: a Linux or WSL2 **host** with Docker Engine and the Compose plugin
(`docker compose version`), Python ≥ 3.10, git. Run the factory on the host, not inside a
container: it starts its own Docker containers and mounts temporary folders into them.

```bash
git clone https://github.com/iamrahul823/click-task-factory && cd click-task-factory
bash scripts/setup.sh                    # installs harbor==0.25.*, clones click next to this repo

# A. Rebuild all 10 tasks with NO API key (replays cache/llm/, same code path, ~12 min)
python3 -m factory run --per-category 2 --llm replay

# B. Generate fresh tasks with Gemini (free tier works)
echo "GEMINI_API_KEY=..." > .env
rm -rf cache/llm && python3 -m factory run --per-category 2

# C. Checks on the committed packages
python3 -m factory validate tasks/*      # official matrix: harbor nop (0.0) and oracle (1.0)
python3 -m factory upstream tasks/*      # feature tests on click main: expect 0 passing
python3 scripts/cheat_suite.py tasks/*   # 10 cheats through real Harbor: expect 0.0 each
python3 scripts/classify_failures.py     # label every real-agent attempt; fair-hard or not
python -m unittest discover -s factory_tests   # factory unit tests (no Docker)

# D. Hunt for hard tasks (needs a live model and an agent): reject tasks the agent solves often
python3 -m factory run --per-category 1 --candidates 3 --difficulty-gate --eval-k 3
```

The official commands per task:
`harbor run -p tasks/<id> -a nop -k 1 -o jobs --no-delete -y` (0.0) and the same with `-a oracle` (1.0).

## Results (run of record)

| Task | Category | F2P | Mutants caught | nop | oracle | Real agent | Difficulty |
|---|---|---|---|---|---|---|---|
| ip-address-param | param type | 9 | 8/8 | 0.0 | 1.0 | – | unmeasured |
| json-param-type | param type | 8 | 6/6 | 0.0 | 1.0 | 1/1 | easy |
| alias-command-group | command structure | 9 | 3/5 | 0.0 | 1.0 | 1/1 | easy |
| fallback-command-group | command structure | 8 | 7/8 | 0.0 | 1.0 | – | unmeasured |
| **layered-command-chain** | command structure | 10 | all (100%) | 0.0 | 1.0 | **0/5** | **hard, fair** |
| mutually-exclusive-options | param interaction | 7 | 7/8 | 0.0 | 1.0 | – | unmeasured |
| conditionally-required-options | param interaction | 8 | 7/8 | 0.0 | 1.0 | 1/1 | easy |
| option-help-groups | help output | 7 | 3/3 | 0.0 | 1.0 | 1/1 | easy |
| command-examples-help | help output | 7 | 1/1 | 0.0 | 1.0 | – | unmeasured |
| context-abort-with | runtime utility | 6 | 1/1 | 0.0 | 1.0 | 1/1 | easy |
| isolated-fs-template | runtime utility | 7 | 3/3 | 0.0 | 1.0 | – | unmeasured |

Real agent: Harbor `terminus-2`. Easy tasks: `gemini-3.8-flash`, one attempt each (5–33 min).
`layered-command-chain`: `claude-sonnet-4-6`, 5 attempts. It came from the hard-task hunt
(`scripts/hunt_hard2.py`, written by `claude-sonnet-4-6`); its 4 plausible wrong solutions
were all rejected by the tests. The other 10 tasks rebuild with `--llm replay`.

## Hard, and fair: how we check

A failed attempt only proves a task is hard if the agent failed for a fair reason.
`scripts/classify_failures.py` labels each attempt from the verifier log and the agent's
shell commands (no model involved):

| Label | Meaning | Fair? |
|---|---|---|
| FEATURE-MISS | a feature test failed (every graded rule is stated: gate 3) | yes |
| REGRESSION | feature done, but an existing test broke that the agent never touched | yes |
| UNSTATED | feature done; the only broken tests are in files the agent edited (the grader restores `tests/`) | **no** |
| HARNESS | no reward, or the verifier stopped (TAMPER) | **no** |

| Task | Agent | Attempts | Result |
|---|---|---|---|
| layered-command-chain | claude-sonnet-4-6 | FEATURE-MISS × 5 | **0/5, fair-hard**: every attempt misses the stated `result_callback` rule |
| param-requires-constraint (not shipped) | claude-sonnet-4-6 | FEATURE-MISS, UNSTATED × 3, SOLVED | **1/5, invalid**: 3 agents updated click's own `test_info_dict.py`, as click maintainers do, and the grader restored it |
| same task, rule stated | claude-sonnet-4-6 | SOLVED × 5 | **5/5, easy** |

The lesson is now part of every task: each `instruction.md` ends with "Existing tests under
`tests/` are part of the grader. The original test files are restored before grading, and every
existing test must still pass." (All 5 Gemini runs also edited click's tests; they still passed.)
`layered-command-chain` was measured before that sentence was added. The sentence is about
existing tests only, and all 5 attempts fail a feature test, so it cannot change any outcome.

## Live dashboard

```bash
python3 -m factory ui          # then open http://127.0.0.1:8765
```

A read-only console over the files the pipeline and Harbor write: a stage timeline per
candidate, the full pipeline log, the proposals, and per task the instruction, tests, patch
(diff), every attempt with the problems sent back to Gemini, the real agent's run step by step,
and every log and artifact file.

## Outputs

| Path | Content |
|---|---|
| `tasks/<id>/` | Harbor task packages |
| `evidence/` | `VALIDATION.md`, `CHEATS.md` (+ before hardening), `UPSTREAM.json`, `AGENT_EVAL.json`, Harbor verifier logs, agent trajectories |
| `reports/run_*.json`, `run_*.md` | per run: proposals, rejections, F2P/P2P, mutation, Harbor rewards, timing |
| `work/<id>/attempt-N.json`, `attempt-N.pytest.log` | every model attempt, the measured problems fed back, the pytest output |
| `work/pipeline.log`, `work/events.jsonl` | every stage of the last run |
| `cache/llm/` | every model answer (replay input and audit trail) |

## Task package layout

```
tasks/<id>/
├── instruction.md             # the only file the agent sees
├── task.toml                  # [metadata] repo, base_commit (40 chars), license, category, model, counts
├── environment/Dockerfile     # python:3.12-slim pinned by digest + click at base_commit, pinned pytest
├── solution/solve.sh          # git apply solution.patch
├── solution/solution.patch
└── tests/
    ├── test.sh                # hardened verifier (see docs/TECHNICAL.md §2)
    ├── integrity.sh           # process sweep, restore, toolchain/base-file hashes
    ├── integrity.expected     # hashes measured on the freshly built image
    ├── grade.py               # reward rule
    ├── results_plugin.py      # exact per-test outcomes
    ├── test_feature_<id>.py   # new feature tests
    ├── fail_to_pass.json      # measured in Docker
    └── pass_to_pass.json      # every base test that passes, measured in Docker
```

Reward: any `pass_to_pass` failure → 0.0; otherwise the share of passing `fail_to_pass` tests.

## Limits (stated openly)

- **Only 1 of 11 tasks is measured hard.** 5 are measured easy, 5 are not measured. Hard
  features are rare: of 13 built tasks measured with Claude Sonnet 4.6 (k = 2 to 5),
  1 stayed hard and fair (`evidence/LEVER.json`, `evidence/agent-eval/`).
- The hard task is measured with one model family (5 attempts), before the grader sentence
  was added (see above for why that cannot change the outcome).
- 6–10 feature tests per task. Mutation and distractor gates check test strength, but two
  tasks have only 1 mutant each, so their mutation score proves little.
- The verifier runs in the agent's container (Harbor shared mode). An agent that replaces core
  system binaries could still defeat the hash checks.
- One repository (click). The pipeline is generic Python + pytest, but only click was run.

Models and tools: Gemini (`gemini-3.1-pro-preview` writes the 10 core tasks, `gemini-3.8-flash`
reviews and is the easy-task evaluation agent); Claude Sonnet 4.6 (through an
Anthropic-compatible endpoint) writes in the hard-task hunt and is the hard-task evaluation
agent; Harbor 0.25, Docker. Built with Claude Code (Claude Opus 5.5).
Details: [docs/TECHNICAL.md](docs/TECHNICAL.md).
