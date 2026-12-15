"""`ea opencode`: connect OpenCode (the open-source coding agent) to a local model, so the agent works with no
cloud account.

* If your own OpenCode is already set up (~/.config/opencode/opencode.json - e.g. a llama-server on the gaming
  PC plus LM Studio on the laptop), it is reused as it is: only the EngineeringAgent instructions are added,
  and if the default model's server is off, the next one that answers is chosen.
* Otherwise it finds Ollama (11434), LM Studio (1234) or llama.cpp's llama-server (8080) on this machine or
  `--host`, picks the best model (Qwen4, then Qwen 3.6) and defines the provider.

It detects OpenCode 1 or 2 (their formats differ) and writes `opencode.json` in this repository folder only
(git-ignored); the global OpenCode settings are never changed. API keys stay in their files.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from . import assistant, localai

PORTS = localai.PORTS
CONTEXT = 32768                 # tokens: AGENTS.md + CLAUDE.md + the request sheet + tool output fit easily
OUTPUT = 8192
LABEL = {"ollama": "Ollama", "lmstudio": "LM Studio", "llamacpp": "llama.cpp"}
INSTRUCTIONS = ["docs/LOCAL-AGENT.md", "docs/CHATBOT-PROMPT.md"]


def root() -> Path:
    return Path(__file__).resolve().parent.parent


def models(backend: str, host: str, key: str | None = None) -> list[str]:
    """Models the server offers ([] when it is not reachable)."""
    base = f"http://{host}:{PORTS[backend]}"
    if backend == "ollama":
        try:
            with localai.urllib.request.urlopen(base + "/api/tags", timeout=3) as r:
                return [m["name"] for m in json.loads(r.read().decode()).get("models", [])]
        except Exception:
            return []
    return localai.probe(base + "/v1", key, 3.0) or []


def find_server(backend: str, host: str, key: str | None = None) -> tuple[str | None, list[str]]:
    """(backend, models) - with backend 'auto': Ollama, then LM Studio, then llama-server."""
    for b in (["ollama", "lmstudio", "llamacpp"] if backend == "auto" else [backend]):
        names = models(b, host, key)
        if names:
            return b, names
    return (None if backend == "auto" else backend), []


def opencode_major(exe: str | None = None) -> int | None:
    exe = exe or shutil.which("opencode")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return None
    m = re.search(r"(\d+)\.\d+", out or "")
    return int(m.group(1)) if m else None


def mcp_command(repo: Path) -> str:
    win = repo / ".venv" / "Scripts" / "engagent-mcp.exe"
    return str(win if os.name == "nt" or win.exists() else repo / ".venv" / "bin" / "engagent-mcp")


def _base_cfg(major: int, repo: Path, mcp: bool) -> dict:
    env = {"ENGAGENT_ROOT": str(repo)}
    cfg: dict = {"$schema": "https://opencode.ai/config.json", "instructions": list(INSTRUCTIONS)}
    if major >= 2:
        cfg["mcp"] = {"servers": {"engineering-agent": {"type": "local", "command": [mcp_command(repo)],
                                                        "environment": env, "disabled": not mcp}}}
    else:
        cfg["mcp"] = {"engineering-agent": {"type": "local", "command": [mcp_command(repo)],
                                            "environment": env, "enabled": bool(mcp)}}
    return cfg


def build(major: int, backend: str, host: str, model: str, repo: Path, mcp: bool,
          key_file: str | None = None) -> dict:
    """opencode.json defining a provider for the server found (OpenCode 1 or 2 format)."""
    base = f"http://{host}:{PORTS[backend]}/v1"
    label = LABEL[backend] + ("" if host in ("localhost", "127.0.0.1") else f" on {host}")
    key = {"apiKey": "{file:" + Path(key_file).expanduser().as_posix() + "}"} if key_file else {}
    cfg = _base_cfg(major, repo, mcp)
    cfg["model"] = f"{backend}/{model}"
    if major >= 2:
        if backend == "llamacpp":          # not a built-in runtime in OpenCode 2: an OpenAI-compatible provider
            cfg["providers"] = {backend: {"name": label, "package": "@opencode/ai/providers/openai-compatible",
                                          "settings": {"baseURL": base, **key},
                                          "models": {model: {"modelID": model,
                                                             "capabilities": {"tools": True, "input": ["text"],
                                                                              "output": ["text"]},
                                                             "limit": {"context": CONTEXT, "output": OUTPUT}}}}}
        else:
            cfg["providers"] = {backend: {"settings": {"baseURL": base, **key}}}
    else:
        cfg["provider"] = {backend: {"npm": "@ai-sdk/openai-compatible", "name": label,
                                     "options": {"baseURL": base, **key},
                                     "models": {model: {"name": f"{model} ({label})",
                                                        "limit": {"context": CONTEXT, "output": OUTPUT}}}}}
    return cfg


def write(cfg: dict, repo: Path) -> tuple[Path, Path | None]:
    """Write <repo>/opencode.json; an existing different file is kept as opencode.json.bak."""
    out, backup = repo / "opencode.json", None
    text = json.dumps(cfg, indent=2) + "\n"
    if out.exists() and out.read_text(encoding="utf-8", errors="replace") != text:
        backup = repo / "opencode.json.bak"
        shutil.copyfile(out, backup)
    out.write_text(text, encoding="utf-8")
    return out, backup


FIRST_MESSAGE = ("Read AGENTS.md and CLAUDE.md and follow them. Run .\\ea.cmd doctor (or ./ea doctor), "
                 "then tell me it is ready.")


def _ea_env(url: str, model: str, key_file: str | None) -> dict:
    env = {"ENGAGENT_LLM_URL": url, "ENGAGENT_LLM_MODEL": model}
    if key_file:
        env["ENGAGENT_LLM_KEY_FILE"] = key_file
    return env


def setup(backend: str = "auto", host: str | None = None, model: str | None = None, major: int | None = None,
          mcp: bool = False, repo: Path | None = None, dry_run: bool = False, key_file: str | None = None,
          reuse: bool = True) -> dict:
    repo = Path(repo or root())
    detected = opencode_major()
    major = major or detected or 2
    problems: list[str] = []

    # 1. the user's own OpenCode setup, when nothing specific was asked for
    if reuse and backend == "auto" and not host and not model:
        own = localai.opencode_default()
        if own:
            cfg = _base_cfg(major, repo, mcp)
            gcfg, _ = localai.opencode_config()
            if str(gcfg.get("model") or "") != f"{own['provider']}/{own['model']}":
                cfg["model"] = f"{own['provider']}/{own['model']}"       # default server is off: use this one
            if re.search(r":1234(/|$)", own["base"]):
                problems.append("LM Studio: load the model with Context Length 32768 (8192 is too small for an agent).")
            res = {"ok": True, "reused": True, "backend": own["provider"], "host": own["base"],
                   "model": own["model"], "available": own["available"], "opencode": detected, "format": major,
                   "config": cfg, "problems": problems, "global": own["config"],
                   "ea_env": None}
            if not dry_run:
                res["file"], res["backup"] = (str(p) if p else None for p in write(cfg, repo))
            return res

    # 2. look for a server
    host = host or "localhost"
    key = localai.key_from_file(key_file)
    found, names = find_server(backend, host, key)
    if not found or not names:
        where = "this PC" if host in ("localhost", "127.0.0.1") else host
        if backend in ("auto", "ollama"):
            problems.append(f"Ollama is not answering on {where} (port 11434) - start the Ollama app"
                            + ("" if where == "this PC" else " and set OLLAMA_HOST=0.0.0.0 on that PC") + ".")
        if backend in ("auto", "lmstudio"):
            problems.append(f"LM Studio's server is not answering on {where} (port 1234) - in LM Studio open the "
                            "Developer tab and switch the server on"
                            + ("" if where == "this PC" else " with 'Serve on Local Network'") + ".")
        if backend in ("auto", "llamacpp"):
            problems.append(f"llama-server is not answering on {where} (port 8080) - start it (e.g. your "
                            "'Qwen ON' shortcut)" + ("" if where == "this PC" else
                                                     " and check that it listens on the network (--host 0.0.0.0)")
                            + ".")
        if not model:
            return {"ok": False, "problems": problems}
        found = found or ("ollama" if backend == "auto" else backend)
    chosen = model or assistant.pick_local_model(names)
    if names and chosen not in names and f"{chosen}:latest" not in names:
        problems.append(f"{chosen} is not offered by the server; it has: {', '.join(names)}")
    if found == "lmstudio":
        problems.append("LM Studio: load the model with Context Length 32768 (8192 is too small for an agent).")
    cfg = build(major, found, host, chosen, repo, mcp, key_file)
    res = {"ok": True, "reused": False, "backend": found, "host": host, "model": chosen, "available": names,
           "opencode": detected, "format": major, "config": cfg, "problems": problems}
    if not dry_run:
        res["file"], res["backup"] = (str(p) if p else None for p in write(cfg, repo))
    url = f"http://{host}:{PORTS[found]}/v1/chat/completions"
    local_ok = host in ("localhost", "127.0.0.1") and found != "llamacpp"     # found by `ea ask` without settings
    res["ea_env"] = None if local_ok else _ea_env(url, chosen, key_file)
    return res


def lines(res: dict) -> list[str]:
    if not res["ok"]:
        return ["No local model server found."] + [f"  - {p}" for p in res["problems"]] + [
            "Then run this again (or name it: ea opencode --backend lmstudio --host 192.168.1.20)."]
    if res.get("reused"):
        out = [f"Your OpenCode setup ({res['global']}) is used as it is: provider '{res['backend']}' "
               f"({res['host']}) -> model {res['model']}."]
        if "model" in res["config"]:
            out.append("  (your default model's server is not answering now, so this one is chosen for this folder)")
    else:
        out = [f"Model server: {LABEL.get(res['backend'], res['backend'])} on {res['host']}  ->  model {res['model']}"]
    if len(res["available"]) > 1:
        out.append(f"  (also offered: {', '.join(n for n in res['available'] if n != res['model'])})")
    if res.get("file"):
        out.append(f"Wrote {res['file']} (OpenCode {res['format']} format; the EngineeringAgent instructions"
                   + (", your global settings untouched" if res.get("reused") else "") + ")"
                   + (f"; your previous one is in {res['backup']}" if res.get("backup") else ""))
    if res["opencode"] is None:
        out += ["OpenCode is not installed yet. Install it (needs Node.js):  npm install -g @opencode/cli",
                "  or download the Windows zip from https://opencode.ai/download, then run this again."]
    out += [f"  ! {p}" for p in res["problems"]]
    out += ["", "Start:  cd to this folder, run  opencode  and send as the first message:", f"  {FIRST_MESSAGE}"]
    if res.get("ea_env"):
        e = res["ea_env"]
        out += ["", "For `ea ask` / `ea bench --model-only` to use the same model, set once (Windows):"]
        out += [f"  setx {k} {v}" for k, v in e.items()]
    out.append("Guide: docs/LOCAL-AI-OPENCODE.md")
    return out
