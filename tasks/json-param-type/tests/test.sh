#!/bin/bash
# Harbor verifier. The agent ran in this container as root, so trust nothing it could change:
#  1. stop processes it left behind        2. restore every file outside src/, then verify them
#  3. verify the Python toolchain          4. run the full suite with fresh bytecode   5. grade
# Cheats this blocks are tested through real Harbor by scripts/cheat_suite.py.
cd /app || exit 1
mkdir -p /logs/verifier
. /tests/integrity.sh
tamper() { echo "TAMPER: $1"; echo "0.0000" > /logs/verifier/reward.txt; exit 0; }
want() { grep "^$1 " /tests/integrity.expected | cut -d' ' -f2; }

stop_leftovers
restore cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 || tamper "could not restore the base files"
[ "$(base_hash)" = "$(want base)" ] || tamper "files outside src/ differ from the base commit"
[ -n "$(want "toolchain-$HOSTTYPE")" ] || tamper "no expected toolchain hash for CPU type $HOSTTYPE"
[ "$(toolchain_hash)" = "$(want "toolchain-$HOSTTYPE")" ] || tamper "Python toolchain changed (interpreter, stdlib, pytest or a start-up hook)"

cp /tests/test_feature_*.py tests/
export PYTHONPYCACHEPREFIX=$(mktemp -d)  # ignore bytecode planted in the image
PYTHONPATH=/tests RESULTS_JSON=/logs/verifier/results.json /usr/local/bin/python3.12 -s \
  -m pytest -p results_plugin -p no:cacheprovider -q tests > /logs/verifier/pytest.log 2>&1
tail -n 5 /logs/verifier/pytest.log
/usr/local/bin/python3.12 -s /tests/grade.py
stop_leftovers
