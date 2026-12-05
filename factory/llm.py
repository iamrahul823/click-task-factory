"""Gemini JSON calls (stdlib only) with a per-step cache that doubles as replay input.

Every response is stored at cache/llm/<key>.json. A cached step is never re-asked, so
an interrupted run resumes, and `--llm replay` rebuilds all tasks with no API key.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parent.parent / "cache" / "llm"
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
MODELS = {  # first model that answers wins; later ones are fallbacks on quota/outage
    "pro": ["gemini-3.1-pro-preview", "gemini-pro-latest", "gemini-3.8-flash"],
    "flash": ["gemini-3.8-flash", "gemini-flash-latest", "gemini-3.5-flash"],
}
MODE = "live"  # "live" or "replay"; set by the CLI


def _key():
    key = os.environ.get("GEMINI_API_KEY")
    env = Path(__file__).resolve().parent.parent / ".env"
    if not key and env.exists():
        m = re.search(r"^GEMINI_API_KEY\s*=\s*['\"]?([^'\"\s]+)", env.read_text(), re.M)
        key = m and m.group(1)
    if not key:
        raise RuntimeError("GEMINI_API_KEY not set (env or .env); use --llm replay")
    return key


def _call(model, prompt, key):
    body = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
    }).encode()
    req = urllib.request.Request(URL.format(model), body, {
        "x-goog-api-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        parts = json.load(r)["candidates"][0]["content"]["parts"]
    return json.loads("".join(p["text"] for p in parts if not p.get("thought")))


def ask(key, prompt, tier="flash"):
    """Return the JSON answer for cache step `key` (e.g. 'duration-type/implement-0')."""
    f = CACHE / f"{key}.json"
    if f.exists():
        return json.loads(f.read_text())["response"]
    if MODE == "replay":
        raise RuntimeError(f"replay cache miss: {f}")
    api_key, err = _key(), None
    for model in MODELS[tier]:
        for wait in (0, 20, 60):
            time.sleep(wait)
            try:
                resp = _call(model, prompt, api_key)
            except urllib.error.HTTPError as e:
                err = f"{model}: HTTP {e.code} {e.read()[:300]!r}"
                if e.code in (429, 500, 503):
                    continue
                break  # 4xx other than quota: try next model
            except (json.JSONDecodeError, KeyError, TimeoutError, urllib.error.URLError) as e:
                err = f"{model}: {type(e).__name__} {e}"
                continue
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps({"model": model, "response": resp}, indent=1))
            return resp
    raise RuntimeError(f"all Gemini models failed: {err}")


def model_of(key):
    f = CACHE / f"{key}.json"
    return json.loads(f.read_text())["model"] if f.exists() else None
