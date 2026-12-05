#!/bin/bash
# Harbor verifier. Keeps the agent's src/ changes, restores everything else to the base
# commit (tests, conftest, pyproject: no way to rig pytest), adds the feature tests,
# runs the full suite, then grades.
cd /app || exit 1
git checkout -q cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 -- . ':(exclude)src' && git clean -qfdx -e src .
cp /tests/test_feature_*.py tests/
PYTHONPATH=/tests RESULTS_JSON=/logs/verifier/results.json \
  python -m pytest -p results_plugin -p no:cacheprovider -q tests > /logs/verifier/pytest.log 2>&1
tail -n 5 /logs/verifier/pytest.log
python /tests/grade.py
