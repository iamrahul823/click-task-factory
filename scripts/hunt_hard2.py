"""Hunt for MORE hard tasks (Phase B continuation). Collects up to TARGET_HARD hard tasks,
drops easy ones, stops at MAX_BUILD builds or on cap/crash. Keeps only measured-HARD results
(solve_rate <= 0.34 at k=3); everything is backed up before any drop.

Targets categories OTHER than param-interaction for difficulty diversity (we already have the
hard param-requires-constraint in C), and uses a fresh deliberately-harder proposal batch plus
the two still-unbuilt candidates from the previous hard batch.
"""

import json
import re
import shutil
import time
from pathlib import Path

from factory import llm, pipeline, prompts, sandbox

AGENT, MODEL, GATE_K = "terminus-2", "anthropic/claude-sonnet-4-6", 3
HARD_MAX = 0.34
TARGET_HARD, MAX_BUILD = 3, 6
ROOT = pipeline.ROOT
BACKUP = Path("/tmp") / f"hunt_hard2_{int(time.time())}"
EXISTING = {"command-aliases", "command-epilog-sections", "mutually-exclusive-options",
            "range-datetime-param", "regex-param-type", "param-requires-constraint",
            "mutual-exclusion-groups"}


def log(m):
    print(m, flush=True)


def hard_prompt2(api_map):
    return f"""You design DELIBERATELY HARD feature-development tasks for AI coding agents on
pallets/click 8.5.1. A single-rule feature is always solved; make these genuinely hard.

Public API of src/click at the base commit:
{api_map}

Propose 2 candidates for EACH of these categories (8 total). SPREAD difficulty across categories:
A (param-type): a new click.ParamType whose conversion couples several rules + tricky edge cases
  (range + format + normalization + precedence of which error wins).
B (command-structure): command resolution/dispatch with AMBIGUITY and PRECEDENCE rules
  (e.g. prefix/alias resolution with conflicts, ordering, and well-defined tie-breaking).
D (help-output): help/usage layout COMPUTED from several interacting options (grouping, sorting,
  width/wrapping, conditional sections) - not a single string.
E (runtime-utility): click.Context / CliRunner / env-var behaviour with ORDERING or INHERITANCE
  rules across nested contexts or multiple sources, and precedence when sources conflict.

Every candidate MUST:
- require TWO OR MORE interacting rules that all hold at once, with a defined PRECEDENCE when
  several could fire, and non-obvious edge cases (empty, repeated, conflicting, interaction with
  existing required/default/nargs);
- be new (absent from click 8.5.1 and later), deterministic, testable via pytest + CliRunner;
- have NO interactive input/prompts/stdin, NO network, NO sleeps, NO real terminal, NO platform
  specifics; backward compatible; no new deps; distinct NEW identifiers (no overlap).

Return JSON {{"proposals":[{{"id","category","title","summary","new_identifiers","files"}}]}}:
id kebab-case <=4 words; new_identifiers = every NEW public name; files = src/click/*.py to change."""


def valid_candidates(out, names):
    seen, cand = set(), []
    for p in out:
        ids = set(p.get("new_identifiers") or [])
        p["id"] = re.sub(r"[^a-z0-9-]", "", p["id"].lower())[:40]
        bad = ("unknown category" if p.get("category") not in prompts.CATEGORIES else
               "no new ids" if not ids else
               "already in task set" if p["id"] in EXISTING else
               f"already in click: {sorted(ids & names)}" if ids & names else
               f"overlaps: {sorted(ids & seen)}" if ids & seen else None)
        if bad:
            log(f"  reject {p['id']}: {bad}"); continue
        seen |= ids; cand.append(p)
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

    # candidates = 2 still-unbuilt from the previous hard batch + a fresh harder batch
    leftovers = []
    try:
        prev = json.load(open(ROOT / "cache/llm/propose-hard.json"))["response"]["proposals"]
        for p in prev:
            p["id"] = re.sub(r"[^a-z0-9-]", "", p["id"].lower())[:40]
            if p["id"] in {"aliased-group-prefix-resolution", "env-var-prefix-override"}:
                leftovers.append(p)
    except Exception as e:  # noqa: BLE001
        log(f"(no leftovers: {e})")
    try:
        fresh = llm.ask("propose-hard-2", hard_prompt2(api_map), "pro")["proposals"]
    except Exception as e:  # noqa: BLE001
        log(f"PROPOSE FAILED (cap?): {type(e).__name__}: {e}"); fresh = []
    cand = leftovers + valid_candidates(fresh, names)
    # prefer non-C categories first for difficulty diversity
    cand.sort(key=lambda p: p.get("category") == "C")
    log(f"candidates ({len(cand)}): {[(p['category'], p['id']) for p in cand]}")

    hard, built = [], 0
    for prop in cand:
        if len(hard) >= TARGET_HARD or built >= MAX_BUILD:
            break
        log(f"\n[{prop['id']}] cat {prop['category']}: {prop.get('title')}")
        try:
            res = pipeline.build_task(repo, image, baseline, prop, log)
        except Exception as e:  # noqa: BLE001
            log(f"[{prop['id']}] BUILD ERROR (cap?): {type(e).__name__}: {e}"); break
        built += 1
        if res["status"] != "built":
            log(f"[{prop['id']}] rejected: {res.get('last_problems')}"); continue
        tdir = ROOT / "tasks" / prop["id"]
        hv = pipeline.validate_task(tdir, ROOT / "work" / prop["id"] / "harbor", log)
        if not hv["valid"]:
            log(f"[{prop['id']}] nop/oracle invalid; drop"); shutil.rmtree(tdir, ignore_errors=True); continue
        sr = pipeline.solve_rate(tdir, ROOT / "work" / prop["id"] / "harbor", AGENT, MODEL, GATE_K, log)
        if sr["solve_rate"] is None:
            log(f"[{prop['id']}] GATE CRASHED (cap?); STOP"); shutil.rmtree(tdir, ignore_errors=True); break
        pipeline.restamp_difficulty(tdir, sr)
        tier = pipeline.difficulty_of(sr["solve_rate"])
        log(f"[{prop['id']}] solved {sr['solved']}/{sr['rollouts']} rate={sr['solve_rate']} -> {tier}")
        shutil.copytree(tdir, BACKUP / prop["id"], dirs_exist_ok=True)
        if sr["solve_rate"] <= HARD_MAX:
            hard.append(prop["id"]); log(f"[{prop['id']}] HARD kept ({len(hard)}/{TARGET_HARD})")
        else:
            log(f"[{prop['id']}] not hard (rate {sr['solve_rate']}); dropping")
            shutil.rmtree(tdir, ignore_errors=True)

    log(f"\n==== DONE: {len(hard)} new hard task(s) kept: {hard} (built {built}) ====")
    for t in sorted((ROOT / "tasks").iterdir()):
        x = (t / "task.toml").read_text()
        g = lambda k: (re.search(rf'{k} = "?([^"\n]+)', x) or [0, "?"])[1]
        log(f"  {t.name:30s} diff={g('difficulty'):8s} rate={g('agent_solve_rate')}")
    log(f"backups: {BACKUP}")


if __name__ == "__main__":
    main()
