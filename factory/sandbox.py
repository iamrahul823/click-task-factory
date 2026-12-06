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


# The pinned base image is multi-arch, and the interpreter binaries differ per CPU type, so the
# toolchain hash does too. One line per CPU type lets a task verify on Intel/AMD and Apple Silicon.
# Each value was measured with `integrity.sh print` on that CPU type (evidence/PORTABILITY.md).
TOOLCHAIN = {
    "x86_64": "c42477f42f953f8823863faff336e96dff721c2efa5ae1405e8193611ff0eb4f",
    "aarch64": "e6adad3da3a662ce395a6e2aa46156f81bb38c32a708938a7cc5b11bff98ea4f",
}


@functools.lru_cache
def integrity(image, commit):
    """Expected verifier hashes of a freshly built task image: one toolchain line per CPU type
    (the native one measured now and checked against TOOLCHAIN), then the base-file hash."""
    p = subprocess.run(["docker", "run", "--rm", "--network=none", "-v", f"{TPL}:/x:ro", image,
                        "bash", "-c", 'echo "arch $HOSTTYPE"; bash /x/integrity.sh print ' + commit],
                       capture_output=True, text=True, check=True)
    got = dict(line.split(" ", 1) for line in p.stdout.split("\n") if " " in line)
    assert {"arch", "toolchain", "base"} <= got.keys(), p.stdout + p.stderr
    known = TOOLCHAIN.get(got["arch"])
    assert known in (None, got["toolchain"]), f"toolchain drift on {got['arch']}: {got['toolchain']}"
    hashes = {**TOOLCHAIN, got["arch"]: got["toolchain"]}
    return "".join(f"toolchain-{a} {h}\n" for a, h in sorted(hashes.items())) + f"base {got['base']}\n"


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
