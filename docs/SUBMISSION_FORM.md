# Submission form text (Hack2Skill)

## Challenge
Track 1: Coding Task Factory

## Prototype Brief (≤1024 chars, this text: 934)
click-task-factory turns pallets/click 8.5.1 (cf19179e) into validated Harbor 0.25 feature tasks. It maps click's API with ast and asks Gemini for features in 5 behaviour categories; ideas whose names exist are rejected. Gemini writes spec, patch and tests; nothing is trusted. In Docker the factory measures fail_to_pass/pass_to_pass (2434 base tests), runs mutation testing (90% of code mutants caught), has a second model check for unstated rules, then runs harbor nop (0.0) and oracle (1.0). Failures go back to Gemini (repair loop). Result: 10/10 valid tasks, 0 hand edits. Extra checks: 0/76 feature tests pass on click main (features are new); a 10-cheat suite through real Harbor found 7 holes in our first verifier, now 0/100 cheat runs score; a real agent (terminus-2 + Gemini) solved 5/5, so specs are complete but tasks are easy. Replay mode rebuilds everything with no API key; a live dashboard shows every stage and log.

## Technology Stack (≤1024 chars, this text: 819)
Pipeline: Python 3.12, standard library only (ast, difflib, urllib, concurrent.futures), unittest + GitHub Actions CI. Task framework: Harbor 0.25.0 (nop, oracle and terminus-2 agents, Docker Compose environments). Target: pallets/click 8.5.1, pytest 9.0.2 pinned, python:3.12-slim pinned by digest. Models: Google Gemini API (gemini-3.1-pro-preview for proposals, patches and tests; gemini-3.8-flash for fairness review and as the evaluation agent; automatic fallback on quota). Infra: Docker Engine + Compose v2 on WSL2 Ubuntu 24.04, git. Validation: pytest results plugin for exact per-test outcomes, mutation testing, hardened verifier (process sweep, hash-checked restore and toolchain), 10-cheat suite, upstream-main check. Dashboard: stdlib http.server + vanilla JS. Dev assistant: Claude Code (Claude Opus 5.5).

## GitHub Public Repository Link
https://github.com/iamrahul823/click-task-factory

## Demo Video Link
(YouTube, unlisted: add after upload)

## Deck
DRISTI_click-task-factory.pdf (≤5 MB)
