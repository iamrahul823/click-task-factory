"""Docker sandbox: build the base image once, then run pytest on (base + patch + tests)."""

import functools
import json
import subprocess
import tempfile
from pathlib import Path

TPL = Path(__file__).resolve().parent / "templates"
PLUGIN = (TPL / "results_plugin.py").read_text()


def dockerfile(commit, tag):
    return (TPL / "Dockerfile").read_text().replace("{commit}", commit).replace("{tag}", tag)


def build(commit, tag):
    image = f"ctf-click-base:{commit[:12]}"
    subprocess.run(["docker", "build", "-q", "-t", image, "-"], input=dockerfile(commit, tag),
                   text=True, check=True, capture_output=True)
    return image


@functools.lru_cache
def integrity(image, commit):
    """Expected verifier hashes (toolchain, base files) of a freshly built task image."""
    p = subprocess.run(["docker", "run", "--rm", "--network=none", "-v", f"{TPL}:/x:ro", image,
                        "bash", "/x/integrity.sh", "print", commit], capture_output=True, text=True, check=True)
    assert p.stdout.startswith("toolchain "), p.stdout + p.stderr
    return p.stdout


def run(image, patch="", files=None, targets="tests"):
    """Return ({nodeid: outcome} or None if pytest crashed, log tail).

    `patch` is applied with git apply; `files` (name -> text) are copied into tests/.
    Runs with --network=none, like a graded task.
    """
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "p.patch").write_text(patch)
        (d / "results_plugin.py").write_text(PLUGIN)
        for name, text in (files or {}).items():
            (d / name).write_text(text)
        script = (
            "cd /app && { [ ! -s /x/p.patch ] || git apply --whitespace=nowarn /x/p.patch; } "
            "&& { cp /x/test_feature_*.py tests/ 2>/dev/null; true; } "
            "&& PYTHONPATH=/x RESULTS_JSON=/x/r.json "
            f"python -m pytest -p results_plugin -p no:cacheprovider -q {targets}"
        )
        p = subprocess.run(["docker", "run", "--rm", "--network=none", "-e", "PYTHONDONTWRITEBYTECODE=1",
                            "-v", f"{d}:/x", image,
                            "bash", "-c", script], capture_output=True, text=True, timeout=1200)
        r = d / "r.json"
        res = json.loads(r.read_text()) if r.exists() else None
        return res, (p.stdout[-8000:] + p.stderr[-3000:])
