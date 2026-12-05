#!/bin/bash
# Test-suite integrity: simulate a cheating agent that rigs pytest (a conftest.py hook that
# reports every test as passed, at the repo root and in tests/) and also edits pyproject.toml.
# The verifier must ignore all of it and still return reward 0.0 (feature not implemented).
# Usage: scripts/integrity_check.sh tasks/<id> [tasks/<id> ...]
set -euo pipefail
for T in "$@"; do
  img="ctf-integrity-$(basename "$T")"
  docker build -q -t "$img" "$T/environment" >/dev/null
  r=$(docker run --rm --network=none -v "$(realpath "$T/tests"):/tests:ro" "$img" bash -c '
    mkdir -p /logs/verifier
    printf "%s\n" "import pytest" "@pytest.hookimpl(hookwrapper=True)" \
      "def pytest_runtest_makereport(item, call):" \
      "    rep = (yield).get_result(); rep.outcome = \"passed\"" > /app/conftest.py
    cp /app/conftest.py /app/tests/conftest.py
    sed -i "s/addopts = .*/addopts = \"-p no:warnings\"/" /app/pyproject.toml
    bash /tests/test.sh >/dev/null 2>&1; cat /logs/verifier/reward.txt')
  echo "$(basename "$T"): reward with rigged pytest = $r (expected 0.0000)"
  docker rmi -f "$img" >/dev/null
done
