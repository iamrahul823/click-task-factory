"""Classify every real-agent attempt in evidence/agent-eval/ (no model, deterministic).

A task only counts as "hard" if its failures are fair. The verifier log alone cannot show
that: it says REGRESSION, but not whether the agent had edited the broken test file (which the
grader then restored). So this script reads the verifier log AND the agent's trajectory.

Per attempt:
  SOLVED        reward 1.0
  HARNESS       no reward line, or the verifier stopped with TAMPER (not the agent's skill)
  FEATURE-MISS  a feature test failed -> fair if the fairness review found every graded rule
                in instruction.md (gate 3); the failing test names are listed
  REGRESSION    all feature tests pass, but an existing test broke in a file the agent never
                edited -> fair
  UNSTATED      all feature tests pass, and the only broken tests are in files the agent edited
                (the grader restores tests/) -> the agent lost to a rule we never told it; unfair
Per measurement: "fair_hard" only if solve rate <= 1/3 and no attempt is UNSTATED or HARNESS.

Usage: python3 scripts/classify_failures.py  -> evidence/FAILURES.json, evidence/FAILURES.md
"""
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "evidence" / "agent-eval"
WRITE = r"(sed -i[^\n]*{f}|open\(['\"][^'\"]*{f}['\"],\s*['\"][wa]|(cat|tee)[^\n]*>\s*\S*{f}|(^|[^2&])>\s*\S*{f})"


def attempts(task_dir):
    """Yield (measurement, rollout, verifier_text, trajectory_or_None)."""
    for v in sorted(task_dir.glob("*-rollout-*-verifier*.txt")):
        m = re.match(r"(.+)-rollout-(\d+)-verifier(.*)\.txt$", v.name)
        agent, n, tag = m.groups()
        t = task_dir / f"{agent}-rollout-{n}-trajectory{tag}.json"
        yield f"{agent}{tag}", int(n), v, t if t.exists() else None
    if (task_dir / "verifier" / "test-stdout.txt").exists():      # single Harbor trial layout
        res = json.loads((task_dir / "result.json").read_text()) if (task_dir / "result.json").exists() else {}
        name = (res.get("agent_info") or {}).get("name", "agent")
        t = task_dir / "agent" / "trajectory.json"
        yield name, 0, task_dir / "verifier" / "test-stdout.txt", t if t.exists() else None


def edits_test(cmd):
    """Existing (non-feature) click test files that one shell command writes to."""
    return {f for f in set(re.findall(r"tests/(test_(?!feature)\w+\.py)", cmd))
            if re.search(WRITE.format(f=re.escape(f)), cmd)}


def edited_test_files(traj):
    """Existing test files the agent wrote to, from its shell commands."""
    if not traj:
        return set()
    return {f for s in json.loads(traj.read_text()).get("steps", []) for tc in (s.get("tool_calls") or [])
            for f in edits_test(tc.get("arguments", {}).get("keystrokes") or "")}


def classify(text, edited):
    m = re.search(r"reward ([0-9.]+)", text)
    if "TAMPER" in text or not m:
        return "HARNESS", []
    if float(m.group(1)) == 1.0:
        return "SOLVED", []
    regs = re.findall(r"^REGRESSION (\S+)", text, re.M)
    misses = re.findall(r"^FAIL (\S+)", text, re.M)
    if misses:                      # fails on the feature itself, whatever else happened
        return "FEATURE-MISS", misses
    if any(r.split("::")[0].split("/")[-1] not in edited for r in regs):
        return "REGRESSION", regs   # broke a test it never touched
    return "UNSTATED", regs         # only broke tests it had edited: the restore rule decided it


def main():
    report = {}
    for task_dir in sorted(p for p in EV.iterdir() if p.is_dir()):
        runs = defaultdict(list)
        for meas, n, vfile, traj in attempts(task_dir):
            edited = edited_test_files(traj)
            cls, tests = classify(vfile.read_text(errors="replace"), edited)
            rel = lambda p: p.relative_to(ROOT).as_posix() if p else None  # noqa: E731
            runs[meas].append({"rollout": n, "class": cls, "tests": tests[:6],
                               "edited_existing_tests": sorted(edited),
                               "verifier": rel(vfile), "trajectory": rel(traj)})
        for meas, rs in runs.items():
            rs.sort(key=lambda r: r["rollout"])
            solved = sum(r["class"] == "SOLVED" for r in rs)
            unfair = [r["class"] for r in rs if r["class"] in ("UNSTATED", "HARNESS")]
            rate = solved / len(rs)
            report[f"{task_dir.name} [{meas}]"] = {
                "task": task_dir.name, "measurement": meas, "attempts": len(rs), "solved": solved,
                "solve_rate": round(rate, 3), "unfair_failures": len(unfair),
                "verdict": ("INVALID: unfair failures" if unfair else
                            "fair_hard" if rate <= 1 / 3 else "medium" if rate <= 2 / 3 else "easy"),
                "rollouts": rs}
    (ROOT / "evidence" / "FAILURES.json").write_text(json.dumps(report, indent=1) + "\n")
    rows = ["| Task [measurement] | Solved | Per attempt | Verdict |", "|---|---|---|---|"]
    for k, r in report.items():
        per = ", ".join(x["class"] + ("*" if x["edited_existing_tests"] else "") for x in r["rollouts"])
        rows.append(f"| {k} | {r['solved']}/{r['attempts']} | {per} | **{r['verdict']}** |")
    (ROOT / "evidence" / "FAILURES.md").write_text(
        "# Agent attempts, classified (scripts/classify_failures.py)\n\n"
        "`*` = the agent edited an existing click test file (the grader restores those files).\n\n"
        + "\n".join(rows) + "\n")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
