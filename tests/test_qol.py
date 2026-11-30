"""Quality of life: `ea "plain English"`, `ea jobs`, `ea last`, forgiving material names."""
import json

from engagent import cli, quick


def test_plain_english_without_ask(monkeypatch):
    seen = {}
    monkeypatch.setattr(cli, "cmd_ask", lambda a: seen.setdefault("text", a.text) and 0)
    parser = cli.build_parser()
    for sp in parser._actions:
        if hasattr(sp, "choices") and isinstance(sp.choices, dict) and "ask" in sp.choices:
            sp.choices["ask"].set_defaults(fn=cli.cmd_ask)
    monkeypatch.setattr(cli, "build_parser", lambda: parser)
    cli.main(["printable PETG box 100x70x40 with 2 mm walls"])
    assert seen["text"] == ["printable PETG box 100x70x40 with 2 mm walls"]


def test_jobs_and_last(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ENGAGENT_ROOT", str(tmp_path))
    j = tmp_path / "jobs" / "01-bar"
    j.mkdir(parents=True)
    (j / "results.json").write_text(json.dumps({"verdict": "PASS", "title": "bar", "metrics": {
        "max_displacement": {"label": "Maximum displacement", "value": 0.5, "kind": "length"}}}))
    (j / "report.pdf").write_bytes(b"%PDF-1.4")
    monkeypatch.setattr(quick, "jobs_dir", lambda: tmp_path / "jobs")
    assert cli.main(["jobs"]) == 0
    out = capsys.readouterr().out
    assert "01-bar" in out and "PASS" in out and "0.5 mm" in out
    assert cli.main(["last"]) == 0
    assert "report.pdf" in capsys.readouterr().out


def test_material_words():
    assert quick.resolve_material("6061") == "al_6061_t6"
    assert quick.resolve_material("stainless 304") == "stainless_304"
    assert quick.resolve_material("Invar") == "invar_36"
    assert quick.resolve_material("unobtainium") == "unobtainium"


def test_bare_ea_ask_in_prose_is_ignored():
    from engagent import request
    out = request.run_request("Plan: the sheet says to use `ea ask` for this.\n```bash\nea units metric\n```")
    assert not any("not allowed" in e for e in out["errors"])
