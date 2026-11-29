"""`ea opencode`: finds a local model server, picks Qwen 3.6, writes an OpenCode 1 or 2 config."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from engagent import localai, opencode_setup as oc


@pytest.fixture(autouse=True)
def no_global_opencode(monkeypatch, tmp_path_factory):
    """This machine's own OpenCode settings must not leak into the tests."""
    monkeypatch.setenv("OPENCODE_CONFIG_DIR", str(tmp_path_factory.mktemp("noconfig")))
    monkeypatch.delenv("OPENCODE_CONFIG", raising=False)
    monkeypatch.setitem(oc.PORTS, "llamacpp", 9)


def _serve(payloads, bind="127.0.0.1", key=None):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if key and self.headers.get("Authorization") != f"Bearer {key}" and self.path != "/v1/models":
                self.send_response(401); self.end_headers(); return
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


def test_llama_server_with_key_file_v1(tmp_path, monkeypatch):
    srv = _serve({"/v1/models": {"object": "list", "data": [{"id": "qwen3.6-35b-a3b"}]}})
    monkeypatch.setitem(oc.PORTS, "llamacpp", srv.server_port)
    monkeypatch.setitem(oc.PORTS, "ollama", 9)
    monkeypatch.setitem(oc.PORTS, "lmstudio", 9)
    monkeypatch.setattr(oc, "opencode_major", lambda *a: 1)
    kf = tmp_path / "api-key.txt"
    kf.write_text("s3cret\n")
    try:
        res = oc.setup(host="127.0.0.1", repo=tmp_path, key_file=str(kf))
    finally:
        srv.shutdown()
    text = (tmp_path / "opencode.json").read_text()
    assert "s3cret" not in text and "s3cret" not in "\n".join(oc.lines(res))      # the key stays in its file
    p = json.loads(text)["provider"]["llamacpp"]
    assert p["options"]["apiKey"] == "{file:" + kf.as_posix() + "}"
    assert res["model"] == "qwen3.6-35b-a3b" and res["ea_env"]["ENGAGENT_LLM_KEY_FILE"] == str(kf)


def test_users_own_opencode_setup_is_reused(tmp_path, monkeypatch):
    """Like the gaming PC + laptop: provider 'pc' (llama-server, key file) is the default; LM Studio the spare."""
    pc = _serve({"/v1/models": {"data": [{"id": "qwen3.6-35b-a3b"}]}}, key="k1")
    lm = _serve({"/v1/models": {"data": [{"id": "qwen/qwen3.6-35b-a3b"}]}})
    cdir = tmp_path / "cfg"
    cdir.mkdir()
    (cdir / "qwen.key").write_text("k1")
    def write_global(pc_port):
        (cdir / "opencode.json").write_text("""{
          // my setup
          "$schema": "https://opencode.ai/config.json",
          "model": "pc/qwen3.6-35b-a3b",
          "provider": {
            "pc": {"npm": "@ai-sdk/openai-compatible",
                   "options": {"baseURL": "http://127.0.0.1:%d/v1", "apiKey": "{file:./qwen.key}"},
                   "models": {"qwen3.6-35b-a3b": {}}},
            "lmstudio": {"npm": "@ai-sdk/openai-compatible",
                         "options": {"baseURL": "http://127.0.0.1:%d/v1"},
                         "models": {"qwen/qwen3.6-35b-a3b": {}}},
          },
        }""" % (pc_port, lm.server_port))
    monkeypatch.setenv("OPENCODE_CONFIG_DIR", str(cdir))
    monkeypatch.setattr(oc, "opencode_major", lambda *a: 1)
    repo = tmp_path / "repo"
    repo.mkdir()
    try:
        write_global(pc.server_port)
        res = oc.setup(repo=repo)
        assert res["reused"] and res["backend"] == "pc" and res["model"] == "qwen3.6-35b-a3b"
        cfg = json.loads((repo / "opencode.json").read_text())
        assert "model" not in cfg and "provider" not in cfg and cfg["instructions"]   # global default kept
        own = localai.opencode_default()
        assert own["key"] == "k1" and own["base"].endswith(f":{pc.server_port}/v1")
        write_global(9)                                     # the PC's Qwen is off (gaming): LM Studio answers
        res = oc.setup(repo=repo)
        assert res["backend"] == "lmstudio"
        assert json.loads((repo / "opencode.json").read_text())["model"] == "lmstudio/qwen/qwen3.6-35b-a3b"
    finally:
        pc.shutdown(); lm.shutdown()


def test_jsonc():
    assert localai.load_jsonc('{"a": "http://x//y", /* c */ "b": [1,2,], // end\n}') == {"a": "http://x//y",
                                                                                        "b": [1, 2]}


def test_no_server_explains(monkeypatch, tmp_path):
    monkeypatch.setitem(oc.PORTS, "ollama", 9)
    monkeypatch.setitem(oc.PORTS, "lmstudio", 9)
    res = oc.setup(repo=tmp_path)
    assert not res["ok"] and len(res["problems"]) == 3
    assert "Developer tab" in " ".join(oc.lines(res))
