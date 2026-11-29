"""`ea opencode`: finds a local model server, picks Qwen 3.6, writes an OpenCode 1 or 2 config."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from engagent import opencode_setup as oc


def _serve(payloads, bind="127.0.0.1"):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            body = payloads.get(self.path)
            if body is None:
                self.send_response(404); self.end_headers(); return
            out = json.dumps(body).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass
    srv = HTTPServer((bind, 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


@pytest.fixture
def lmstudio(monkeypatch):
    srv = _serve({"/v1/models": {"data": [{"id": "text-embedding-nomic"}, {"id": "qwen/qwen3.6-27b"},
                                          {"id": "google/gemma-3-12b"}]}})
    monkeypatch.setitem(oc.PORTS, "lmstudio", srv.server_port)
    monkeypatch.setitem(oc.PORTS, "ollama", 9)          # nothing listens there
    yield srv
    srv.shutdown()


def test_lm_studio_v2_config(lmstudio, tmp_path, monkeypatch):
    monkeypatch.setattr(oc, "opencode_major", lambda *a: 2)
    res = oc.setup(host="127.0.0.1", repo=tmp_path)
    assert res["ok"] and res["backend"] == "lmstudio" and res["model"] == "qwen/qwen3.6-27b"
    cfg = json.loads((tmp_path / "opencode.json").read_text())
    assert cfg["model"] == "lmstudio/qwen/qwen3.6-27b"
    assert cfg["providers"]["lmstudio"]["settings"]["baseURL"].endswith(f":{lmstudio.server_port}/v1")
    assert cfg["mcp"]["servers"]["engineering-agent"]["disabled"] is True
    assert "docs/LOCAL-AGENT.md" in cfg["instructions"]
    assert res["ea_env"] is None                          # local: `ea ask` finds LM Studio by itself


def test_v1_config_and_backup(lmstudio, tmp_path, monkeypatch):
    monkeypatch.setattr(oc, "opencode_major", lambda *a: 1)
    (tmp_path / "opencode.json").write_text('{"model": "mine"}')
    res = oc.setup(host="127.0.0.1", repo=tmp_path, mcp=True)
    cfg = json.loads((tmp_path / "opencode.json").read_text())
    p = cfg["provider"]["lmstudio"]
    assert p["npm"] == "@ai-sdk/openai-compatible" and "qwen/qwen3.6-27b" in p["models"]
    assert p["models"]["qwen/qwen3.6-27b"]["limit"]["context"] == oc.CONTEXT
    assert cfg["mcp"]["engineering-agent"]["enabled"] is True
    assert (tmp_path / "opencode.json.bak").read_text() == '{"model": "mine"}' and res["backup"]


def test_remote_ollama_gives_ea_settings(tmp_path, monkeypatch):
    srv = _serve({"/api/tags": {"models": [{"name": "qwen2.5-coder:7b"}, {"name": "qwen3.6:27b"}]}}, bind="127.0.0.2")
    monkeypatch.setitem(oc.PORTS, "ollama", srv.server_port)
    monkeypatch.setattr(oc, "opencode_major", lambda *a: 2)
    try:
        res = oc.setup(backend="ollama", host="127.0.0.2", repo=tmp_path, dry_run=True)
    finally:
        srv.shutdown()
    assert res["model"] == "qwen3.6:27b" and not (tmp_path / "opencode.json").exists()
    assert res["ea_env"]["ENGAGENT_LLM_MODEL"] == "qwen3.6:27b"
    assert any("setx ENGAGENT_LLM_URL" in l for l in oc.lines(res))


def test_no_server_explains(monkeypatch, tmp_path):
    monkeypatch.setitem(oc.PORTS, "ollama", 9)
    monkeypatch.setitem(oc.PORTS, "lmstudio", 9)
    res = oc.setup(repo=tmp_path)
    assert not res["ok"] and len(res["problems"]) == 2
    assert "Developer tab" in " ".join(oc.lines(res))
