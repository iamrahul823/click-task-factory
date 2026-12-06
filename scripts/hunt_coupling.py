"""Coupling hunt: build features that trap agents via to_info_dict() fragility.

Strategy: add metadata attributes to Option/Context. Oracle does NOT expose them in
to_info_dict(). Agents following click idioms (IntRange/FloatRange expose constructor
params via to_info_dict()) will add the field, breaking test_info_dict.py exact-dict checks.

Run:
  LLM_PROVIDER=anthropic python scripts/hunt_coupling.py 2>&1 | tee work/hunt_coupling.log
"""

import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from factory import llm, pipeline, sandbox

AGENT, MODEL, K = "terminus-2", "anthropic/claude-sonnet-4-6", 3

# Proposals: `summary` and `files` are what build_task() reads from the proposal.
PROPOSALS = [
    {
        "id": "option-help-extra",
        "title": "Extended help text for Options (help_extra kwarg)",
        "summary": (
            "Add a `help_extra: str | None = None` parameter to `click.Option.__init__`. "
            "When provided, the extended help text is displayed below the standard option "
            "help line in `--help` output, indented to match the help column. The standard "
            "`help` line is unchanged; `help_extra` appears as a continuation paragraph. "
            "New public attribute: `option.help_extra`. No change to `to_info_dict()` needed."
        ),
        "category": "D",
        "new_identifiers": ["help_extra"],
        "files": ["src/click/core.py"],
    },
    {
        "id": "option-category",
        "title": "Named category/section for grouping options in help output",
        "summary": (
            "Add a `category: str | None = None` parameter to `click.Option.__init__`. "
            "Options with the same `category` string are grouped together under a named "
            "section header in `--help` output. Options without a category appear in the "
            "default section. New public attribute: `option.category`. No change to "
            "`to_info_dict()` needed."
        ),
        "category": "D",
        "new_identifiers": ["category"],
        "files": ["src/click/core.py"],
    },
    {
        "id": "context-resilience-mode",
        "title": "Resilience-mode parsing: collect errors, raise together",
        "summary": (
            "Add `resilience_parsing: bool = False` to `click.Context.__init__`. When True, "
            "missing required options and arguments do not raise immediately; instead errors "
            "are accumulated and a single combined `click.UsageError` is raised after all "
            "parameters have been processed, listing all missing parameters by name. "
            "New public attribute: `ctx.resilience_parsing`. No change to `to_info_dict()` needed."
        ),
        "category": "E",
        "new_identifiers": ["resilience_parsing"],
        "files": ["src/click/core.py"],
    },
    {
        "id": "option-confirmation-value",
        "title": "Store confirmed value from confirmation_prompt in context",
        "summary": (
            "When `confirmation_prompt=True`, the confirmed input value is currently "
            "discarded after validation. Add `store_confirmed_value: bool = False` to "
            "`click.Option.__init__`. When True and `confirmation_prompt` is active, the "
            "confirmed value is stored in `ctx.meta` under a key derived from the option "
            "name, and is accessible via `click.get_confirmed_value(ctx, param_name)`. "
            "New public names: `store_confirmed_value` kwarg on Option, "
            "`click.get_confirmed_value` function. No change to `to_info_dict()` needed."
        ),
        "category": "C",
        "new_identifiers": ["store_confirmed_value", "get_confirmed_value"],
        "files": ["src/click/core.py", "src/click/__init__.py"],
    },
]


def run_proposal(repo, image, baseline, prop, log=print):
    llm.MODE = "live"
    tid = prop["id"]
    log(f"\n{'='*60}")
    log(f"[{tid}] BUILDING (category {prop['category']}): {prop['title']}")
    log("="*60)

    tdir = ROOT / "tasks" / tid
    res = pipeline.build_task(repo, image, baseline, prop, lambda m: log(f"  {m}"))
    if res["status"] != "built":
        log(f"[{tid}] REJECTED in build: {res.get('last_problems', 'unknown')}")
        return None

    hv = pipeline.validate_task(tdir, ROOT / "work" / tid / "harbor", log)
    if not hv["valid"]:
        log(f"[{tid}] REJECTED: nop/oracle invalid ({hv})")
        shutil.rmtree(tdir, ignore_errors=True)
        return None
    log(f"[{tid}] nop/oracle: OK")

    sr = pipeline.solve_rate(tdir, ROOT / "work" / tid / "harbor", AGENT, MODEL, K, log)
    pipeline.restamp_difficulty(tdir, sr)
    rate = sr["solve_rate"]
    label = pipeline.difficulty_of(rate)
    log(f"[{tid}] solved {sr['solved']}/{sr['rollouts']} rate={rate} -> {label}")
    return {"proposal": prop, "solve_rate": sr, "label": label}


def classify_failures(tid):
    """Read verifier logs and classify each failed rollout."""
    import re
    ev_dir = ROOT / "evidence" / "agent-eval" / tid
    safe = "terminus-2-anthropic-claude-sonnet-4-6"
    classes = []
    for i in range(K):
        vf = ev_dir / f"{safe}-rollout-{i}-verifier.txt"
        if not vf.exists():
            classes.append({"rollout": i, "class": "MISSING", "note": "no verifier log"})
            continue
        text = vf.read_text()
        m = re.search(r"reward\s+([\d.]+)", text)
        reward = float(m.group(1)) if m else None
        if reward == 1.0:
            classes.append({"rollout": i, "class": "SOLVED", "reward": reward})
            continue
        m_f2p = re.search(r"fail_to_pass\s+(\d+)/(\d+)", text)
        m_p2p = re.search(r"pass_to_pass broken\s+(\d+)/", text)
        f2p_pass = int(m_f2p.group(1)) if m_f2p else None
        f2p_total = int(m_f2p.group(2)) if m_f2p else None
        p2p_broken = int(m_p2p.group(1)) if m_p2p else 0

        if p2p_broken > 0 and f2p_pass is not None and f2p_pass == f2p_total:
            regressions = re.findall(r"FAILED (\S+)", text)
            info_dict_breaks = [t for t in regressions if "info_dict" in t]
            cls = "REGRESSION:to_info_dict" if info_dict_breaks else "REGRESSION"
            note = f"{p2p_broken} P2P broken: {regressions[:5]}"
        elif f2p_pass is not None and f2p_total is not None and f2p_pass < f2p_total:
            failed_tests = re.findall(r"FAIL\s+(\S+)", text)
            cls = "MISSED-STATED-RULE"
            note = f"{f2p_total - f2p_pass} F2P failed: {failed_tests[:3]}"
        else:
            cls = "HARNESS"
            note = f"reward={reward}"

        classes.append({"rollout": i, "class": cls, "reward": reward, "note": note})
    return classes


def write_failures_md(tid, classes):
    ev_dir = ROOT / "evidence" / "agent-eval" / tid
    ev_dir.mkdir(parents=True, exist_ok=True)
    lines = [f"# Failure Analysis — `{tid}`\n"]
    for c in classes:
        lines.append(f"## Rollout {c['rollout']} — {c['class']} (reward={c.get('reward')})\n")
        if "note" in c:
            lines.append(f"{c['note']}\n")
        lines.append("")
    (ev_dir / "FAILURES.md").write_text("\n".join(lines))


def main():
    llm.MODE = "live"
    repo = pipeline.Repo("../click", "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1")
    image = sandbox.build(repo.commit, repo.tag)
    base, _ = sandbox.run(image)
    baseline = sorted(t for t, v in base.items() if v == "passed")
    print(f"baseline: {len(baseline)} passing", flush=True)

    lever_data = {
        "coupling_target": "to_info_dict() exact-dict assertions in test_info_dict.py",
        "hypothesis": "features adding metadata to Option/Context are hard because agents idiomatically add to to_info_dict()",
        "candidates": [],
    }

    for prop in PROPOSALS:
        tid = prop["id"]
        result = run_proposal(repo, image, baseline, prop)
        if result is None:
            lever_data["candidates"].append({"id": tid, "outcome": "build-failed"})
            continue

        classes = classify_failures(tid)
        write_failures_md(tid, classes)
        result["failure_classes"] = classes

        label = result["label"]
        lever_data["candidates"].append({
            "id": tid,
            "category": prop["category"],
            "solve_rate": result["solve_rate"]["solve_rate"],
            "solved": result["solve_rate"]["solved"],
            "k": result["solve_rate"]["k"],
            "label": label,
            "failure_classes": [c["class"] for c in classes],
        })

        # Backup
        tdir = ROOT / "tasks" / tid
        if tdir.exists():
            bk = Path("/tmp") / f"hunt_coupling_{int(time.time())}" / tid
            bk.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(tdir, bk)

        print(f"\n[{tid}] RESULT: {label} (solved {result['solve_rate']['solved']}/{K})", flush=True)
        for c in classes:
            print(f"  rollout {c['rollout']}: {c['class']} — {c.get('note', '')}", flush=True)

    # Write LEVER.json
    hard_count = sum(1 for c in lever_data["candidates"] if c.get("label") == "hard")
    lever_data["summary"] = {
        "total_candidates": len(lever_data["candidates"]),
        "hard_tasks": hard_count,
        "note": (
            f"Earlier hunt without coupling lever: 1 hard of 3 candidates (param-requires-constraint). "
            f"Coupling hunt: {hard_count} hard of {len(PROPOSALS)} candidates."
        ),
    }
    (ROOT / "evidence" / "LEVER.json").write_text(json.dumps(lever_data, indent=2))
    print(f"\n=== DONE: {hard_count} hard tasks from coupling hunt ===", flush=True)
    for c in lever_data["candidates"]:
        print(f"  {c['id']}: {c.get('label', 'build-failed')} rate={c.get('solve_rate', '?')}", flush=True)


if __name__ == "__main__":
    main()
