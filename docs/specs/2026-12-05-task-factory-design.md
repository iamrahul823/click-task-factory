# Click Task Factory — Design (Innodata AI Hackathon, Track 1)

Date: 2026-12-05. Deadline: 2026-12-06 23:55 IST.

## Goal
An automated pipeline that reads a local clone of `pallets/click` at tag `8.5.1`
(`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and produces Harbor 0.25.x task
packages for **feature development** (no bug fixes). It must yield at least 5
validated, substantively different tasks, each passing the validation matrix:
`nop` → reward 0.0, `oracle` → reward 1.0.

## Pipeline stages
`factory run` executes these stages for each task; each stage writes artifacts to
`work/<task_id>/` so any stage can be re-run alone.

1. **analyze**: deterministic. Walks `src/click/` with `ast` and builds a repo
   map: public classes, functions, ParamTypes, Command/Group/Context methods,
   and the test files that exercise each module. Runs the baseline test suite
   once in Docker and records the passing test IDs (`baseline.json`).
2. **propose** (LLM): given the repo map and a **variation matrix** of feature
   categories, the model proposes one feature per category:
   - A. a new parameter type (a parsing/conversion rule)
   - B. a command/group structure behaviour (dispatch or lookup)
   - C. a cross-parameter interaction rule (constraint validation)
   - D. help/usage output behaviour (formatting rule)
   - E. a runtime/testing utility behaviour (CliRunner, context, env vars)

   A proposal is rejected if it exists upstream (grep the base tree and a
   hard-coded list of known upstream click APIs), is a bug fix, or overlaps
   another accepted proposal (category already used, or Jaccard > 0.5 on the
   touched symbols).
3. **implement** (LLM): for one proposal the model writes
   (a) `instruction.md`, a complete spec with an exact public API, rules,
   error messages and examples; (b) the reference patch, as full replacement
   file contents (more reliable than model-written diffs), turned into a
   `git diff` by the pipeline; (c) the feature tests, a new
   `tests/test_feature_<id>.py`.
4. **package**: deterministic. Writes the Harbor task folder:
   - `environment/Dockerfile`: `python:3.12-slim`, git clone of click at the
     base commit, `pip install -e . pytest`; no network at test time.
   - `solution/solve.sh` + `solution/solution.patch`: applies the patch with
     `git apply`.
   - `tests/test.sh`: copies the feature test in, runs pytest with JUnit XML,
     then `tests/grade.py` computes the reward per the hackathon rule (any
     pass_to_pass failure gives 0.0; otherwise the passing fraction of
     fail_to_pass) and writes `/logs/verifier/reward.txt`.
   - `tests/fail_to_pass.json` and `tests/pass_to_pass.json` (SWE-bench style,
     pytest node IDs).
   - `task.toml`: Harbor schema 1.4, with `[metadata]` repo, base_commit,
     base_tag, license (BSD-3-Clause), category, and the generator model.
5. **validate**: deterministic and authoritative. Builds the image and runs
   pytest before and after the patch to *measure* F2P and P2P (the model's
   claims are never trusted):
   - F2P = feature tests that fail before and pass after. There must be at
     least 3, and every feature test must be in F2P.
   - P2P = the base tests passing both before and after.
   - Then the real `harbor run -a nop` (expects 0.0) and `harbor run -a oracle`
     (expects 1.0).
6. **mutate**: deterministic plus LLM. Applies at least 3 deliberately broken
   variants of the reference patch (the LLM writes semantic mutants, and the
   pipeline adds mechanical ones: flip comparisons, drop a branch, return
   early). At least one feature test must fail for every mutant. Results go to
   `mutation.json`.
7. **repair loop**: if step 5 or 6 fails, the failure log goes back to the LLM,
   up to N=3 attempts, then the task is rejected. Every repair is logged to
   `work/<id>/repairs.log`; this is the "documented fixes" evidence.

Only tasks passing 5 and 6 are copied to `tasks/<task_id>/`. A run report
(`reports/run_<ts>.md` + JSON) records per-stage timing, rewards, F2P/P2P
counts, the mutation kill rate and rejections.

## LLM layer
`llm.py` exposes one interface, `complete(prompt, schema) -> json`, with
providers:
- `gemini` (default; Google Gemini API free tier; key in `GEMINI_API_KEY`)
- `claude-cli` (`claude -p`, headless Claude Code)
- `replay`: reads cached responses from `cache/llm/<sha>.json`. Every live
  response is cached, so judges can re-run the whole pipeline with no key and
  get the same output.

## Repeatability
- `make setup` (or `scripts/setup.sh`) installs harbor 0.25.*, clones click at
  the pinned commit, and checks Docker.
- `factory run --llm replay` reproduces the committed tasks end to end.
- `factory validate tasks/*` runs only the Harbor nop/oracle matrix on the
  committed packages.

## Deliverables mapping
- Runnable source: this repo + README.
- Sample outputs: `tasks/` (5+ packages, tagged with the base commit).
- Validation evidence: `evidence/` holding Harbor job logs, reward tables,
  mutation results and the repairs log.
- Technical explanation: `docs/TECHNICAL.md`.
- Demo video + PDF deck: produced last.

## Rules carried over from earlier task-authoring work
- Every behaviour tested must be stated in `instruction.md`, including exact
  names, signatures and error text. There are no hidden rules.
- Tests target the public API, not private helpers, so any correct
  implementation passes.
- Prove by running: F2P/P2P are measured, never declared.

## Out of scope
A web UI, multi-repo support, and tasks needing network access or credentials.
