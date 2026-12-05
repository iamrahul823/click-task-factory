# Submission form text (Hack2Skill)

## Challenge
Track 1: Coding Task Factory

## Prototype Brief (≤1024 chars)
click-task-factory is an automated pipeline that turns pallets/click (tag 8.5.1, cf19179e) into validated Harbor 0.25 feature-development tasks. It maps click's public API with ast, asks Gemini for features across 5 behaviour categories (param types, command structure, parameter interaction, help output, runtime utilities) and rejects any idea whose identifiers already exist. For each idea Gemini writes the spec, a search/replace patch and pytest tests. Nothing is trusted: in Docker the pipeline measures fail_to_pass/pass_to_pass (2434 base tests), runs mutation testing, has a second model check that every tested rule is stated in instruction.md, then runs harbor nop (0.0) and oracle (1.0). Failures go back to the model (repair loop). Result: 10/10 tasks valid, 0 hand edits. Every model answer is cached, so judges can replay the whole run without an API key.

## Technology Stack (≤1024 chars)
Pipeline: Python 3.12, standard library only (ast, difflib, urllib, concurrent.futures). Task framework: Harbor 0.25.0 (nop and oracle agents, Docker Compose environments). Target repo: pallets/click 8.5.1, pytest 9.0.2 (pinned from uv.lock), python:3.12-slim images. Model: Google Gemini API (gemini-3.1-pro-preview for proposals, patches and tests; gemini-3.8-flash for fairness review; automatic fallback on quota). Infra: Docker Engine + Compose v2 on WSL2 Ubuntu 24.04, git. Validation: custom 18-line pytest plugin for exact per-test outcomes, mechanical mutation testing, verifier hardening (restores everything except src/ before grading), integrity check against a pytest-rigging agent. Dev assistant: Claude Code (Claude Opus 5.5).
