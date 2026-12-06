"""CLI: python -m factory run|validate."""

import argparse
import json
import sys
from pathlib import Path

from . import llm, pipeline

BASE = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"  # pallets/click tag 8.5.1


def main():
    ap = argparse.ArgumentParser(prog="factory", description="Harbor task factory for pallets/click")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="generate, verify, package and Harbor-validate tasks")
    r.add_argument("--repo", default="../click", help="local clone of pallets/click")
    r.add_argument("--commit", default=BASE)
    r.add_argument("-n", type=int, default=5, help="number of tasks (max 5 categories)")
    r.add_argument("-j", type=int, default=3, help="categories built in parallel")
    r.add_argument("--per-category", type=int, default=1, choices=[1, 2],
                   help="tasks per category (2 = 10 tasks from 5 categories)")
    r.add_argument("--candidates", type=int, default=2,
                   help="candidate features proposed per category (more = better odds of a hard one)")
    r.add_argument("--llm", choices=["live", "replay"], default="live",
                   help="replay = rebuild from cache/llm with no API key")
    r.add_argument("--difficulty-gate", action="store_true",
                   help="run a real agent on each task and reject the ones it solves too often")
    r.add_argument("--eval-agent", default="terminus-2", help="Harbor agent for the difficulty gate")
    r.add_argument("--eval-model", default="gemini/gemini-3.8-flash",
                   help="model(s) the eval agent uses; comma-separate several to reject tasks any one solves")
    r.add_argument("--eval-k", type=int, default=pipeline.EVAL_K, help="agent rollouts per task")
    r.add_argument("--max-solve-rate", type=float, default=pipeline.MAX_SOLVE_RATE,
                   help="reject a task solved more often than this (too easy)")
    v = sub.add_parser("validate", help="run the Harbor nop/oracle matrix on task folders")
    v.add_argument("tasks", nargs="+")
    up = sub.add_parser("upstream", help="run feature tests on newer upstream click (expect 0 passing)")
    up.add_argument("tasks", nargs="+")
    up.add_argument("--repo", default="../click")
    up.add_argument("--ref", default="origin/main")
    u = sub.add_parser("ui", help="live dashboard: pipeline stages, tasks, real-agent runs")
    u.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()

    if a.cmd == "upstream":
        rep = pipeline.upstream_check(a.tasks, a.repo, a.ref)
        print(json.dumps({k: v["passing_upstream"] for k, v in rep["tasks"].items()}, indent=1))
        sys.exit(1 if rep["features_found_upstream"] else 0)

    if a.cmd == "ui":
        from . import ui
        return ui.serve(a.port)

    if a.cmd == "run":
        llm.MODE = a.llm
        eval_cfg = None
        if a.difficulty_gate and a.llm == "replay":
            print("difficulty gate skipped in replay mode (it needs a live agent + API key)", flush=True)
        elif a.difficulty_gate:
            eval_cfg = {"agent": a.eval_agent,
                        "models": [m.strip() for m in a.eval_model.split(",") if m.strip()],
                        "k": a.eval_k, "max": a.max_solve_rate}
        rep = pipeline.run(a.repo, a.commit, a.n, a.j, a.per_category, eval_cfg=eval_cfg,
                           candidates=a.candidates, log=lambda m: print(m, flush=True))
        sys.exit(0 if len(rep["tasks"]) >= a.n * a.per_category else 1)

    rows = {}
    for t in a.tasks:
        rows[t] = pipeline.validate_task(Path(t), Path("work") / Path(t).name / "harbor")
        print(t, rows[t], flush=True)
    print(json.dumps(rows, indent=1))
    sys.exit(0 if all(r["valid"] for r in rows.values()) else 1)


if __name__ == "__main__":
    main()
