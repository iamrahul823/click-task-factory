"""Cross-task N×N discrimination matrix (executed proof of meaningful variation).

For every ordered pair (i, j): apply task j's reference solution.patch to clean click, then run
task i's hidden fail_to_pass tests. Correct behaviour:
  - diagonal (i == i):  task i's own patch makes ALL of task i's f2p tests pass  (reward-worthy).
  - off-diagonal (i≠j): task j's patch does NOT make task i's tests pass        (tests are specific).

A task whose tests pass under another task's patch is not discriminative (overlapping features);
a diagonal that fails means the packaged reference doesn't actually satisfy the task. Both are
variation/quality defects. Output: evidence/CROSSCHECK.json. No LLM, no agent — just Docker.
"""

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from factory import pipeline, sandbox  # noqa: E402

ROOT = pipeline.ROOT


def load(tid):
    tdir = ROOT / "tasks" / tid
    tf = glob.glob(str(tdir / "tests" / "test_feature_*.py"))[0]
    f2p = json.load(open(tdir / "tests" / "fail_to_pass.json"))
    patch = ""
    for p in glob.glob(str(tdir / "solution" / "*.patch")):
        patch += Path(p).read_text()
    return {"id": tid, "tname": Path(tf).name, "test_src": Path(tf).read_text(), "f2p": f2p, "patch": patch}


def solved(res, f2p):
    """True iff every fail_to_pass test passed (task i satisfied)."""
    if not res:
        return False
    return all(res.get(t) == "passed" for t in f2p)


def main():
    repo = pipeline.Repo("../click", "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1")
    image = sandbox.build(repo.commit, repo.tag)
    tids = sorted(p.name for p in (ROOT / "tasks").iterdir() if (p / "instruction.md").exists())
    tasks = {t: load(t) for t in tids}
    print(f"cross-checking {len(tids)} tasks ({len(tids)**2} cells)", flush=True)

    matrix = {}      # matrix[i][j] = solved(task i's tests | task j's patch)
    violations = []
    for i in tids:
        matrix[i] = {}
        for j in tids:
            res, _ = sandbox.run(image, tasks[j]["patch"], {tasks[i]["tname"]: tasks[i]["test_src"]},
                                 f"tests/{tasks[i]['tname']}")
            ok = solved(res, tasks[i]["f2p"])
            matrix[i][j] = ok
            expect = (i == j)
            if ok != expect:
                kind = "diagonal-should-pass" if i == j else "off-diagonal-should-fail"
                violations.append({"tests_of": i, "patch_of": j, "solved": ok, "defect": kind})
            print(f"  tests={i:26s} patch={j:26s} solved={ok} {'OK' if ok==expect else 'VIOLATION'}",
                  flush=True)

    n = len(tids)
    diag_ok = sum(1 for i in tids if matrix[i][i])
    off = [(i, j) for i in tids for j in tids if i != j]
    off_ok = sum(1 for i, j in off if not matrix[i][j])
    rep = {"method": "apply task j's reference patch, run task i's hidden tests; diagonal must pass, "
                     "off-diagonal must fail (Docker, no LLM/agent)",
           "tasks": tids,
           "diagonal_pass": f"{diag_ok}/{n}", "off_diagonal_distinct": f"{off_ok}/{len(off)}",
           "discrimination_score": round((diag_ok + off_ok) / (n * n), 3),
           "violations": violations, "matrix": matrix}
    (ROOT / "evidence").mkdir(exist_ok=True)
    (ROOT / "evidence" / "CROSSCHECK.json").write_text(json.dumps(rep, indent=1))
    print("\n=== SUMMARY ===", flush=True)
    print(json.dumps({k: rep[k] for k in ("diagonal_pass", "off_diagonal_distinct",
                                          "discrimination_score", "violations")}, indent=1), flush=True)


if __name__ == "__main__":
    main()
