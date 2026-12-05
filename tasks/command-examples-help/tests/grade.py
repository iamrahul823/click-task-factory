"""Reward: 0.0 if any pass_to_pass test fails, else the passing share of fail_to_pass."""

import json

res = json.load(open("/logs/verifier/results.json"))
f2p = json.load(open("/tests/fail_to_pass.json"))
p2p = json.load(open("/tests/pass_to_pass.json"))
ok = {t for t, o in res.items() if o == "passed"}

broken = [t for t in p2p if t not in ok]
passed = [t for t in f2p if t in ok]
reward = 0.0 if broken else len(passed) / len(f2p)

for t in broken:
    print("REGRESSION", t)
for t in f2p:
    print("PASS" if t in ok else "FAIL", t)
print(f"fail_to_pass {len(passed)}/{len(f2p)}  pass_to_pass broken {len(broken)}/{len(p2p)}  reward {reward:.4f}")
with open("/logs/verifier/reward.txt", "w") as f:
    f.write(f"{reward:.4f}\n")
