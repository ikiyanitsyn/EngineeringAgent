"""Printed parts from meshes: repair / place / features (engagent.mesh), Thingiverse and concept adapters
(against fake servers - no keys, no network), and `ea make <mesh | thing: | concept:>` end to end."""
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")
pytest.importorskip("manifold3d")

from engagent import concept, mesh as M, quick, thingiverse  # noqa: E402


def _stl(tmp_path, m, name="in.stl"):
    p = tmp_path / name
    m.export(str(p))
    return p


def test_voxel_rebuild_of_a_triangle_soup(tmp_path):
    a = trimesh.creation.icosphere(3, radius=15)
    b = trimesh.creation.box((40, 8, 8))                   # overlapping bodies, one surface soup
    soup = trimesh.util.concatenate([a, b])
    soup.update_faces(np.arange(len(soup.faces))[5:])      # and a few faces missing
    m, notes = M.repair(M.load(_stl(tmp_path, soup)))
    assert m.is_watertight and len(m.split()) == 1
    assert m.volume > 4 / 3 * np.pi * 15 ** 3 * 0.9        # solid, not a shell


def test_repair_rebuilds_an_open_surface(tmp_path):
    s = trimesh.creation.icosphere(4, radius=20)
    s.update_faces(np.arange(len(s.faces))[30:])           # a hole ~8 mm wide
    m = M.load(_stl(tmp_path, s))
    assert not m.is_watertight
    m, notes = M.repair(m)
    assert m.is_watertight and ("capped" in " ".join(notes) or "rebuilt" in " ".join(notes))
    assert m.volume == pytest.approx(4 / 3 * np.pi * 20 ** 3, rel=0.06)   # a solid ball, not a shell


def test_place_and_features(tmp_path):
    m = M.load(_stl(tmp_path, trimesh.creation.box((40, 20, 10))))
    m, notes = M.place(m, size=80)
    assert max(m.extents) == pytest.approx(80, rel=1e-6) and m.bounds[0][2] == pytest.approx(0, abs=1e-9)
    v0 = m.volume
    m, notes = M.apply_features(m, [M.parse_feature("pocket", "10,3@0,0"), M.parse_feature("hole", "4@20,0,0")])
    assert m.is_watertight
    removed = np.pi * 25 * 3 + np.pi * 4 * min(m.extents)    # pocket + a through hole across the short side
    assert v0 - m.volume == pytest.approx(removed, rel=0.08)
    with pytest.raises(ValueError):
        M.parse_feature("hole", "4 at 0,0,0")


def test_make_from_an_stl(tmp_path):
    src = _stl(tmp_path, trimesh.creation.cylinder(radius=15, height=10))
    r = quick.make(str(src), folder=tmp_path / "job", print_material="petg", report=False,
                   mesh_opts={"size": 60, "pockets": ["10,3@0,0"]})
    assert r["cad"]["valid"] and max(r["cad"]["bbox_size"]) == pytest.approx(60, rel=1e-3)
    assert r["print"]["status"] in ("PASS", "WARN") and (tmp_path / "job" / "part.3mf").exists()
    assert json.loads((tmp_path / "job" / "job.json").read_text())["geometry"]["mesh"] == "in.stl"


# ---------------------------------------------------------------- fake services
def _serve(handler):
    srv = HTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}"


def _cube_stl() -> bytes:
    buf = io.BytesIO()
    trimesh.creation.box((20, 20, 20)).export(buf, file_type="stl")
    return buf.getvalue()


def test_thingiverse_search_and_fetch(tmp_path, monkeypatch):
    seen = []

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.path, self.headers.get("Authorization")))
            if self.path.startswith("/search/"):
                body = {"total": 1, "hits": [{"id": 42, "name": "Cable clip", "creator": {"name": "maker"},
                                              "like_count": 7, "public_url": "https://www.thingiverse.com/thing:42"}]}
            elif self.path == "/things/42":
                body = {"id": 42, "name": "Cable clip", "creator": {"name": "maker"},
                        "public_url": "https://www.thingiverse.com/thing:42",
                        "license": "Creative Commons - Attribution - Non-Commercial"}
            elif self.path == "/things/42/files":
                body = [{"name": "readme.txt", "size": 10, "download_url": f"{base}/dl/readme"},
                        {"name": "clip_small.stl", "size": 100, "download_url": f"{base}/dl/small"},
                        {"name": "clip.stl", "size": 5000, "download_url": f"{base}/dl/clip"}]
            elif self.path == "/dl/clip":
                data = _cube_stl()
                self.send_response(200); self.end_headers(); self.wfile.write(data); return
            else:
                self.send_response(404); self.end_headers(); return
            out = json.dumps(body).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv, base = _serve(H)
    monkeypatch.setattr(thingiverse, "API", base)
    monkeypatch.delenv("THINGIVERSE_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="app token"):
        thingiverse.search("clip")
    monkeypatch.setenv("THINGIVERSE_TOKEN", "tok123")
    try:
        hits = thingiverse.search("cable clip", 3)
        assert hits[0]["id"] == 42 and hits[0]["author"] == "maker"
        r = quick.make("thing:42", folder=tmp_path / "t", print_material="petg", report=False,
                       mesh_opts={"size": 30})
    finally:
        srv.shutdown()
    assert all(a == "Bearer tok123" for _, a in seen)
    credit = (tmp_path / "t" / "ATTRIBUTION.txt").read_text()
    assert "maker" in credit and "NON-COMMERCIAL" in credit and "clip.stl" in credit
    assert "tok123" not in json.dumps(r, default=str) and "tok123" not in credit     # the token is never kept
    assert max(r["cad"]["bbox_size"]) == pytest.approx(30, rel=1e-3)


def test_meshy_text_to_3d(tmp_path, monkeypatch):
    posts = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            posts.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            out = json.dumps({"result": "task-0001"}).encode()
            self.send_response(200); self.end_headers(); self.wfile.write(out)

        def do_GET(self):
            if self.path.startswith("/openapi/v2/text-to-3d/task-0001"):
                out = json.dumps({"id": "task-0001", "status": "SUCCEEDED", "progress": 100,
                                  "consumed_credits": 5,
                                  "model_urls": {"stl": f"{base}/files/model.stl"}}).encode()
            elif self.path == "/files/model.stl":
                out = _cube_stl()
            else:
                self.send_response(404); self.end_headers(); return
            self.send_response(200); self.end_headers(); self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv, base = _serve(H)
    monkeypatch.setattr(concept, "MESHY", base)
    monkeypatch.setenv("MESHY_API_KEY", "msy_test")
    monkeypatch.delenv("ENGAGENT_CONCEPT", raising=False)
    try:
        r = quick.make('concept:a low-poly fox', folder=tmp_path / "c", print_material="petg", report=False,
                       mesh_opts={"size": 50, "flat_base": 0.5})
    finally:
        srv.shutdown()
    assert posts[0]["mode"] == "preview" and posts[0]["prompt"] == "a low-poly fox" and "stl" in posts[0]["target_formats"]
    assert r["cad"]["valid"] and "Meshy" in (tmp_path / "c" / "ATTRIBUTION.txt").read_text()


def test_local_generator_needs_a_picture(tmp_path, monkeypatch):
    monkeypatch.delenv("MESHY_API_KEY", raising=False)
    monkeypatch.setenv("ENGAGENT_TEXT3D_URL", "http://127.0.0.1:9")
    monkeypatch.delenv("ENGAGENT_CONCEPT", raising=False)
    with pytest.raises(RuntimeError, match="PICTURE only"):
        concept.generate("concept:a fox", tmp_path)
    monkeypatch.delenv("ENGAGENT_TEXT3D_URL")
    with pytest.raises(RuntimeError, match="No 3D generator"):
        concept.generate("concept:a fox", tmp_path)


def test_glb_is_turned_z_up_and_files_keep_their_orientation(tmp_path):
    tall = trimesh.creation.box((10, 40, 10))                # tall along Y, as a glTF figure would be
    p = tmp_path / "fig.glb"
    tall.export(str(p))
    m = M.load(p)
    assert m.extents[2] == pytest.approx(40)                 # Y-up file -> stands along Z
    s = M.load(_stl(tmp_path, tall), up="y")
    assert s.extents[2] == pytest.approx(40)
    m, notes = M.place(M.load(_stl(tmp_path, trimesh.creation.box((10, 10, 40)))))
    assert m.extents[2] == pytest.approx(40) and not notes  # kept as drawn: no silent re-orientation


def test_open_bottom_is_capped_not_bridged(tmp_path):
    c = trimesh.creation.cylinder(radius=15, height=30, sections=48)
    bottom = np.where(c.triangles_center[:, 2] < -14.9)[0]
    c.update_faces(np.setdiff1d(np.arange(len(c.faces)), bottom))   # an open-bottomed scan
    m, notes = M.repair(M.load(_stl(tmp_path, c)))
    assert m.is_watertight and "capped" in " ".join(notes) and "voxel" not in " ".join(notes)
    assert m.volume == pytest.approx(np.pi * 15 ** 2 * 30, rel=0.03)


def test_bot_reads_a_mesh_request(tmp_path):
    from engagent import cadinput
    (tmp_path / "inbox").mkdir()
    (tmp_path / "inbox" / "fox.stl").write_bytes(_cube_stl())
    assert cadinput.find_meshes("please make inbox/fox.stl printable", tmp_path) == ["inbox/fox.stl"]
    assert cadinput.find_meshes("inbox/missing.stl", tmp_path) == []
    req = cadinput.mesh_request("Make it 60 mm tall with a flat base and a 10 x 3 mm magnet, PLA", "inbox/fox.stl")
    assert req == "ea make inbox/fox.stl --size ,,60 --flat-base 1 --pocket 10.2,3.2@0,0 --print pla"
    assert "--scale 0.5" in cadinput.mesh_request("print it at 50% scale", "a.stl")


def test_bot_unzips_meshes_only(tmp_path, monkeypatch):
    import zipfile
    from engagent import cadinput, drawings
    z = tmp_path / "parts.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("model/fox.stl", _cube_stl())
        f.writestr("readme.txt", "hello")
        f.writestr("../evil.stl", _cube_stl())               # a path in an archive is never kept
    monkeypatch.setattr(drawings, "get_bytes", lambda *a, **k: z.read_bytes())
    got = cadinput.fetch_meshes("https://github.com/user-attachments/files/1/parts.zip", tmp_path / "in")
    assert sorted(p.name for p in got) == ["evil.stl", "fox.stl"] and all(p.parent == tmp_path / "in" for p in got)
