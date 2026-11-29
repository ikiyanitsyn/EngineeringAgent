"""Find local model servers and the user's own OpenCode setup, so `ea ask` and `ea opencode` need no settings.

Servers: Ollama (port 11434), LM Studio (1234), llama.cpp's llama-server (8080) - on this machine or another
one on the home network. OpenCode's global config (~/.config/opencode/opencode.json[c]) is read, never written:
a provider defined there (for example a llama-server on the gaming PC, with its API key in a file) is reused.
Secrets are read from files / environment variables only when a request is sent; they are never printed.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

PORTS = {"ollama": 11434, "lmstudio": 1234, "llamacpp": 8080}


def load_jsonc(text: str) -> dict:
    """JSON with // and /* */ comments and trailing commas (OpenCode allows them)."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1]); i += 2; continue
            if c == '"':
                in_str = False
        elif c == '"':
            in_str = True; out.append(c)
        elif text.startswith("//", i):
            j = text.find("\n", i); i = n if j < 0 else j; continue
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2); i = n if j < 0 else j + 2; continue
        else:
            out.append(c)
        i += 1
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", "".join(out)))


def opencode_config_path() -> Path | None:
    env = os.environ.get("OPENCODE_CONFIG")
    if env and Path(env).is_file():
        return Path(env)
    base = Path(os.environ.get("OPENCODE_CONFIG_DIR") or Path.home() / ".config" / "opencode")
    for name in ("opencode.json", "opencode.jsonc"):
        if (base / name).is_file():
            return base / name
    return None


def opencode_config(path: Path | None = None) -> tuple[dict, Path | None]:
    path = path or opencode_config_path()
    if not path:
        return {}, None
    try:
        return load_jsonc(path.read_text(encoding="utf-8-sig")), path
    except Exception:
        return {}, path


def providers(cfg: dict) -> list[dict]:
    """[{name, base, key (raw, e.g. '{file:./qwen.key}'), models: [...]}] from OpenCode 1 or 2 config."""
    out = []
    for name, p in {**(cfg.get("provider") or {}), **(cfg.get("providers") or {})}.items():
        if not isinstance(p, dict):
            continue
        opts = p.get("options") or p.get("settings") or {}
        base = opts.get("baseURL") or opts.get("baseUrl")
        if not base:
            continue
        models = list((p.get("models") or {}).keys())
        out.append({"name": name, "base": base.rstrip("/"), "key": opts.get("apiKey"), "models": models})
    return out


def resolve_secret(raw: str | None, cfg_path: Path | None = None) -> tuple[str | None, str | None]:
    """(value, file) for '{file:...}', '{env:...}' or a literal. The value is for sending only."""
    if not raw:
        return None, None
    m = re.fullmatch(r"\{file:(.+)\}", raw.strip())
    if m:
        f = Path(os.path.expanduser(m.group(1)))
        if not f.is_absolute() and cfg_path:
            f = cfg_path.parent / f
        try:
            return f.read_text(encoding="utf-8-sig").strip(), str(f)
        except OSError:
            return None, str(f)
    m = re.fullmatch(r"\{env:(\w+)\}", raw.strip())
    if m:
        return os.environ.get(m.group(1)), None
    return raw, None


def key_from_file(path: str | None) -> str | None:
    if not path:
        return None
    try:
        return Path(os.path.expanduser(path)).read_text(encoding="utf-8-sig").strip() or None
    except OSError:
        return None


def probe(base: str, key: str | None = None, timeout: float = 2.5) -> list[str] | None:
    """Model ids an OpenAI-style server offers at base (…/v1). None = not reachable; [] = reachable, locked."""
    req = urllib.request.Request(base.rstrip("/") + "/models",
                                 headers={"Authorization": f"Bearer {key}"} if key else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return [] if e.code in (401, 403) else None
    except Exception:
        return None
    items = data.get("data") or data.get("models") or []
    ids = [m.get("id") or m.get("name") or m.get("model") for m in items if isinstance(m, dict)]
    return [i for i in ids if i and "embed" not in i.lower()]


def opencode_default(timeout: float = 2.5) -> dict | None:
    """The model the user's OpenCode uses by default, if its server answers now:
    {provider, model, base, key, key_file}.  Falls back to any other reachable provider in that config."""
    cfg, path = opencode_config()
    provs = providers(cfg)
    if not provs:
        return None
    want = str(cfg.get("model") or "")
    first, _, wanted_model = want.partition("/")
    order = sorted(provs, key=lambda p: p["name"] != first)
    for p in order:
        key, key_file = resolve_secret(p["key"], path)
        ids = probe(p["base"], key, timeout)
        if ids is None:
            continue
        model = wanted_model if p["name"] == first and wanted_model else None
        if not model:
            from .assistant import pick_local_model
            model = pick_local_model(ids or p["models"])
        if model:
            return {"provider": p["name"], "model": model, "base": p["base"], "key": key, "key_file": key_file,
                    "available": ids or p["models"], "config": str(path)}
    return None
