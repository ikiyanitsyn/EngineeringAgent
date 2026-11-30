"""Concept shapes for printing from words or a picture: a text-to-3D / image-to-3D generator makes a mesh, and
engagent.mesh makes it printable (repair, scale, flat base, holes / pockets, print check).

    ea make concept:"a low-poly fox desk ornament" --size 80 --flat-base 1
    ea make image:sketch.png --size 60

Generators (the first one configured is used; ENGAGENT_CONCEPT=meshy|local picks one):
* Meshy (cloud, paid credits - a preview mesh costs about 5-20 credits): set MESHY_API_KEY
  (meshy.ai/developers/keys). Text and pictures. ENGAGENT_MESHY_MODEL picks the model (default meshy-6-lite,
  the cheapest; 'latest' for the best shapes).
* A local Hunyuan3D-2 server on your PC (free, private; ~6 GB of graphics memory, so not at the same time as
  a local language model): set ENGAGENT_TEXT3D_URL, e.g. http://localhost:8081. Pictures only - its server
  has no text-to-3D. Non-commercial licence (Tencent Hunyuan).

Concept meshes have no exact dimensions and are not for load-bearing parts.
"""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

MESHY = os.environ.get("ENGAGENT_MESHY_API", "https://api.meshy.ai").rstrip("/")
SETUP = ("No 3D generator is set up. Either (1) Meshy (cloud, paid credits): create a key at "
         "meshy.ai/developers/keys and set MESHY_API_KEY once (Windows: setx MESHY_API_KEY <key>); or (2) a local "
         "Hunyuan3D-2 server (free, pictures only): start its api_server.py and set ENGAGENT_TEXT3D_URL="
         "http://localhost:8081. Never paste a key into a chat. Guide: docs/LOCAL-AI-OPENCODE.md section 11.")


def provider() -> str:
    want = os.environ.get("ENGAGENT_CONCEPT", "").lower()
    if want in ("meshy", "local"):
        return want
    if os.environ.get("MESHY_API_KEY"):
        return "meshy"
    if os.environ.get("ENGAGENT_TEXT3D_URL"):
        return "local"
    raise RuntimeError(SETUP)


def _req(url: str, body: dict | None = None, key: str | None = None, timeout: float = 120, raw: bool = False):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "User-Agent": "engagent"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = r.read(300 * 1024 * 1024)
    except urllib.error.HTTPError as e:
        msg = e.read(400).decode("utf-8", "replace")
        hint = {401: "check MESHY_API_KEY", 402: "Meshy needs a paid plan / API credits for this",
                429: "too many requests - wait a minute"}.get(e.code, "")
        raise RuntimeError(f"HTTP {e.code} from {url.split('?')[0]}: {msg[:200]}" + (f" ({hint})" if hint else "")) from e
    return out if raw else json.loads(out.decode("utf-8"))


def _image_data_uri(path: str) -> str:
    p = Path(path)
    data = p.read_bytes()
    mime = "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg" if data[:3] == b"\xff\xd8\xff" else \
        "image/webp" if data[8:12] == b"WEBP" else None
    if not mime:
        raise ValueError(f"{p.name}: a picture must be PNG, JPEG or WebP")
    return f"data:{mime};base64," + base64.b64encode(data).decode()


def _meshy(kind: str, what: str, folder: Path, say, poll_s: float = 5.0, limit_s: float = 900) -> tuple[Path, dict]:
    key = os.environ.get("MESHY_API_KEY")
    if not key:
        raise RuntimeError(SETUP)
    model = os.environ.get("ENGAGENT_MESHY_MODEL", "meshy-6-lite")
    if kind == "concept":
        create = f"{MESHY}/openapi/v2/text-to-3d"
        body = {"mode": "preview", "prompt": what[:800], "ai_model": model, "should_remesh": True,
                "topology": "triangle", "target_polycount": 30000, "target_formats": ["stl", "glb"]}
        status_url = f"{MESHY}/openapi/v2/text-to-3d/" + "{id}"
    else:
        create = f"{MESHY}/openapi/v1/image-to-3d"
        body = {"image_url": _image_data_uri(what), "ai_model": model, "should_texture": False,
                "should_remesh": True, "topology": "triangle", "target_polycount": 30000,
                "target_formats": ["stl", "glb"]}
        status_url = f"{MESHY}/openapi/v1/image-to-3d/" + "{id}"
    task = _req(create, body, key)["result"]
    say(f"Meshy task {task} started ({model})")
    t0, last = time.time(), None
    while True:
        st = _req(status_url.format(id=task), key=key)
        s = st.get("status")
        if s != last:
            say(f"Meshy: {s} {st.get('progress', '')}%")
            last = s
        if s == "SUCCEEDED":
            break
        if s in ("FAILED", "CANCELED"):
            raise RuntimeError(f"Meshy task {s.lower()}: {(st.get('task_error') or {}).get('message', '')}")
        if time.time() - t0 > limit_s:
            raise RuntimeError(f"Meshy task {task} still {s} after {limit_s:.0f} s; run again later")
        time.sleep(poll_s)
    urls = st.get("model_urls") or {}
    fmt = next((f for f in ("stl", "glb", "obj") if urls.get(f)), None)
    if not fmt:
        raise RuntimeError(f"Meshy returned no STL / GLB / OBJ (got {', '.join(urls) or 'nothing'})")
    dest = folder / f"meshy-{task[:8]}.{fmt}"
    dest.write_bytes(_req(urls[fmt], raw=True, timeout=300))     # signed link: no key needed
    credit = {"generator": "Meshy", "model": model, "task": task, "credits": st.get("consumed_credits"),
              "text": f"Generated with Meshy ({model}), task {task}, from: {what if kind == 'concept' else Path(what).name}."
                      f"\nCheck Meshy's terms for your plan before selling prints."}
    return dest, credit


def _local(kind: str, what: str, folder: Path, say) -> tuple[Path, dict]:
    url = os.environ.get("ENGAGENT_TEXT3D_URL", "").rstrip("/")
    if not url:
        raise RuntimeError(SETUP)
    if kind == "concept":
        raise RuntimeError("the local Hunyuan3D-2 server makes shapes from a PICTURE only: use image:<file.png> "
                           "(a sketch or a photo on a plain background), or set up Meshy for text")
    b64 = base64.b64encode(Path(what).read_bytes()).decode()
    say("local generator: making the shape (about a minute on a gaming GPU)")
    glb = _req(f"{url}/generate", {"image": b64, "texture": False, "octree_resolution": 256,
                                   "num_inference_steps": 30, "seed": 1234, "type": "glb"}, timeout=1200, raw=True)
    if glb[:4] != b"glTF":
        raise RuntimeError(f"the local generator did not return a GLB: {glb[:200]!r}")
    dest = folder / "concept-local.glb"
    dest.write_bytes(glb)
    return dest, {"generator": "Hunyuan3D-2 (local)", "text": f"Generated locally with Hunyuan3D-2 from "
                  f"{Path(what).name}. Tencent Hunyuan non-commercial licence: do not sell prints of it."}


def generate(spec: str, folder: Path, say=print) -> tuple[Path, dict]:
    """spec = 'concept:<words>' or 'image:<picture file>' -> (mesh path, credit)."""
    kind, _, what = spec.partition(":")
    what = what.strip().strip('"')
    if not what:
        raise ValueError(f"{kind}: needs {'a description' if kind == 'concept' else 'a picture file'}")
    if kind == "image" and not Path(what).is_file():
        raise FileNotFoundError(f"picture not found: {what}")
    folder.mkdir(parents=True, exist_ok=True)
    p = provider()
    return (_meshy if p == "meshy" else _local)(kind, what, folder, say)
