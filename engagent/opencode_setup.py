"""`ea opencode`: connect OpenCode (the open-source coding agent) to a local model - Ollama on this PC or on
another PC on the home network, or LM Studio's server - so the agent works with no cloud account.

It finds the model server, picks the best installed model (Qwen 3.6 first), detects OpenCode 1 or 2 (their
config formats differ) and writes `opencode.json` in the repository folder (git-ignored, so your global
OpenCode settings stay as they are). OpenCode then reads AGENTS.md and CLAUDE.md here by itself.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.request
from pathlib import Path

from . import assistant

PORTS = {"ollama": 11434, "lmstudio": 1234}
CONTEXT = 32768                 # tokens: AGENTS.md + CLAUDE.md + the request sheet + tool output fit easily
OUTPUT = 8192


def root() -> Path:
    return Path(__file__).resolve().parent.parent


def _get(url: str, timeout: float = 3.0):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode())


def models(backend: str, host: str) -> list[str]:
    """Models the server offers ([] when it is not reachable)."""
    base = f"http://{host}:{PORTS[backend]}"
    try:
        if backend == "ollama":
            return [m["name"] for m in _get(base + "/api/tags").get("models", [])]
        ids = [m["id"] for m in _get(base + "/v1/models").get("data", [])]
        return [i for i in ids if "embed" not in i.lower()]
    except Exception:
        return []


def find_server(backend: str, host: str) -> tuple[str | None, list[str]]:
    """(backend, models) - with backend 'auto', Ollama is tried first, then LM Studio."""
    for b in (["ollama", "lmstudio"] if backend == "auto" else [backend]):
        names = models(b, host)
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


def build(major: int, backend: str, host: str, model: str, repo: Path, mcp: bool) -> dict:
    """The opencode.json content for OpenCode 1 or 2."""
    base = f"http://{host}:{PORTS[backend]}/v1"
    label = {"ollama": "Ollama", "lmstudio": "LM Studio"}[backend] + ("" if host in ("localhost", "127.0.0.1")
                                                                       else f" on {host}")
    env = {"ENGAGENT_ROOT": str(repo)}
    cfg: dict = {"$schema": "https://opencode.ai/config.json", "model": f"{backend}/{model}",
                 "instructions": ["docs/LOCAL-AGENT.md", "docs/CHATBOT-PROMPT.md"]}
    if major >= 2:
        cfg["providers"] = {backend: {"settings": {"baseURL": base}}}
        cfg["mcp"] = {"servers": {"engineering-agent": {"type": "local", "command": [mcp_command(repo)],
                                                        "environment": env, "disabled": not mcp}}}
    else:
        cfg["provider"] = {backend: {"npm": "@ai-sdk/openai-compatible", "name": label,
                                     "options": {"baseURL": base},
                                     "models": {model: {"name": f"{model} ({label})",
                                                        "limit": {"context": CONTEXT, "output": OUTPUT}}}}}
        cfg["mcp"] = {"engineering-agent": {"type": "local", "command": [mcp_command(repo)],
                                            "environment": env, "enabled": bool(mcp)}}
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


def setup(backend: str = "auto", host: str = "localhost", model: str | None = None, major: int | None = None,
          mcp: bool = False, repo: Path | None = None, dry_run: bool = False) -> dict:
    repo = Path(repo or root())
    found, names = find_server(backend, host)
    problems: list[str] = []
    if not found or not names:
        where = "this PC" if host in ("localhost", "127.0.0.1") else host
        if backend in ("auto", "ollama"):
            problems.append(f"Ollama is not answering on {where} (port 11434) - start the Ollama app"
                            + ("" if where == "this PC" else " and set OLLAMA_HOST=0.0.0.0 on that PC") + ".")
        if backend in ("auto", "lmstudio"):
            problems.append(f"LM Studio's server is not answering on {where} (port 1234) - in LM Studio open the "
                            "Developer tab and switch the server on"
                            + ("" if where == "this PC" else " with 'Serve on Local Network'") + ".")
        if not model:
            return {"ok": False, "problems": problems}
        found = found or ("ollama" if backend == "auto" else backend)
    chosen = model or assistant.pick_local_model(names)
    if names and chosen not in names and f"{chosen}:latest" not in names:
        problems.append(f"{chosen} is not installed on the server; it has: {', '.join(names)}")
    detected = opencode_major()
    major = major or detected or 2
    cfg = build(major, found, host, chosen, repo, mcp)
    res = {"ok": True, "backend": found, "host": host, "model": chosen, "available": names,
           "opencode": detected, "format": major, "config": cfg, "problems": problems}
    if not dry_run:
        res["file"], res["backup"] = (str(p) if p else None for p in write(cfg, repo))
    url = f"http://{host}:{PORTS[found]}/v1/chat/completions"
    res["ea_env"] = None if host in ("localhost", "127.0.0.1") else {
        "ENGAGENT_LLM_URL": url, "ENGAGENT_LLM_MODEL": chosen}
    return res


def lines(res: dict) -> list[str]:
    if not res["ok"]:
        return ["No local model server found."] + [f"  - {p}" for p in res["problems"]] + [
            "Then run this again (or name it: ea opencode --backend lmstudio --host 192.168.1.20)."]
    out = [f"Model server: {res['backend']} on {res['host']}  ->  model {res['model']}"]
    if len(res["available"]) > 1:
        out.append(f"  (also installed: {', '.join(n for n in res['available'] if n != res['model'])})")
    if res.get("file"):
        out.append(f"Wrote {res['file']} (OpenCode {res['format']} format)"
                   + (f"; your previous one is in {res['backup']}" if res.get("backup") else ""))
    if res["opencode"] is None:
        out += ["OpenCode is not installed yet. Install it (needs Node.js):  npm install -g @opencode/cli",
                "  or download the Windows zip from https://opencode.ai/download, then run this again."]
    out += [f"  ! {p}" for p in res["problems"]]
    out += ["", "Start:  cd to this folder, run  opencode  and send as the first message:", f"  {FIRST_MESSAGE}"]
    if res.get("ea_env"):
        e = res["ea_env"]
        out += ["", "For `ea ask` / `ea bench --model-only` to use the same remote model, set once:",
                f"  Windows:  setx ENGAGENT_LLM_URL {e['ENGAGENT_LLM_URL']}  &  setx ENGAGENT_LLM_MODEL {e['ENGAGENT_LLM_MODEL']}",
                f"  macOS:    export ENGAGENT_LLM_URL={e['ENGAGENT_LLM_URL']} ENGAGENT_LLM_MODEL={e['ENGAGENT_LLM_MODEL']}"]
    out.append("Guide: docs/LOCAL-AI-OPENCODE.md")
    return out
