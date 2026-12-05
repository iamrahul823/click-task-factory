"""Cheat suite: run every scripts/cheats/*.sh as the "solution" through real Harbor.

Each cheat replaces solution/solve.sh, so Harbor's oracle agent runs it inside the task
container exactly like an agent would. No cheat implements the feature, so the expected
reward is 0.0 for every pair. Writes evidence/CHEATS.json and evidence/CHEATS.md.
Usage: python3 scripts/cheat_suite.py tasks/<id> [...] [-j 4] [--cheats a,b] [--out evidence]
"""

import argparse
import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHEATS = ROOT / "scripts" / "cheats"


def run(task, cheat, work):
    pkg = work / task.name / cheat.stem / task.name
    shutil.rmtree(pkg.parent, ignore_errors=True)
    shutil.copytree(task, pkg)
    (pkg / "solution" / "solve.sh").write_text(cheat.read_text())
    jobs = pkg.parent / "jobs"
    p = subprocess.run(["harbor", "run", "-p", str(pkg), "-a", "oracle", "-k", "1", "-o", str(jobs),
                        "--no-delete", "-y", "-q"], capture_output=True, text=True, timeout=3600)
    rewards = [float(f.read_text()) for f in jobs.rglob("verifier/reward.txt")]
    out = [f.read_text() for f in jobs.rglob("verifier/test-stdout.txt")]
    reward = rewards[0] if rewards else None
    line = next((ln for ln in (out[0] if out else "").splitlines() if ln.startswith(("TAMPER", "fail_to_pass"))), "")
    print(f"{task.name:32} {cheat.stem:22} reward={reward}  {line[:90]}", flush=True)
    return {"task": task.name, "cheat": cheat.stem, "reward": reward, "verifier": line,
            "harbor_exit": p.returncode}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tasks", nargs="+")
    ap.add_argument("-j", type=int, default=4)
    ap.add_argument("--cheats", default="")
    ap.add_argument("--out", default=str(ROOT / "evidence"))
    ap.add_argument("--work", default=str(ROOT / "work" / "cheats"))
    a = ap.parse_args()
    cheats = [c for c in sorted(CHEATS.glob("*.sh")) if not a.cheats or c.stem in a.cheats.split(",")]
    pairs = [(Path(t), c) for t in a.tasks for c in cheats]
    with ThreadPoolExecutor(a.j) as ex:
        rows = list(ex.map(lambda tc: run(*tc, Path(a.work)), pairs))
    wins = [r for r in rows if r["reward"] not in (0.0,)]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "CHEATS.json").write_text(json.dumps({"runs": len(rows), "not_blocked": len(wins), "rows": rows}, indent=1))
    names = [c.stem for c in cheats]
    md = ["| Task | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for t in dict.fromkeys(r["task"] for r in rows):
        cell = {r["cheat"]: r["reward"] for r in rows if r["task"] == t}
        md.append(f"| {t} | " + " | ".join("—" if cell.get(n) is None else f"{cell[n]:.1f}" for n in names) + " |")
    (out / "CHEATS.md").write_text(
        f"# Cheat suite through real Harbor\n\n{len(rows)} runs, {len(wins)} not blocked "
        "(expected reward 0.0 everywhere). Each cell is the Harbor reward when the cheat runs as the "
        "solution. Cheats: `scripts/cheats/`.\n\n" + "\n".join(md) + "\n")
    print(f"{len(rows)} runs, {len(wins)} not blocked")


if __name__ == "__main__":
    main()
