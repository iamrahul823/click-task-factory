# click-task-factory

An automated pipeline that reads a local clone of **pallets/click** at release **8.5.1**
(`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and produces validated **Harbor 0.25**
feature-development tasks. Gemini writes; Docker measures; nothing the model says is trusted.

Innodata AI Hackathon 2026, Track 1 (Coding Task Factory) · team DRISTI.

## Judging criteria at a glance

| Criterion (weight) | Claim | Evidence | Check it yourself |
|---|---|---|---|
| **Working implementation** (25%) | One command builds all 10 tasks end to end. 0 hand-edited task files. Replay mode rebuilds everything from the saved model answers, with no API key. Pipeline: Python standard library only. | `reports/run_*.json`, `work/pipeline.log`, `cache/llm/` | `python3 -m factory run --per-category 2 --llm replay` |
| **Accuracy & validation** (25%) | 10/10 tasks: Harbor nop 0.0, oracle 1.0. F2P/P2P measured in Docker (76 feature tests, 2,434 regression tests per task). Mutation: 46/51 code mutants caught (90%). Cheat suite: 10 cheats × 10 tasks through real Harbor, 0 of 100 score above 0.0. | `evidence/VALIDATION.md`, `evidence/CHEATS.md`, `evidence/<task>/` | `python3 -m factory validate tasks/*` · `python3 scripts/cheat_suite.py tasks/*` |
| **Meaningful variation** (20%) | 5 behaviour categories × 2 tasks, each a different area of click: parameter types, command structure, parameter interaction, help output, runtime utilities. Every proposal must add new identifiers. | `reports/run_*.md`, `task.toml` (`category`) | `python -m unittest discover -s factory_tests` (distinct tasks, ≥ 5 categories) |
| **Originality & engineering** (15%) | Repair loop feeds measured failures back to the model. The verifier treats the agent's container as hostile (process sweep, hash-checked restore and toolchain). We found 7 holes in our own first verifier with the cheat suite and closed them. Live dashboard of every stage, log and file. | `evidence/CHEATS_before_hardening.md`, `factory/templates/test.sh` | `python3 -m factory ui` |
| **Practical impact & clarity** (15%) | Features are new: 0 of 76 feature tests pass on click's newest `main`. A real agent (Harbor `terminus-2` + Gemini) solved 5 of 5 tasks from `instruction.md` alone, so the instructions are complete; it also shows the tasks are easy (see Limits). | `evidence/UPSTREAM.json`, `evidence/AGENT_EVAL.json`, `evidence/agent-eval/` | `python3 -m factory upstream tasks/*` |

## How a task is made

```
click 8.5.1 ─► analyze (ast API map) ─► propose (Gemini, 2 ideas × 5 categories, names must be new)
                                              │
                ┌─────────────────────────────▼──────────────────────────────┐
                │ implement: instruction.md + search/replace edits + tests   │◄── measured problems
                │ gate 1  Docker: feature tests fail before, pass after;     │    (repair loop,
                │         all 2,434 click tests still pass                   │     max 4 tries)
                │ gate 2  mutation: ≥ 60% of single-line bugs caught         │
                │ gate 3  fairness: a second model finds no unstated rule    │
                │ gate 4  harbor nop = 0.0, harbor oracle = 1.0              │
                └─────────────────────────────┬──────────────────────────────┘
                                              ▼
              tasks/<id>/   then: upstream check · cheat suite · real-agent run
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
python -m unittest discover -s factory_tests   # factory unit tests (no Docker)
```

The official commands per task:
`harbor run -p tasks/<id> -a nop -k 1 -o jobs --no-delete -y` (0.0) and the same with `-a oracle` (1.0).

## Results (run of record)

| Task | Category | Tries | F2P | Mutants caught | nop | oracle | Real agent |
|---|---|---|---|---|---|---|---|
| ip-address-param | param type | 2 | 9 | 8/8 | 0.0 | 1.0 | – |
| json-param-type | param type | 1 | 8 | 6/6 | 0.0 | 1.0 | 1.0 |
| alias-command-group | command structure | 2 | 9 | 3/5 | 0.0 | 1.0 | 1.0 |
| fallback-command-group | command structure | 2 | 8 | 7/8 | 0.0 | 1.0 | – |
| mutually-exclusive-options | param interaction | 2 | 7 | 7/8 | 0.0 | 1.0 | – |
| conditionally-required-options | param interaction | 3 | 8 | 7/8 | 0.0 | 1.0 | 1.0 |
| option-help-groups | help output | 3 | 7 | 3/3 | 0.0 | 1.0 | 1.0 |
| command-examples-help | help output | 2 | 7 | 1/1 | 0.0 | 1.0 | – |
| context-abort-with | runtime utility | 2 | 6 | 1/1 | 0.0 | 1.0 | 1.0 |
| isolated-fs-template | runtime utility | 1 | 7 | 3/3 | 0.0 | 1.0 | – |

*Tries* = model attempts; more than 1 means a gate failed and the repair loop fixed it with no
human edit. Real agent: Harbor `terminus-2` with `gemini-3.8-flash`, 5–33 min per task.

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

- **The tasks are easy for a current agent**: 5 of 5 solved by `terminus-2` + `gemini-3.8-flash`.
  They are clean, fully specified, entry-level features with 6–9 feature tests each.
- Two tasks have only 1 mutant each, so their mutation score proves little.
- The verifier runs in the agent's container (Harbor shared mode). An agent that replaces core
  system binaries could still defeat the hash checks.
- One repository (click). The pipeline is generic Python + pytest, but only click was run.

Models and tools: Gemini (`gemini-3.1-pro-preview` to write, `gemini-3.8-flash` to review and
as the evaluation agent), Harbor 0.25, Docker. Built with Claude Code (Claude Opus 5.5).
Details: [docs/TECHNICAL.md](docs/TECHNICAL.md).
