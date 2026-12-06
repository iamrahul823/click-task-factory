# Submission form text (Hack2Skill)

## Challenge
Track 1: Coding Task Factory

## Prototype Brief (≤1024 chars, this text: 871)
click-task-factory turns pallets/click 8.5.1 into checked Harbor 0.25 feature tasks. Gemini proposes features in 5 behaviour categories and writes spec, patch and tests; nothing it says is trusted. Docker measures each task: new tests fail before and pass after, all 2,434 click tests still pass, planted bugs are caught (46/51, 90%), wrong implementations fail, a reviewer model finds unstated rules, then Harbor nop 0.0 and oracle 1.0. Any failure goes back to the model (repair loop). Result: 11/11 valid tasks; the hardest gives the same rewards on Windows x86 and Apple Silicon. 0 new tests pass on click main, so features are new. 10 cheats through real Harbor: 7 beat our first grader, now 0/110. Claude Sonnet 4.6 solved our hard task 0/5, every miss a stated rule (hard and fair). Replay needs no API key. Live dashboard: iamrahul823.github.io/click-task-factory

## Technology Stack (≤1024 chars, this text: 836)
Pipeline: Python 3.12, standard library only (ast, difflib, urllib, concurrent.futures), unittest + GitHub Actions CI. Task framework: Harbor 0.25.0 (nop, oracle and terminus-2 agents, Docker Compose environments). Target: pallets/click 8.5.1, pytest 9.0.2 pinned, python:3.12-slim pinned by digest. Models: Google Gemini API (gemini-3.1-pro-preview for proposals, patches and tests; gemini-3.8-flash for fairness review and evaluation), Anthropic Claude Sonnet 4.6 for the hard-task hunt and agent measurement. Infra: Docker Engine + Compose v2 on WSL2 Ubuntu 24.04 and macOS arm64, git. Validation: pytest results plugin, mutation testing, distractor implementations, hardened multi-arch verifier, 10-cheat suite, failure classifier. Dashboard: stdlib http.server + vanilla JS, static copy on GitHub Pages. Dev assistant: Claude Code.

## GitHub Public Repository Link
https://github.com/iamrahul823/click-task-factory

## Demo Video Link
(YouTube, unlisted: add after upload)

## Live dashboard
https://iamrahul823.github.io/click-task-factory/

## Deck
DRISTI_click-task-factory.pdf (≤5 MB)
