"""Read-only live dashboard: python3 -m factory ui  ->  http://127.0.0.1:8765

Reads only files the pipeline and Harbor already write, so it works during a run and after it.
"""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
PAGE = Path(__file__).resolve().parent / "ui.html"
TASK_ID = re.compile(r"^[a-z0-9-]{1,60}$")
READABLE = ("tasks/", "work/", "evidence/", "reports/", "cache/llm/", "docs/", "README.md")
MAX_FILE = 2_000_000
# artifact groups shown per task: (group, glob patterns relative to ROOT; {t} = task id)
ARTIFACTS = [
    ("Task package", ["tasks/{t}/**/*"]),
    ("Generation attempts", ["work/{t}/attempt-*"]),
    ("Model responses", ["cache/llm/{t}/*.json"]),
    ("Harbor validation", ["work/{t}/harbor/*.log", "work/{t}/harbor/*/*/*/trial.log",
                           "work/{t}/harbor/*/*/*/result.json", "work/{t}/harbor/*/*/*/verifier/*",
                           "evidence/{t}/*"]),
    ("Real agent", ["work/agent-eval/{t}/*/*/trial.log", "work/agent-eval/{t}/*/*/result.json",
                    "work/agent-eval/{t}/*/*/verifier/*", "work/agent-eval/{t}/*/*/agent/*",
                    "evidence/agent-eval/{t}/**/*"]),
]


def _read(p, limit=None):
    try:
        text = Path(p).read_text(errors="replace")
    except OSError:
        return None
    return text if limit is None or len(text) <= limit else text[-limit:]


def _json(p):
    text = _read(p)
    try:
        return json.loads(text) if text else None
    except ValueError:  # file being written right now
        return None


def _agent_dir(tid):
    """Newest Harbor trial dir of a real-agent run (committed evidence first, then live work)."""
    for pattern in (f"evidence/agent-eval/{tid}", f"work/agent-eval/{tid}/*/*"):
        dirs = sorted(d for d in ROOT.glob(pattern) if (d / "agent").is_dir())
        if dirs:
            return dirs[-1]
    return None


def _agent_reward(tid):
    d = _agent_dir(tid)
    if not d:
        return None
    r = _read(d / "verifier" / "reward.txt")
    return float(r) if r else "running"


def state():
    events = []
    for ln in (_read(ROOT / "work" / "events.jsonl") or "").splitlines():
        try:
            events.append(json.loads(ln))
        except ValueError:
            pass
    reports = sorted((ROOT / "reports").glob("run_*.json"))
    rep, merged = None, {}
    for f in reports:  # newest result per task wins; a 1-task demo run does not hide the others
        r = _json(f)
        if r:
            rep = r
            merged.update({t["id"]: t for t in r["tasks"]})
    tasks = sorted(p.name for p in (ROOT / "tasks").iterdir() if p.is_dir()) if (ROOT / "tasks").exists() else []
    for t in tasks:  # a task built outside the main run (the hard-task hunt): facts from its package
        if t not in merged:
            merged[t] = hunt_row(t)
    props = _json(ROOT / "cache" / "llm" / "propose.json") or {}
    return {
        "events": events,
        "report": rep and {**{k: rep[k] for k in ("base_commit", "base_tag", "baseline_passing", "seconds")},
                           "tasks": [merged[t] for t in sorted(merged) if t in tasks]},
        "reports": [f.name for f in reports],
        "proposals": [{k: p.get(k) for k in ("id", "category", "title", "summary", "new_identifiers", "files")}
                      for p in props.get("response", {}).get("proposals", [])],
        "propose_model": props.get("model"),
        "tasks": tasks,
        "agent": {t: _agent_reward(t) for t in tasks if _agent_dir(t)},
    }


CAT_LETTER = {"param-type": "A", "command-structure": "B", "param-interaction": "C", "help-output": "D",
              "runtime-utility": "E"}


def hunt_row(tid):
    """Overview-table row for a task that has no run report, read from task.toml and its evidence."""
    toml = _read(ROOT / "tasks" / tid / "task.toml") or ""
    kv = dict(re.findall(r'^(\w+) = "?([^"\n]*)"?$', toml, re.M))
    harbor = fallback(tid)["harbor"]
    num = lambda k: float(kv[k]) if k in kv else None  # noqa: E731
    return {"id": tid, "category": CAT_LETTER.get(kv.get("category")), "attempts": None,
            "f2p": len(_json(ROOT / "tasks" / tid / "tests" / "fail_to_pass.json") or []) or None,
            "p2p": len(_json(ROOT / "tasks" / tid / "tests" / "pass_to_pass.json") or []) or None,
            "mutation_rate": num("mutation_kill_rate"), "source": "hard-task hunt",
            "harbor": {**harbor, "valid": harbor.get("nop") == 0.0 and harbor.get("oracle") == 1.0}}


def artifacts(tid):
    out, seen = [], set()
    for group, patterns in ARTIFACTS:
        for pat in patterns:
            for p in sorted(ROOT.glob(pat.format(t=tid))):
                rel = p.relative_to(ROOT).as_posix()
                if p.is_file() and rel not in seen:
                    seen.add(rel)
                    out.append({"group": group, "path": rel, "size": p.stat().st_size})
    return out


def fallback(tid):
    """Facts for a task that is not in the last run's report (e.g. built by the hard-task hunt):
    from its task.toml, patch, Harbor verifier evidence and the failure classifier."""
    toml = _read(ROOT / "tasks" / tid / "task.toml") or ""
    kv = dict(re.findall(r'^(\w+) = "?([^"\n]*)"?$', toml, re.M))
    patch = _read(ROOT / "tasks" / tid / "solution" / "solution.patch") or ""
    harbor = {}
    for a in ("nop", "oracle"):
        m = re.search(r"reward ([0-9.]+)", _read(ROOT / "evidence" / tid / f"{a}-verifier.txt") or "")
        harbor[a] = float(m.group(1)) if m else None
    agent = [{"model": m["measurement"].replace("terminus-2-", "").replace("terminus-2", "gemini-3.8-flash"), "solved": m["solved"], "attempts": m["attempts"],
              "verdict": m["verdict"]} for m in (_json(ROOT / "evidence" / "FAILURES.json") or {}).values()
             if m["task"] == tid]
    return {"title": kv.get("description"), "category": kv.get("category"), "difficulty": kv.get("difficulty"),
            "generator": kv.get("generator_model"), "mutation": kv.get("mutation_kill_rate"),
            "distractors": kv.get("distractor_kill_rate"), "files": re.findall(r"^\+\+\+ b/(\S+)", patch, re.M),
            "harbor": harbor, "agent": agent}


def task(tid):
    t, w = ROOT / "tasks" / tid, ROOT / "work" / tid
    tests = sorted(t.glob("tests/test_feature_*.py"))
    out = {
        "id": tid,
        "instruction": _read(t / "instruction.md"),
        "toml": _read(t / "task.toml"),
        "patch": _read(t / "solution" / "solution.patch"),
        "tests": _read(tests[0]) if tests else None,
        "test_path": tests[0].relative_to(ROOT).as_posix() if tests else None,
        "f2p": _json(t / "tests" / "fail_to_pass.json"),
        "p2p_count": len(_json(t / "tests" / "pass_to_pass.json") or []),
        "attempts": [_json(f) for f in sorted(w.glob("attempt-*.json"))],
        "artifacts": artifacts(tid),
        "agent": None,
        "fb": fallback(tid),
    }
    d = _agent_dir(tid)
    traj = d and _json(d / "agent" / "trajectory.json")
    if traj:
        steps = []
        for s in traj.get("steps", []):
            obs = "\n".join(r.get("content", "") for r in (s.get("observation") or {}).get("results", []))
            steps.append({"id": s.get("step_id"), "source": s.get("source"), "time": s.get("timestamp"),
                          "message": (s.get("message") or "")[:6000],
                          "commands": [c.get("arguments", {}).get("keystrokes") or json.dumps(c.get("arguments"))
                                       for c in s.get("tool_calls") or []],
                          "output": obs[-4000:]})
        out["agent"] = {"model": (traj.get("agent") or {}).get("model_name"), "steps": steps,
                        "reward": _agent_reward(tid), "metrics": traj.get("final_metrics"),
                        "verifier": _read(d / "verifier" / "test-stdout.txt", 30000)}
    return out


def evidence():
    """Run-independent proof shown on the 'Hard & fair' and 'Cheat suite' pages."""
    ev = ROOT / "evidence"
    instr = {}
    for meas in (_json(ev / "FAILURES.json") or {}).values():
        t = meas["task"]
        p = ROOT / "tasks" / t / "instruction.md"
        instr[t] = _read(p) if p.exists() else None
    return {"failures": _json(ev / "FAILURES.json"), "instructions": instr,
            "cheats": _json(ev / "CHEATS.json"), "cheats_before": _json(ev / "CHEATS_before_hardening.json"),
            "upstream": _json(ev / "UPSTREAM.json"), "portability": _read(ev / "PORTABILITY.md")}


def attempt(rel):
    """One agent attempt: its steps (what it thought and typed) and the verifier result."""
    f = file(rel)
    if not f or not rel.startswith("evidence/agent-eval/") or not rel.endswith(".json"):
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location("cf", ROOT / "scripts" / "classify_failures.py")
    cf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cf)
    steps = []
    for s in json.loads(f["text"]).get("steps", []):
        if s.get("source") != "agent":
            continue
        cmds = [c.get("arguments", {}).get("keystrokes") or "" for c in s.get("tool_calls") or []]
        obs = "\n".join(r.get("content", "") for r in (s.get("observation") or {}).get("results", []))
        steps.append({"id": s.get("step_id"), "message": (s.get("message") or "")[:3000],
                      "commands": [{"text": c, "edits": sorted(cf.edits_test(c))} for c in cmds],
                      "output": obs[-2500:]})
    return {"path": rel, "steps": steps}


def file(rel):
    p = (ROOT / rel).resolve()
    if not p.is_file() or ROOT not in p.parents or not p.relative_to(ROOT).as_posix().startswith(READABLE):
        return None
    return {"path": rel, "size": p.stat().st_size, "text": _read(p, MAX_FILE)}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        url = urlparse(self.path)
        path, q = url.path, parse_qs(url.query)
        if path == "/":
            return self._send(200, PAGE.read_text(encoding="utf-8"), "text/html; charset=utf-8")
        if path == "/favicon.ico":
            return self._send(204, "", "image/x-icon")
        if path == "/api/state":
            return self._send(200, json.dumps(state()))
        if path == "/api/file":
            f = file(q.get("path", [""])[0])
            return self._send(200, json.dumps(f)) if f else self._send(404, '{"error": "not found"}')
        if path == "/api/evidence":
            return self._send(200, json.dumps(evidence()))
        if path == "/api/attempt":
            a = attempt(q.get("path", [""])[0])
            return self._send(200, json.dumps(a)) if a else self._send(404, '{"error": "not found"}')
        m = re.match(r"^/api/task/(.+)$", path)
        if m and TASK_ID.match(m.group(1)) and (ROOT / "tasks" / m.group(1)).is_dir():
            return self._send(200, json.dumps(task(m.group(1))))
        self._send(404, '{"error": "not found"}')

    def log_message(self, *args):  # keep the terminal quiet
        pass


def serve(port=8765, host="127.0.0.1"):
    print(f"dashboard: http://{host}:{port}  (Ctrl+C to stop)", flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()
