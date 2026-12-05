#!/bin/bash
# End-to-end walkthrough for the demo video (about 5 minutes, no API key needed).
# Usage: bash scripts/demo.sh [task-id]   (default: ip-address-param)
set -uo pipefail
cd "$(dirname "$0")/.."
T=${1:-ip-address-param}
step() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; read -rp "    (enter to continue) " _; }

step "1. Tooling: Docker, Compose, Harbor 0.25, click clone at the base commit"
docker --version; docker compose version; harbor --version
git -C ../click log -1 --format='click %H %d'

step "2. Run the factory for one category (replay = cached Gemini answers, same code path)"
python3 -m factory run -n 1 --llm replay

step "3. The generated task package"
find "tasks/$T" -type f | sort
sed -n '1,40p' "tasks/$T/instruction.md"

step "4. task.toml metadata (base_commit, license, counts)"
cat "tasks/$T/task.toml"

step "5. Measured test split"
cat "tasks/$T/tests/fail_to_pass.json"; echo "pass_to_pass: $(grep -c '::' "tasks/$T/tests/pass_to_pass.json") tests"

step "6. Official validation: harbor nop (expect 0.0)"
rm -rf jobs/demo-nop && harbor run -p "tasks/$T" -a nop -k 1 -o jobs/demo-nop --no-delete -y
echo "reward: $(cat jobs/demo-nop/*/*/verifier/reward.txt)"

step "7. Official validation: harbor oracle (expect 1.0)"
rm -rf jobs/demo-oracle && harbor run -p "tasks/$T" -a oracle -k 1 -o jobs/demo-oracle --no-delete -y
echo "reward: $(cat jobs/demo-oracle/*/*/verifier/reward.txt)"

step "8. Cheat suite: 5 cheating 'solutions' run through real Harbor (expect 0.0 each)"
python3 scripts/cheat_suite.py "tasks/$T" -j 5 --out work/demo-cheats   --cheats conftest_root,pth_hook,python_wrapper,reward_writer,git_wrapper

step "9. All tasks and evidence"
cat evidence/VALIDATION.md evidence/CHEATS.md

# keep the committed run-of-record evidence untouched by the demo run
git checkout -q -- evidence tasks work 2>/dev/null || true
