"""ONE BOUNDED hunt batch (time-boxed Phase B). No looping, hard stop on cap/402.

1. Propose a single batch of deliberately HARDER features (multi-rule / cross-file) in
   categories C/B/E, build up to MAX_BUILD valid ones, gate at k=3, stop early if one is hard.
2. Re-measure the two medium tasks at k=5 for firmer labels.

Everything is backed up as it completes; the difficulty gate stopping (reward None / cap) ends
the pass cleanly so whatever improved can still be committed.
"""

import json
import re
import shutil
import time
from pathlib import Path

from factory import llm, pipeline, prompts, sandbox

AGENT, MODEL = "terminus-2", "anthropic/claude-sonnet-4-6"
GATE_K, REMEASURE_K = 3, 5
MAX_BUILD = 3                     # bounded: build at most this many new candidates
ROOT = pipeline.ROOT
BACKUP = Path("/tmp") / f"hunt_hard_{int(time.time())}"
REMEASURE = ["command-aliases", "mutually-exclusive-options"]  # the two mediums


def log(m):
    print(m, flush=True)


def hard_prompt(api_map):
    cats = {"C": prompts.CATEGORIES["C"], "B": prompts.CATEGORIES["B"], "E": prompts.CATEGORIES["E"]}
    clist = "\n".join(f"{k} ({v[0]}): {v[1]}" for k, v in cats.items())
    return f"""You design DELIBERATELY HARD feature-development tasks for AI coding agents on
pallets/click 8.5.1. Earlier easy tasks were solved trivially; now maximise difficulty.

Public API of src/click at the base commit:
{api_map}

Propose 2 candidates for EACH of these categories (6 total):
{clist}

Every candidate MUST be genuinely hard for a strong agent:
- requires TWO OR MORE interacting rules that must all hold at once (not one isolated behaviour);
- needs coordination across more than one place in the code (e.g. parsing + validation + help),
  or correct ordering/precedence between phases;
- has non-obvious edge cases (empty input, repeated/overriding values, interaction with existing
  options like required/default/nargs, error precedence when several rules fail at once).
Still required:
- New behaviour, never a bug fix; must NOT exist in click 8.5.1 or any later release.
- Deterministic and testable through the public API with pytest + click.testing.CliRunner.
- NO interactive input / prompts / stdin-driven behaviour, NO network, NO sleeps, NO real
  terminal, NO platform-specific behaviour (these hang or flake).
- Backward compatible; no new third-party dependencies.
- Each candidate introduces distinct NEW identifiers; no two overlap.

Return JSON {{"proposals": [{{"id","category","title","summary","new_identifiers","files"}}]}}
exactly as described: id kebab-case <=4 words; new_identifiers = every NEW public name; files =
src/click/*.py that must change."""


def filter_valid(out, names):
    seen, cand = set(), []
    for p in out:
        ids = set(p.get("new_identifiers") or [])
        p["id"] = re.sub(r"[^a-z0-9-]", "", p["id"].lower())[:40]
        bad = ("unknown category" if p.get("category") not in prompts.CATEGORIES else
               "no new identifiers" if not ids else
               f"already in click: {sorted(ids & names)}" if ids & names else
               f"overlaps: {sorted(ids & seen)}" if ids & seen else None)
        if bad:
            log(f"  reject {p['id']}: {bad}")
            continue
        seen |= ids
        cand.append(p)
    return cand


def main():
    llm.MODE = "live"
    BACKUP.mkdir(parents=True, exist_ok=True)
    repo = pipeline.Repo("../click", "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1")
    image = sandbox.build(repo.commit, repo.tag)
    base, _ = sandbox.run(image)
    baseline = sorted(t for t, v in base.items() if v == "passed")
    log(f"baseline: {len(baseline)} passing")
    api_map, names = pipeline.analyze(repo)

    log("\n==== STEP 1: propose + build HARDER candidates (bounded) ====")
    try:
        out = llm.ask("propose-hard", hard_prompt(api_map), "pro")["proposals"]
    except Exception as e:  # noqa: BLE001
        log(f"PROPOSE FAILED (cap?): {type(e).__name__}: {e}")
        out = []
    cand = filter_valid(out, names)
    log(f"valid harder candidates: {[(p['category'], p['id']) for p in cand]}")

    built = []
    for prop in cand[:MAX_BUILD]:
        log(f"\n[{prop['id']}] cat {prop['category']}: {prop['title']}")
        try:
            res = pipeline.build_task(repo, image, baseline, prop, log)
        except Exception as e:  # noqa: BLE001
            log(f"[{prop['id']}] BUILD ERROR: {type(e).__name__}: {e}")
            break
        if res["status"] != "built":
            log(f"[{prop['id']}] rejected: {res.get('last_problems')}")
            continue
        tdir = ROOT / "tasks" / prop["id"]
        hv = pipeline.validate_task(tdir, ROOT / "work" / prop["id"] / "harbor", log)
        if not hv["valid"]:
            log(f"[{prop['id']}] nop/oracle invalid; drop")
            shutil.rmtree(tdir, ignore_errors=True)
            continue
        sr = pipeline.solve_rate(tdir, ROOT / "work" / prop["id"] / "harbor", AGENT, MODEL, GATE_K, log)
        if sr["solve_rate"] is None:
            log(f"[{prop['id']}] GATE CRASHED (cap?) - keeping unmeasured, STOPPING hunt")
            pipeline.restamp_difficulty(tdir, sr)
            shutil.copytree(tdir, BACKUP / prop["id"], dirs_exist_ok=True)
            built.append((prop["id"], sr))
            break
        pipeline.restamp_difficulty(tdir, sr)
        log(f"[{prop['id']}] solved {sr['solved']}/{sr['rollouts']} rate={sr['solve_rate']} "
            f"-> {pipeline.difficulty_of(sr['solve_rate'])}")
        shutil.copytree(tdir, BACKUP / prop["id"], dirs_exist_ok=True)
        built.append((prop["id"], sr))
        if sr["solve_rate"] <= 0.34:
            log(f"[{prop['id']}] HARD found; stop hunting")
            break

    log("\n==== STEP 2: re-measure the two medium tasks at k=5 ====")
    for tid in REMEASURE:
        tdir = ROOT / "tasks" / tid
        if not tdir.exists():
            continue
        try:
            sr = pipeline.solve_rate(tdir, ROOT / "work" / tid / "harbor", AGENT, MODEL, REMEASURE_K, log)
        except Exception as e:  # noqa: BLE001
            log(f"[{tid}] REMEASURE ERROR (cap?): {type(e).__name__}: {e}"); break
        if sr["solve_rate"] is None:
            log(f"[{tid}] remeasure crashed (cap?) - leaving k=2 label, STOPPING"); break
        pipeline.restamp_difficulty(tdir, sr)
        log(f"[{tid}] k={REMEASURE_K}: solved {sr['solved']}/{sr['rollouts']} rate={sr['solve_rate']} "
            f"-> {pipeline.difficulty_of(sr['solve_rate'])}")
        shutil.copytree(tdir, BACKUP / tid, dirs_exist_ok=True)

    log("\n==== HUNT BATCH DONE ====")
    for t in sorted((ROOT / "tasks").iterdir()):
        x = (t / "task.toml").read_text()
        g = lambda k: (re.search(rf'{k} = "?([^"\n]+)', x) or [0, "?"])[1]
        log(f"  {t.name:28s} diff={g('difficulty'):10s} rate={g('agent_solve_rate')} k={g('agent_eval_k')}")
    log(f"backups: {BACKUP}")


if __name__ == "__main__":
    main()
