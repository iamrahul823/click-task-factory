"""Static snapshot of the dashboard, for GitHub Pages.

python3 scripts/export_site.py site

Writes site/index.html (the same factory/ui.html) and every answer the dashboard server would give,
as JSON files under site/api/. Only files tracked by git are exported, so the snapshot shows exactly
what is in the repository. The page reads them because index.html sets window.STATIC_SNAPSHOT.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from factory import ui  # noqa: E402


def fnv(s):
    """32-bit FNV-1a of the UTF-8 path; the page computes the same name (see api() in ui.html)."""
    h = 0x811C9DC5
    for b in s.encode():
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def main(out):
    out = Path(out)
    n = 0

    def put(rel, data):
        nonlocal n
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data), encoding="utf-8")
        n += 1

    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    tracked = [t for t in tracked if t.startswith(ui.READABLE)]
    state = ui.state()
    put("api/state.json", state)
    put("api/evidence.json", ui.evidence())
    for tid in state["tasks"]:
        put(f"api/task/{tid}.json", ui.task(tid))
    for rel in tracked:
        f = ui.file(rel)
        if f:
            put(f"api/file/{fnv(rel)}.json", f)
        if rel.startswith("evidence/agent-eval/") and rel.endswith(".json"):
            a = ui.attempt(rel)
            if a:
                put(f"api/attempt/{fnv(rel)}.json", a)
    page = ui.PAGE.read_text(encoding="utf-8").replace("<script>", "<script>window.STATIC_SNAPSHOT = true;</script>\n<script>", 1)
    (out / "index.html").write_text(page, encoding="utf-8")
    (out / ".nojekyll").write_text("")
    print(f"{n} JSON files + index.html -> {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "site")
