# click-task-factory

An automated pipeline that reads a local clone of **pallets/click** at release **8.5.1**
(`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and produces validated
**Harbor 0.25** feature-development task packages.

Innodata AI Hackathon, Track 1 (Coding Task Factory).

```
click clone ──► analyze ──► propose (Gemini) ──► implement (Gemini) ──► verify in Docker ──► mutate ──► review (Gemini) ──► package ──► harbor nop / oracle
                (ast map)    5 categories ×2       patch+tests+spec      F2P / P2P measured   ≥60% killed   no hidden rules     task dir    0.0 / 1.0
                                                         ▲                                                                                    │
                                                         └─────────────── failure feedback (repair loop, max 4 attempts) ◄──────────────────────┘
```

## Requirements

Linux or WSL2 with Docker Engine **and the Compose plugin** (`docker compose version`),
Python ≥ 3.10, git. The pipeline uses only the Python standard library.

## Quick start

```bash
git clone <this repo> click-task-factory && cd click-task-factory
bash scripts/setup.sh                 # installs harbor==0.25.*, clones click next to this repo

# A. Reproduce the committed tasks with NO API key (replays cache/llm/)
python3 -m factory run --llm replay

# B. Generate fresh tasks with Gemini (free tier works)
echo "GEMINI_API_KEY=..." > .env
rm -rf cache/llm && python3 -m factory run

# C. Only run the official validation matrix on the committed packages
python3 -m factory validate tasks/*
# equivalent to, per task:
harbor run -p tasks/<id> -a nop    -k 1 -o jobs --no-delete -y   # expect reward 0.0
harbor run -p tasks/<id> -a oracle -k 1 -o jobs --no-delete -y   # expect reward 1.0
```

### Live dashboard

```bash
python3 -m factory ui          # then open http://127.0.0.1:8765
```

A read-only console that refreshes every 2.5 s. It reads only files the pipeline and Harbor write:

| View | Shows |
|---|---|
| **Overview** | KPI strip, a stage timeline (one bar per gate run, per candidate), and the task table: F2P, P2P, mutants, nop, oracle, real-agent reward |
| **Pipeline log** | `work/pipeline.log`, every stage of every candidate, with line numbers, a filter, "problems only" and follow mode |
| **Proposals** | the 10 Gemini proposals with new identifiers and files |
| **Task** | a stage stepper with durations, then tabs: Overview, Instruction, Tests, Patch (diff), Attempts (problems sent back to Gemini), Agent run (each step: analysis, shell command, terminal output), Logs & artifacts (every file: package, attempt JSON, pytest logs, model responses, Harbor trial logs, verifier output) |

Run it in a second terminal while `factory run` or a `harbor run -a terminus-2 …` job is going.

Options: `-n` categories/tasks (default 5), `--per-category 2` for 10 tasks, `-j` parallel categories (default 3),
`--repo` path to the click clone (default `../click`), `--commit` base commit.

## Outputs

| Path | Content |
|---|---|
| `tasks/<id>/` | Harbor task packages (`instruction.md`, `task.toml`, `environment/`, `solution/`, `tests/`) |
| `reports/run_*.json`, `run_*.md` | per-run report: proposals, rejections, F2P/P2P counts, mutation scores, Harbor rewards, timing |
| `work/<id>/attempt-N.json` | every generation attempt with the measured problems fed back to the model |
| `cache/llm/` | every model response (replay input; also an audit trail) |
| `evidence/` | run of record: `VALIDATION.md`, `INTEGRITY.txt`, Harbor verifier logs per task |

## Task package layout

```
tasks/<id>/
├── instruction.md            # only file the agent sees
├── task.toml                 # [metadata] repo, base_commit (40 chars), license, category, model, counts
├── environment/Dockerfile    # python:3.12-slim + click at base_commit, pinned pytest
├── solution/solve.sh         # git apply solution.patch
├── solution/solution.patch
└── tests/
    ├── test.sh               # restores base tests, adds feature tests, runs full suite, grades
    ├── grade.py              # reward rule (below)
    ├── results_plugin.py     # exact per-node-id outcomes
    ├── test_feature_<id>.py  # new feature tests
    ├── fail_to_pass.json     # SWE-bench style, measured in Docker
    └── pass_to_pass.json     # every base test that passes, measured in Docker
```

Reward: any `pass_to_pass` failure → 0.0; otherwise the share of passing `fail_to_pass` tests.

See [docs/TECHNICAL.md](docs/TECHNICAL.md) for design decisions and validation evidence.
