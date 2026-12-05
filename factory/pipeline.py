"""Task factory: analyze -> propose -> implement -> verify (+repair) -> mutate -> package -> harbor."""

import ast
import difflib
import json
import re
import shutil
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import llm, prompts, sandbox

ROOT = Path(__file__).resolve().parent.parent
TPL = ROOT / "factory" / "templates"
MAX_ATTEMPTS = 4
MIN_TESTS = 4
MIN_KILL_RATE = 0.6
MAX_MUTANTS = 8
EVENTS = ROOT / "work" / "events.jsonl"
PIPELINE_LOG = ROOT / "work" / "pipeline.log"
_lock = threading.Lock()


def event(log, task, stage, status, msg=""):
    """Console line + one JSON event for the dashboard. status: run | ok | fail | retry."""
    rec = {"t": round(time.time(), 1), "task": task, "stage": stage, "status": status, "msg": msg}
    line = f"[{task}] {stage} {status}" + (f": {msg}" if msg else "")
    with _lock:
        EVENTS.parent.mkdir(exist_ok=True)
        with EVENTS.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        with PIPELINE_LOG.open("a") as f:
            f.write(time.strftime("%H:%M:%S ", time.localtime(rec["t"])) + line + "\n")
    log(line)


class Repo:
    """Read-only view of the repository at the base commit (never the working tree)."""

    def __init__(self, path, commit):
        self.path = Path(path)
        self.commit = self._git("rev-parse", f"{commit}^{{commit}}").strip()
        tags = self._git("tag", "--points-at", self.commit).split()
        self.tag = tags[0] if tags else self.commit[:12]

    def _git(self, *args):
        return subprocess.run(["git", "-C", str(self.path), *args], check=True,
                              capture_output=True, text=True).stdout

    def show(self, rel):
        try:
            return self._git("show", f"{self.commit}:{rel}")
        except subprocess.CalledProcessError:
            return None

    def ls(self, prefix):
        return self._git("ls-tree", "-r", "--name-only", self.commit, prefix).split()


# ---------------------------------------------------------------- analyze
def analyze(repo):
    """Public API map (prompt context) + every def/class/arg name (novelty check)."""
    lines, names = [], set()
    for rel in repo.ls("src/click"):
        if not rel.endswith(".py"):
            continue
        tree = ast.parse(repo.show(rel))
        pub = []
        for n in tree.body:
            if isinstance(n, ast.ClassDef) and not n.name.startswith("_"):
                meths = [m.name for m in n.body if isinstance(m, ast.FunctionDef)
                         and (not m.name.startswith("_") or m.name == "__init__")]
                pub.append(f"class {n.name}({', '.join(meths)})")
            elif isinstance(n, ast.FunctionDef) and not n.name.startswith("_"):
                pub.append(f"def {n.name}({', '.join(a.arg for a in n.args.args)})")
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
                names.add(n.name)
            elif isinstance(n, ast.arg):
                names.add(n.arg)
        if pub:
            lines.append(f"{rel}: " + "; ".join(pub))
    return "\n".join(lines), names


# ---------------------------------------------------------------- propose
def propose(repo, api_map, names):
    """Ask for 2 candidates per category; keep the ones that are new, valid and disjoint."""
    out = llm.ask("propose", prompts.propose(api_map), "pro")["proposals"]
    seen, by_cat = set(), {c: [] for c in prompts.CATEGORIES}
    for p in out:
        ids = set(p.get("new_identifiers") or [])
        p["id"] = re.sub(r"[^a-z0-9-]", "", p["id"].lower())[:40]
        reason = (
            "unknown category" if p.get("category") not in by_cat else
            "no new identifiers" if not ids else
            f"already in click: {sorted(ids & names)}" if ids & names else
            f"overlaps another proposal: {sorted(ids & seen)}" if ids & seen else
            "unknown file" if any(repo.show(f) is None for f in p["files"]) else None
        )
        p["rejected"] = reason
        if not reason:
            seen |= ids
            by_cat[p["category"]].append(p)
    return out, by_cat


# ---------------------------------------------------------------- implement helpers
class EditError(Exception):
    pass


def apply_edits(repo, edits):
    """Apply search/replace edits; each search must match exactly once. Returns {path: text}."""
    files = {}
    for e in edits:
        path = e["path"]
        if not path.startswith("src/click/") or not path.endswith(".py"):
            raise EditError(f"edit outside src/click/*.py: {path}")
        cur = files.get(path, repo.show(path))
        if cur is None:  # new module
            if e["search"]:
                raise EditError(f"{path} does not exist; use an empty search to create it")
            files[path] = e["replace"]
            continue
        n = cur.count(e["search"]) if e["search"] else 0
        if n != 1:
            raise EditError(f"{path}: search text matches {n} times, must match exactly once:\n"
                            f"{e['search'][:300]}")
        files[path] = cur.replace(e["search"], e["replace"], 1)
    for path, text in files.items():
        if not text.endswith("\n"):
            files[path] = text + "\n"
        try:
            compile(files[path], path, "exec")
        except SyntaxError as err:
            raise EditError(f"{path}: SyntaxError line {err.lineno}: {err.msg}") from None
    return files


def make_patch(repo, files):
    out = []
    for path in sorted(files):
        old = repo.show(path) or ""
        out += difflib.unified_diff(old.splitlines(True), files[path].splitlines(True),
                                    f"a/{path}" if old else "/dev/null", f"b/{path}")
    return "".join(out)


_HEX = re.compile(r"0x[0-9a-f]+")


def failures(log, wanted):
    """First assertion lines per failed test, from pytest -q output (deterministic text)."""
    out = {}
    for m in re.finditer(r"^_{3,} (.+?) _{3,}$(.*?)(?=^_{3,} |^=+ |\Z)", log, re.M | re.S):
        if any(m.group(1) in w for w in wanted):
            err = [ln.strip() for ln in m.group(2).splitlines() if ln.startswith("E ")][:6]
            out[m.group(1)] = _HEX.sub("0x..", " | ".join(err))[:600]
    return out


# ---------------------------------------------------------------- mutation testing
OPS = [(r" == ", " != "), (r" != ", " == "), (r" <= ", " > "), (r" >= ", " < "),
       (r" < ", " >= "), (r" > ", " <= "), (r" and ", " or "), (r" or ", " and "),
       (r"\bTrue\b", "False"), (r"\bFalse\b", "True"), (r"\bnot ", ""),
       (r"\bis None\b", "is not None"), (r"\bis not None\b", "is None"),
       (r"\+ 1\b", "- 1"), (r"- 1\b", "+ 1"),
       (r"^(\s*)raise \w.*$", r"\1pass"), (r"^(\s*)return \S.*$", r"\1return None")]


def doc_lines(text):
    """0-based line numbers inside docstrings / bare string statements (no test can observe them)."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    return {i for n in ast.walk(tree)
            if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)
            for i in range(n.lineno - 1, n.end_lineno)}


def mutants(repo, files):
    """Single-line mutants of added code that still compile; evenly sampled, deterministic."""
    found = []
    for path, new in sorted(files.items()):
        old, lines = (repo.show(path) or "").splitlines(), new.splitlines()
        sm = difflib.SequenceMatcher(None, old, lines, autojunk=False)
        added = [i for tag, _, _, j1, j2 in sm.get_opcodes() if tag in ("replace", "insert")
                 for i in range(j1, j2)]
        docs = doc_lines(new)
        for i in added:
            s = lines[i].strip()
            if not s or i in docs or s.startswith(("#", "def ", "class ", "@", '"', "'")):
                continue
            for pat, rep in OPS:
                mutated = re.sub(pat, rep, lines[i], count=1)
                if mutated == lines[i]:
                    continue
                text = "\n".join(lines[:i] + [mutated] + lines[i + 1:]) + "\n"
                try:
                    compile(text, path, "exec")
                except SyntaxError:
                    continue
                found.append((f"{path}:{i + 1}: {s}  ->  {mutated.strip()}", {**files, path: text}))
    step = max(1, len(found) / MAX_MUTANTS)
    return [found[int(k * step)] for k in range(min(MAX_MUTANTS, len(found)))]


def mutation_test(repo, image, files, tname, test_src, f2p):
    def one(m):
        res, _ = sandbox.run(image, make_patch(repo, m[1]), {tname: test_src}, f"tests/{tname}")
        return m[0], not res or any(res.get(t) != "passed" for t in f2p)
    with ThreadPoolExecutor(4) as ex:
        results = list(ex.map(one, mutants(repo, files)))
    killed = sum(k for _, k in results)
    return {"total": len(results), "killed": killed,
            "kill_rate": round(killed / len(results), 3) if results else None,
            "survivors": [d for d, k in results if not k]}


# ---------------------------------------------------------------- verify one attempt
def verify(repo, image, baseline, impl, tname):
    """Measure F2P/P2P in Docker. Returns (facts, problems)."""
    files = apply_edits(repo, impl["edits"])
    patch = make_patch(repo, files)
    tests = {tname: impl["test_file"]}
    try:
        tree = ast.parse(impl["test_file"])
    except SyntaxError as e:
        return {}, [f"test_file SyntaxError line {e.lineno}: {e.msg}"], ""
    if not any(isinstance(n, ast.FunctionDef) and n.name.startswith("test_") for n in tree.body):
        return {}, ["test_file defines no module-level test_ functions"], ""
    before, _ = sandbox.run(image, "", tests, f"tests/{tname}")
    after, log = sandbox.run(image, patch, tests, "tests")
    if after is None:
        return {}, ["pytest crashed or patch failed to apply:\n" + log[-2500:]], log
    before = before or {}
    feat = sorted(t for t in after if t.startswith(f"tests/{tname}::"))
    f2p = [t for t in feat if after[t] == "passed" and before.get(t) != "passed"]
    red = [t for t in feat if after[t] != "passed"]
    green_at_base = [t for t in feat if before.get(t) == "passed"]
    regress = [t for t in baseline if after.get(t) != "passed"]
    errs = failures(log, red + regress)
    problems = []
    if len(feat) < MIN_TESTS:
        problems.append(f"only {len(feat)} feature tests collected, need at least {MIN_TESTS}")
    problems += [f"feature test fails WITH the patch: {t}  {errs.get(t.split('::')[-1], '')}" for t in red]
    problems += [f"feature test already passes WITHOUT the patch (not discriminating): {t}"
                 for t in green_at_base]
    problems += [f"existing test broken by the patch: {t}  {errs.get(t.split('::')[-1], '')}"
                 for t in regress[:15]]
    if len(regress) > 15:
        problems.append(f"... and {len(regress) - 15} more existing tests broken")
    return {"files": files, "patch": patch, "f2p": f2p, "p2p": sorted(baseline)}, problems, log


# ---------------------------------------------------------------- package + harbor
def package(repo, prop, impl, facts, mutation, model, dest):
    shutil.rmtree(dest, ignore_errors=True)
    for d in ("environment", "solution", "tests"):
        (dest / d).mkdir(parents=True)
    tname = test_name(prop)
    w = lambda rel, text: (dest / rel).write_text(text, newline="\n")  # noqa: E731
    w("instruction.md", impl["instruction"].strip() + "\n")
    w("environment/Dockerfile", sandbox.dockerfile(repo.commit, repo.tag))
    w("solution/solution.patch", facts["patch"])
    w("solution/solve.sh", (TPL / "solve.sh").read_text())
    w("tests/test.sh", (TPL / "test.sh").read_text().replace("{commit}", repo.commit))
    w("tests/grade.py", (TPL / "grade.py").read_text())
    w("tests/integrity.sh", (TPL / "integrity.sh").read_text())
    w("tests/integrity.expected", sandbox.integrity(f"ctf-click-base:{repo.commit[:12]}", repo.commit))
    w("tests/results_plugin.py", sandbox.PLUGIN)
    w(f"tests/{tname}", impl["test_file"])
    w("tests/fail_to_pass.json", json.dumps(facts["f2p"], indent=1) + "\n")
    w("tests/pass_to_pass.json", json.dumps(facts["p2p"], indent=1) + "\n")
    q = json.dumps
    w("task.toml", f"""schema_version = "1.4"
artifacts = []

[task]
name = "click-task-factory/{prop['id']}"
version = "1.0.0"
description = {q(prop['title'])}
authors = [{{ name = "click-task-factory" }}]
keywords = ["click", "python", "feature-development", {q(prompts.CATEGORIES[prop['category']][0])}]

[metadata]
repo = "https://github.com/pallets/click"
repo_name = "pallets/click"
base_commit = "{repo.commit}"
base_tag = "{repo.tag}"
license = "BSD-3-Clause"
language = "python"
test_runner = "pytest"
task_type = "feature"
category = {q(prompts.CATEGORIES[prop['category']][0])}
difficulty = "medium"
generator = "click-task-factory"
generator_model = {q(model or "unknown")}
fail_to_pass_count = {len(facts['f2p'])}
pass_to_pass_count = {len(facts['p2p'])}
mutation_kill_rate = {mutation['kill_rate'] or 0}

[verifier]
timeout_sec = 900.0

[agent]
timeout_sec = 3600.0

[environment]
build_timeout_sec = 900.0
""")
    for sh in ("solution/solve.sh", "tests/test.sh"):
        (dest / sh).chmod(0o755)


def harbor(task_dir, agent, out):
    """Run the official validation command; return the reward (None = crash)."""
    jobs = Path(out) / agent
    shutil.rmtree(jobs, ignore_errors=True)
    p = subprocess.run(["harbor", "run", "-p", str(task_dir), "-a", agent, "-k", "1", "-o", str(jobs),
                        "--no-delete", "-y", "-q"], capture_output=True, text=True, timeout=3600)
    (Path(out) / f"{agent}.log").write_text(p.stdout[-20000:] + p.stderr[-20000:])
    ev = ROOT / "evidence" / Path(task_dir).name
    ev.mkdir(parents=True, exist_ok=True)
    for f in jobs.rglob("verifier/test-stdout.txt"):
        shutil.copy(f, ev / f"{agent}-verifier.txt")
    for f in jobs.rglob("verifier/reward.txt"):
        return float(f.read_text().strip())
    return None


# ---------------------------------------------------------------- per-task loop
def test_name(prop):
    return f"test_feature_{prop['id'].replace('-', '_')}.py"


def build_task(repo, image, baseline, prop, log):
    tid, tname = prop["id"], test_name(prop)
    work = ROOT / "work" / tid
    work.mkdir(parents=True, exist_ok=True)
    source = {f: repo.show(f) for f in dict.fromkeys(prop["files"] + ["src/click/__init__.py"])}
    context = {"test_imports": repo.show("tests/test_imports.py"),
               "style": "\n".join(repo.show("tests/test_options.py").splitlines()[:70])}
    impl = feedback = None
    for attempt in range(MAX_ATTEMPTS):
        key = f"{tid}/implement-{attempt}"
        event(log, tid, "implement", "run", f"attempt {attempt + 1}: Gemini writes spec, patch, tests")
        impl = llm.ask(key, prompts.implement(prop, source, context, impl, feedback), "pro")
        event(log, tid, "implement", "ok", f"attempt {attempt + 1} ({llm.model_of(key)})")
        event(log, tid, "verify", "run", "Docker: feature tests before/after patch, full suite")
        try:
            facts, problems, pylog = verify(repo, image, baseline, impl, tname)
        except (EditError, KeyError, TypeError) as e:
            facts, problems, pylog = {}, [f"invalid output: {type(e).__name__}: {e}"], ""
        (work / f"attempt-{attempt}.pytest.log").write_text(
            pylog or "(no pytest run: model output rejected before Docker)\n")
        event(log, tid, "verify", "fail" if problems else "ok",
              f"{len(problems)} problem(s)" if problems else f"{len(facts['f2p'])} fail-to-pass, no regressions")
        mutation = None
        if not problems:
            event(log, tid, "mutate", "run", "injecting single-line bugs")
            mutation = mutation_test(repo, image, facts["files"], tname, impl["test_file"], facts["f2p"])
            if mutation["total"] >= 3 and mutation["kill_rate"] < MIN_KILL_RATE:
                problems += [f"weak tests: this broken implementation still passes all tests: {s}"
                             for s in mutation["survivors"]]
            event(log, tid, "mutate", "fail" if problems else "ok",
                  f"{mutation['killed']}/{mutation['total']} bugs caught")
        if not problems:
            event(log, tid, "review", "run", "Gemini checks for unstated rules")
            review = llm.ask(f"{tid}/review-{attempt}", prompts.review(impl), "flash")
            problems += [f"instruction.md does not state a behaviour the tests check: {u}"
                         for u in review.get("unstated", [])]
            event(log, tid, "review", "fail" if problems else "ok",
                  f"{len(problems)} unstated rule(s)" if problems else "every tested rule is stated")
        rec = {"attempt": attempt, "model": llm.model_of(key), "problems": problems,
               "f2p": len(facts.get("f2p", [])), "mutation": mutation}
        (work / f"attempt-{attempt}.json").write_text(json.dumps(rec, indent=1))
        if not problems:
            dest = ROOT / "tasks" / tid
            package(repo, prop, impl, facts, mutation, llm.model_of(key), dest)
            event(log, tid, "package", "ok", f"tasks/{tid}")
            return {"id": tid, "status": "built", "attempts": attempt + 1, "category": prop["category"],
                    "f2p": len(facts["f2p"]), "p2p": len(facts["p2p"]), "mutation": mutation}
        feedback = "\n".join(problems)
        event(log, tid, "implement", "retry", f"{len(problems)} problem(s) sent back to Gemini")
    event(log, tid, "package", "fail", f"rejected after {MAX_ATTEMPTS} attempts")
    return {"id": tid, "status": "rejected", "attempts": MAX_ATTEMPTS, "category": prop["category"],
            "last_problems": problems}


def validate_task(task_dir, out, log=print):
    t, tid, r = time.time(), Path(task_dir).name, {}
    for agent, want in (("nop", 0.0), ("oracle", 1.0)):
        event(log, tid, agent, "run", f"harbor run -a {agent} (expect {want})")
        r[agent] = harbor(task_dir, agent, out)
        event(log, tid, agent, "ok" if r[agent] == want else "fail", f"reward {r[agent]}")
    r["valid"] = r["nop"] == 0.0 and r["oracle"] == 1.0
    r["seconds"] = round(time.time() - t)
    return r


def upstream_check(task_dirs, repo_path, ref="origin/main", log=print):
    """Run each task's feature tests on a newer upstream commit. A feature that already exists
    upstream would show passing fail_to_pass tests there; the expected count is 0."""
    subprocess.run(["git", "-C", repo_path, "fetch", "-q", "origin", ref.split("/")[-1]], check=True)
    commit = subprocess.run(["git", "-C", repo_path, "rev-parse", ref], capture_output=True,
                            text=True, check=True).stdout.strip()
    image, out = sandbox.build(commit, ref), {}
    for t in map(Path, task_dirs):
        tests = {f.name: f.read_text() for f in (t / "tests").glob("test_feature_*.py")}
        f2p = json.loads((t / "tests" / "fail_to_pass.json").read_text())
        res, _ = sandbox.run(image, files=tests, targets=" ".join(f"tests/{n}" for n in tests))
        passed = [n for n in f2p if (res or {}).get(n) == "passed"]
        out[t.name] = {"f2p": len(f2p), "passing_upstream": len(passed), "passed": passed}
        log(f"[{t.name}] upstream {commit[:10]}: {len(passed)}/{len(f2p)} feature tests pass")
    rep = {"upstream_ref": ref, "upstream_commit": commit, "tasks": out,
           "features_found_upstream": sum(1 for v in out.values() if v["passing_upstream"])}
    (ROOT / "evidence" / "UPSTREAM.json").write_text(json.dumps(rep, indent=1))
    return rep


def summary_md(report):
    rows = ["| Task | Category | Attempts | F2P | P2P | Mutants killed | nop | oracle |",
            "|---|---|---|---|---|---|---|---|"]
    for t in report["tasks"]:
        m, h = t["mutation"], t["harbor"]
        rows.append(f"| {t['id']} | {prompts.CATEGORIES[t['category']][0]} | {t['attempts']} | {t['f2p']} "
                    f"| {t['p2p']} | {m['killed']}/{m['total']} | {h['nop']} | {h['oracle']} |")
    rej = [f"- {r['id']}: " + "; ".join(r.get("last_problems") or [str(r.get("harbor"))])[:300]
           for r in report["rejected"]]
    return (f"# Validation summary\n\nBase: pallets/click {report['base_tag']} `{report['base_commit']}`, "
            f"{report['baseline_passing']} base tests passing. Run time {report['seconds']} s.\n\n"
            + "\n".join(rows) + "\n\nRejected candidates:\n" + ("\n".join(rej) or "- none") + "\n")


def run(repo_path, commit, n, jobs, per_category=1, log=print):
    t0 = time.time()
    EVENTS.parent.mkdir(exist_ok=True)
    EVENTS.unlink(missing_ok=True)
    PIPELINE_LOG.unlink(missing_ok=True)
    repo = Repo(repo_path, commit)
    event(log, "run", "baseline", "run", f"click {repo.tag} @ {repo.commit}: build image, run suite")
    image = sandbox.build(repo.commit, repo.tag)
    base, _ = sandbox.run(image)
    if not base or any(v == "failed" for v in base.values()):
        event(log, "run", "baseline", "fail", "base commit does not pass its own test suite")
        raise SystemExit("base commit does not pass its own test suite")
    baseline = sorted(t for t, v in base.items() if v == "passed")
    event(log, "run", "baseline", "ok", f"{len(baseline)} passing tests")
    api_map, names = analyze(repo)
    event(log, "run", "propose", "run", "Gemini proposes 2 features x 5 categories")
    proposals, by_cat = propose(repo, api_map, names)
    event(log, "run", "propose", "ok", json.dumps([{k: p.get(k) for k in ("id", "category", "title", "rejected")}
                                                   for p in proposals]))
    cats = [c for c in prompts.CATEGORIES if by_cat[c]][:n]

    rejected = []

    def build_category(c):
        done = []
        for prop in by_cat[c]:
            if len(done) == per_category:
                break
            res = build_task(repo, image, baseline, prop, log)
            if res["status"] == "built":
                res["harbor"] = validate_task(ROOT / "tasks" / prop["id"], ROOT / "work" / prop["id"] / "harbor", log)
                if res["harbor"]["valid"]:
                    done.append(res)
                    continue
                res["status"] = "rejected"
                shutil.rmtree(ROOT / "tasks" / prop["id"], ignore_errors=True)
            rejected.append(res)
        return done

    with ThreadPoolExecutor(jobs) as ex:
        built = [r for rs in ex.map(build_category, cats) for r in rs]
    report = {"repo": "pallets/click", "base_commit": repo.commit, "base_tag": repo.tag,
              "baseline_passing": len(baseline), "proposals": proposals, "tasks": built,
              "rejected": rejected, "seconds": round(time.time() - t0)}
    out = ROOT / "reports" / time.strftime("run_%Y%m%d_%H%M%S.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=1))
    out.with_suffix(".md").write_text(summary_md(report))
    event(log, "run", "done", "ok", f"built {len(built)}/{len(cats) * per_category} tasks in {report['seconds']}s")
    return report
