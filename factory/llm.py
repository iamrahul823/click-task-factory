"""JSON LLM calls (stdlib only) with a per-step cache that doubles as replay input.

Every response is stored at cache/llm/<key>.json. A cached step is never re-asked, so
an interrupted run resumes, and `--llm replay` rebuilds all tasks with no API key.

Two providers:
  - "anthropic":  Claude via the Messages API (POST <base>/v1/messages).
  - "gemini":     Google Gemini generateContent.
Select with env LLM_PROVIDER (default "gemini"). The model that answered each step
is recorded in the cache file, so replay and audit are provider-agnostic.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "llm"
MODE = "live"  # "live" or "replay"; set by the CLI
PROVIDER = os.environ.get("LLM_PROVIDER", "gemini")

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"

MODELS = {  # first model that answers wins; later ones are fallbacks on quota/outage
    "gemini": {
        "pro": ["gemini-3.1-pro-preview", "gemini-pro-latest", "gemini-3.8-flash"],
        "flash": ["gemini-3.8-flash", "gemini-flash-latest", "gemini-3.5-flash"],
    },
    "anthropic": {  # Claude via the Messages API
        "pro": ["claude-sonnet-4-6", "claude-opus-4-8"],
        "flash": ["claude-haiku-4-5", "claude-sonnet-4-6"],
    },
}

_ENV_VAR = {"gemini": "GEMINI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}
_JSON_ONLY = "You output only a single JSON value. No prose, no explanation, no markdown fences."


def _env(name):
    """Read an env var, falling back to a KEY=VALUE line in the repo-root .env."""
    val = os.environ.get(name)
    if not val:
        env = ROOT / ".env"
        if env.exists():
            m = re.search(rf"^{name}\s*=\s*['\"]?([^'\"\s]+)", env.read_text(), re.M)
            val = m and m.group(1)
    return val


def _key():
    var = _ENV_VAR[PROVIDER]
    val = _env(var)
    if not val:
        raise RuntimeError(f"{var} not set (env or .env); use --llm replay")
    return val


def _anthropic_base():
    return (_env("ANTHROPIC_BASE_URL") or "https://api.anthropic.com").rstrip("/")


def _parse_json(text):
    """Claude sometimes wraps JSON in ```json fences or stray prose. Extract the JSON value."""
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\n?", "", t)
        t = re.sub(r"\n?```$", "", t.strip())
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"(\{.*\}|\[.*\])", t, re.S)  # largest brace/bracket span
        if not m:
            raise
        return json.loads(m.group(1))


def _call_gemini(model, prompt, key):
    body = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
    }).encode()
    req = urllib.request.Request(GEMINI_URL.format(model), body, {
        "x-goog-api-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        parts = json.load(r)["candidates"][0]["content"]["parts"]
    return json.loads("".join(p["text"] for p in parts if not p.get("thought")))


def _call_anthropic(model, prompt, key):
    body = json.dumps({
        "model": model,
        "max_tokens": 20000,
        "temperature": 0.4,
        "system": _JSON_ONLY,
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(f"{_anthropic_base()}/v1/messages", body, {
        "x-api-key": key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        data = json.load(r)
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    if not text:
        raise json.JSONDecodeError("empty content", "", 0)
    return _parse_json(text)


def _call(model, prompt, key):
    return (_call_anthropic if PROVIDER == "anthropic" else _call_gemini)(model, prompt, key)


def ask(key, prompt, tier="flash"):
    """Return the JSON answer for cache step `key` (e.g. 'duration-type/implement-0')."""
    f = CACHE / f"{key}.json"
    if f.exists():
        return json.loads(f.read_text())["response"]
    if MODE == "replay":
        raise RuntimeError(f"replay cache miss: {f}")
    api_key, err = _key(), None
    for model in MODELS[PROVIDER][tier]:
        for wait in (0, 20, 60):
            time.sleep(wait)
            try:
                resp = _call(model, prompt, api_key)
            except urllib.error.HTTPError as e:
                err = f"{model}: HTTP {e.code} {e.read()[:300]!r}"
                if e.code in (429, 500, 502, 503):
                    continue
                break  # other 4xx (incl. 402 depletion): try next model
            except (json.JSONDecodeError, KeyError, TimeoutError, urllib.error.URLError) as e:
                err = f"{model}: {type(e).__name__} {e}"
                continue
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps({"model": model, "response": resp}, indent=1))
            return resp
    raise RuntimeError(f"all {PROVIDER} models failed: {err}")


def model_of(key):
    f = CACHE / f"{key}.json"
    return json.loads(f.read_text())["model"] if f.exists() else None
