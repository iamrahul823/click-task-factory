"""Build one cached proposal (by id) into a gated, measured task. Reaches the 5th task.

Used to rebuild regex-param-type (category A, the genuinely hard feature lost when the
previous full run's output was deleted before it was backed up).
"""

import json
import sys
from pathlib import Path

from factory import llm, pipeline, sandbox

AGENT, MODEL, K = "terminus-2", "anthropic/claude-sonnet-4-6", 2
ROOT = pipeline.ROOT


def main(target):
    llm.MODE = "live"
    prop = next(p for p in json.load(open(ROOT / "cache/llm/propose.json"))["response"]["proposals"]
                if p["id"].lower().replace("_", "-") == target or p["id"] == target)
    import re
    prop["id"] = re.sub(r"[^a-z0-9-]", "", prop["id"].lower())[:40]
    print(f"building {prop['id']} (cat {prop['category']}): {prop['title']}", flush=True)

    repo = pipeline.Repo("../click", "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1")
    image = sandbox.build(repo.commit, repo.tag)
    base, _ = sandbox.run(image)
    baseline = sorted(t for t, v in base.items() if v == "passed")
    print(f"baseline: {len(baseline)} passing", flush=True)

    res = pipeline.build_task(repo, image, baseline, prop, lambda m: print(m, flush=True))
    if res["status"] != "built":
        print(f"REJECTED in build: {res.get('last_problems')}", flush=True)
        sys.exit(1)
    tdir = ROOT / "tasks" / prop["id"]
    hv = pipeline.validate_task(tdir, ROOT / "work" / prop["id"] / "harbor", print)
    print(f"nop/oracle: {hv}", flush=True)
    if not hv["valid"]:
        print("REJECTED: nop/oracle invalid", flush=True)
        sys.exit(1)
    sr = pipeline.solve_rate(tdir, ROOT / "work" / prop["id"] / "harbor", AGENT, MODEL, K, print)
    pipeline.restamp_difficulty(tdir, sr)
    print(f"DIFFICULTY: solved {sr['solved']}/{sr['rollouts']} rate={sr['solve_rate']} "
          f"-> {pipeline.difficulty_of(sr['solve_rate'])}", flush=True)
    import shutil, time
    bk = Path("/tmp") / f"build_one_{int(time.time())}" / prop["id"]
    shutil.copytree(tdir, bk)
    print(f"backed up -> {bk}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "regex-param-type")
