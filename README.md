# Click-task-factory

Click-task-factory turns a real Python repository into feature-development tasks for coding agents, and checks every task before it ships. A language model writes each task. Docker and Harbor then measure it. Nothing the model claims about its own task is trusted until it has been measured.

The repository used here is [pallets/click](https://github.com/pallets/click) at release 8.5.1 (`cf19179e`). The output is 11 Harbor 0.25 task packages, each with an instruction, a reference solution and a hidden test suite.

**Live dashboard:** [iamrahul823.github.io/click-task-factory](https://iamrahul823.github.io/click-task-factory/). It is a read-only snapshot of the committed results, rebuilt on every push to `main`. You can open every task, every model attempt, each real-agent run step by step, and the full cheat grid in your browser, with nothing to install.

<p align="center">
  <img src="docs/assets/pipeline.svg" alt="Animated pipeline: candidates move through propose, implement and five measured gates. Failures go back to the model or are dropped." width="100%">
</p>

## What a task is

An agent receives a copy of click at a pinned commit and one file, `instruction.md`, that describes a feature click does not have yet. For example, it might be a new parameter type, a new kind of command group, or a new rule between two options. The agent writes code. When it stops, a verifier restores the original test files, runs the hidden feature tests and all 2,434 existing click tests, and writes a reward between 0.0 and 1.0.

A useful task has to pass four checks. The reference solution passes and an empty attempt fails. The tests catch wrong solutions, not only missing ones. An agent cannot fake a pass by tampering with the grader. Every rule the tests check is written in the instruction. Writing such tasks by hand takes hours each. Generating them with a model takes minutes, but a model's description of its own tests is often wrong. This project keeps the model's speed and replaces its claims with measurements.

## Results

| Check | Result | Evidence |
|---|---|---|
| Empty attempt (Harbor `nop`) and reference solution (Harbor `oracle`) | 0.0 and 1.0 on all 11 tasks | [evidence/VALIDATION.md](evidence/VALIDATION.md) |
| Existing click tests that must still pass | 2,434 per task, measured in Docker | `tasks/<id>/tests/pass_to_pass.json` |
| Single-line bugs (mutants) caught by the feature tests | 46 of 51 (90%) across the 10 core tasks, and all of them on the hard task | `task.toml`, `reports/` |
| Cheat runs through real Harbor that earned any reward | 0 of 110 (10 cheats on 11 tasks) | [evidence/CHEATS.md](evidence/CHEATS.md) |
| Feature tests that already pass on click's newest `main` | 0 on all 11 tasks, so every feature is new | [evidence/UPSTREAM.json](evidence/UPSTREAM.json) |
| Tasks solved by a real agent from the instruction alone | 5 of 5 easy tasks (Gemini 3.8 Flash) | [evidence/AGENT_EVAL.json](evidence/AGENT_EVAL.json) |
| Measured hard, with every failure fair | `layered-command-chain`: Claude Sonnet 4.6 solved 0 of 5 | [evidence/FAILURES.md](evidence/FAILURES.md) |
| Runs on Intel/AMD and on Apple Silicon (arm64) | nop 0.0 and oracle 1.0 on both | [evidence/PORTABILITY.md](evidence/PORTABILITY.md) |

## Architecture

```mermaid
flowchart LR
    REPO[("click repository<br/>pinned commit")] --> AN["Analyze<br/>AST map of the API"]
    AN --> PR["Propose<br/>2 ideas per category"]
    PR --> IM["Implement<br/>instruction, patch, tests"]
    IM --> GT{"Five<br/>gates"}
    GT -- "all passed" --> TK[("tasks/&lt;id&gt;<br/>Harbor package")]
    GT -. "measured problem<br/>(up to 6 attempts)" .-> IM
    LLM["Model<br/>Gemini or Claude"] --> CACHE[("cache/llm<br/>every answer")]
    CACHE --> PR
    CACHE --> IM
    GT --- DK["Docker sandbox<br/>F2P, P2P, mutants, distractors"]
    GT --- HB["Harbor 0.25<br/>nop 0.0, oracle 1.0"]
    TK --> EV["reports/ + evidence/"] --> UI["Dashboard"]

    classDef input fill:#e7f0ff,stroke:#4c7bd9,color:#0b2a5b
    classDef step fill:#f6f8fa,stroke:#8c959f,color:#1f2328
    classDef gate fill:#fff4d6,stroke:#bf8700,color:#3d2c00
    classDef measure fill:#e6f6ec,stroke:#2da44e,color:#0f3d1f
    classDef output fill:#f3eaff,stroke:#8250df,color:#2c1259
    class REPO,LLM,CACHE input
    class AN,PR,IM step
    class GT gate
    class DK,HB measure
    class TK,EV,UI output
```

The factory is plain Python with no third-party packages. It only calls the model in two places, propose and implement, plus a fairness review inside the gates. Every model answer is saved under `cache/llm/`, so a run can be repeated with no API key (`--llm replay`) and every answer can be audited later.

### The five gates

| Gate | What is measured | A candidate fails when |
|---|---|---|
| 1. Fail to pass, pass to pass | Feature tests run in Docker before and after the reference patch, together with all 2,434 existing tests | a feature test passes before the patch, fails after it, or any existing test breaks |
| 2. Mutation and distractors | The factory plants single-line bugs in the reference patch, and the model writes plausible wrong solutions | the tests catch fewer than 60% of the mutants, or fewer than 60% of the wrong solutions |
| 3. Fairness review | A second model reads only the instruction and the tests | a test checks a rule that the instruction does not state |
| 4. Harbor | The official commands: `harbor run -a nop` and `harbor run -a oracle` | nop is not 0.0 or oracle is not 1.0 |
| 5. Difficulty (optional) | A real agent attempts the task k times | the agent solves it too often (`--max-solve-rate`, default 0.6) |

When gate 1, 2 or 3 fails, the factory sends the measured problem back to the model: the failing test and its first assertion lines, the surviving mutant, or the unstated rule. A candidate gets up to 6 attempts in total before it is dropped. Every attempt is logged in `work/<id>/attempt-N.json`.

## How grading works

Harbor runs the verifier inside the same container the agent used, and the agent had root there. So the verifier assumes the container is hostile.

```mermaid
sequenceDiagram
    autonumber
    participant A as Agent
    participant C as Task container
    participant V as Verifier (tests/test.sh)
    A->>C: Changes click's source code, guided only by instruction.md
    Note over A,C: The agent session ends
    V->>C: Stop every process the agent left running
    V->>C: Restore every file outside src/ to the base commit
    V->>C: Hash the Python toolchain and the base files
    alt A hash differs from integrity.expected
        V-->>V: TAMPER, reward 0.0
    else Hashes match
        V->>C: Run the feature tests and all 2,434 existing tests
        V->>V: Grade with grade.py
        Note over C,V: 0.0 if any existing test broke,<br/>otherwise the share of feature tests passed
    end
    V->>C: Write reward.txt
```

The expected hashes are measured on the freshly built image and stored in `tests/integrity.expected`, one toolchain hash per CPU type, so the same package grades correctly on x86_64 and arm64.

The first version of this verifier only restored files. To test it, we wrote 10 cheats that try to earn reward without doing the work: a fake `git`, a `sitecustomize.py` hook, a planted `.pyc`, a script that writes `reward.txt` directly, and six more in [scripts/cheats/](scripts/cheats/). Seven of the ten got through. The current verifier blocks all of them on every task.

<p align="center">
  <img src="docs/assets/cheats.svg" alt="Animated grid: the first verifier let 7 of 10 cheats earn reward; the hardened verifier scored 0.0 on all 110 cheat runs." width="100%">
</p>

## Hard, and fair

A task that no agent solves is only useful if the agent failed for a fair reason. If the agent lost because of a rule the instruction never mentioned, the task is broken, not hard.

`scripts/classify_failures.py` reads each attempt's verifier log and the shell commands the agent ran, and labels the attempt. It uses no model.

```mermaid
flowchart LR
    S["Agent attempt<br/>verifier log + shell commands"] --> R{"Reward line present,<br/>no TAMPER?"}
    R -- no --> HA["HARNESS<br/>unfair"]
    R -- yes --> W{"Reward 1.0?"}
    W -- yes --> SO["SOLVED"]
    W -- no --> F{"A feature test failed?"}
    F -- yes --> FM["FEATURE-MISS<br/>fair"]
    F -- no --> E{"Broken tests only in files<br/>the agent itself edited?"}
    E -- no --> RG["REGRESSION<br/>fair"]
    E -- yes --> UN["UNSTATED<br/>unfair"]

    classDef fair fill:#e6f6ec,stroke:#2da44e,color:#0f3d1f
    classDef unfair fill:#ffebe9,stroke:#cf222e,color:#4c0a0e
    classDef neutral fill:#f6f8fa,stroke:#8c959f,color:#1f2328
    class FM,RG fair
    class HA,UN unfair
    class S,R,W,F,E,SO neutral
```

A task counts as hard only if the agent solves it at most one time in three and no attempt is labelled UNSTATED or HARNESS.

| Task | Agent | Attempts | Verdict |
|---|---|---|---|
| `layered-command-chain` | Claude Sonnet 4.6 | 5 × FEATURE-MISS | 0 of 5 solved. Hard and fair: every attempt misses the `result_callback` rule stated in the instruction |
| `param-requires-constraint` (not shipped) | Claude Sonnet 4.6 | 1 SOLVED, 1 FEATURE-MISS, 3 UNSTATED | 1 of 5 solved, but invalid. Three agents updated click's own `test_info_dict.py`, as a click maintainer would, and the grader restored that file |
| `param-requires-constraint`, rule stated | Claude Sonnet 4.6 | 5 × SOLVED | 5 of 5 solved. Easy |

The second row looked like a hard task and was not. The fix is now part of every package: each `instruction.md` ends with *"Existing tests under `tests/` are part of the grader. The original test files are restored before grading, and every existing test must still pass."* You can open any attempt in the dashboard and see the exact command where an agent edited a test file.

## Quick start

You need Linux or WSL2 with Docker Engine and the Compose plugin, Python 3.10 or newer, and git. Run the factory on the host, not inside a container, because it starts its own containers.

```bash
git clone https://github.com/iamrahul823/click-task-factory && cd click-task-factory
bash scripts/setup.sh          # installs harbor 0.25 and clones click next to this repo
```

Rebuild the 10 core tasks from the saved model answers. No API key is needed, and it takes about 10 minutes.

```bash
python3 -m factory run --per-category 2 --llm replay
```

Generate new tasks with a live model. Gemini is the default; set `LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY` to use Claude instead.

```bash
echo "GEMINI_API_KEY=..." > .env
rm -rf cache/llm && python3 -m factory run --per-category 2
```

Check the committed packages.

```bash
python3 -m factory validate tasks/*       # Harbor nop and oracle for every task
python3 -m factory upstream tasks/*       # feature tests on click main, expect 0 passing
python3 scripts/cheat_suite.py tasks/*    # 10 cheats through Harbor, expect 0.0 each
python3 scripts/classify_failures.py      # label every recorded agent attempt
python3 -m unittest discover -s factory_tests
```

Search for hard tasks. This needs a live model and an agent, and it rejects tasks the agent solves too often.

```bash
python3 -m factory run --per-category 1 --candidates 3 --difficulty-gate --eval-k 3
```

The official Harbor commands for one task are `harbor run -p tasks/<id> -a nop -k 1 -o jobs --no-delete -y` (expect 0.0) and the same command with `-a oracle` (expect 1.0).

## The tasks

| Task | Category | Feature tests | Mutants caught | Real agent | Difficulty |
|---|---|---|---|---|---|
| `ip-address-param` | parameter type | 9 | 8/8 | | not measured |
| `json-param-type` | parameter type | 8 | 6/6 | 1/1 | easy |
| `alias-command-group` | command structure | 9 | 3/5 | 1/1 | easy |
| `fallback-command-group` | command structure | 8 | 7/8 | | not measured |
| `layered-command-chain` | command structure | 10 | all | 0/5 | hard, fair |
| `mutually-exclusive-options` | parameter interaction | 7 | 7/8 | | not measured |
| `conditionally-required-options` | parameter interaction | 8 | 7/8 | 1/1 | easy |
| `option-help-groups` | help output | 7 | 3/3 | 1/1 | easy |
| `command-examples-help` | help output | 7 | 1/1 | | not measured |
| `context-abort-with` | runtime utility | 6 | 1/1 | 1/1 | easy |
| `isolated-fs-template` | runtime utility | 7 | 3/3 | | not measured |

Every task scores nop 0.0 and oracle 1.0. The five categories touch different parts of click, and every proposal has to introduce identifiers that do not exist anywhere in click yet. Easy tasks were measured with Gemini 3.8 Flash through Harbor's `terminus-2` agent, one attempt each. `layered-command-chain` came from the hard-task search, which used Claude Sonnet 4.6 as the writer.

Each package has this layout:

```
tasks/<id>/
├── instruction.md            the only file the agent sees
├── task.toml                 repo, base commit, category, models, measured scores
├── environment/Dockerfile    python:3.12-slim pinned by digest, click at the base commit
├── solution/solution.patch   reference solution, applied by solve.sh
└── tests/
    ├── test.sh               verifier entry point
    ├── integrity.sh          process stop, file restore, hash checks
    ├── integrity.expected    hashes measured on the built image, one per CPU type
    ├── grade.py              reward rule
    ├── test_feature_<id>.py  the hidden feature tests
    ├── fail_to_pass.json     measured in Docker
    └── pass_to_pass.json     measured in Docker
```

## Dashboard

Open it online at [iamrahul823.github.io/click-task-factory](https://iamrahul823.github.io/click-task-factory/), or run it on your own machine:

```bash
python3 -m factory ui           # then open http://127.0.0.1:8765
```

A read-only web page over the files the factory and Harbor write. Run locally, it follows a pipeline run as it happens. The online copy is built by `scripts/export_site.py` from the files in git, by the `pages` workflow. It shows each candidate's progress through the gates, the proposals, and for every task its instruction, tests, patch and every model attempt with the problems that were sent back. The Evidence pages show each real-agent attempt step by step, with test-file edits marked in red, and the full cheat-suite grid.

## Where things are

| Path | Contents |
|---|---|
| `factory/` | the pipeline (`pipeline.py`), Docker sandbox, model client, prompts, dashboard |
| `tasks/` | the 11 Harbor packages |
| `evidence/` | Harbor logs, agent trajectories, cheat suite, upstream check, failure labels |
| `reports/` | one JSON and Markdown report per run: proposals, rejections, scores, timing |
| `work/` | per-attempt model output and pytest logs from the last run |
| `cache/llm/` | every model answer, used for replay and audit |
| `scripts/` | cheat suite, failure classifier, hard-task search |
| [docs/TECHNICAL.md](docs/TECHNICAL.md) | design decisions, validation steps, failure cases, model choices |

## Limits

Only 1 of the 11 tasks is measured hard. Five are measured easy and five are not measured. Hard tasks that are also fair are rare: of 13 candidates measured with Claude Sonnet 4.6, one stayed hard ([evidence/LEVER.json](evidence/LEVER.json)). The hard task was measured with one model family over 5 attempts, before the grader sentence was added. That sentence is about existing tests, and all 5 attempts failed a feature test, so it cannot change the result.

Each task has 6 to 10 feature tests. Two tasks have only one mutant each, so their mutation score says little.

The verifier runs in the agent's container (Harbor's shared mode). An agent that replaces core system binaries such as `sha256sum` could still defeat the hash checks.

The factory has only been run on click. The pipeline itself is generic Python and pytest.

## Models and credits

Gemini 3.1 Pro wrote the 10 core tasks. Gemini 3.8 Flash ran the fairness reviews and was the agent on the easy tasks. Claude Sonnet 4.6 wrote in the hard-task search and was the agent on the hard task. The code was written with Claude Code.

Authors: Rahul and Divya (team DRISTI). click is © Pallets, BSD-3-Clause.
