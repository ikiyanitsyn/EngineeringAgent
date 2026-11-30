"""Search Thingiverse for an existing printable design and download it, with its licence and credit.

Needs a free Thingiverse app token: thingiverse.com/developers -> Create an App -> App Token. Put it in the
environment variable THINGIVERSE_TOKEN (or ENGAGENT_THINGIVERSE_TOKEN_FILE = a file holding it). The token
is only sent to the Thingiverse API, never printed or written to the job folder.

    ea find "pipe clamp 22 mm"          -> the best matches: id, name, author, licence, likes, link
    ea make thing:123456 --size 60      -> download its main STL and make it printable (engagent.mesh)

Licences vary per design (many are CC BY-NC: no commercial use). Every downloaded part gets an
ATTRIBUTION.txt with the design's name, author, link and licence.

NOTE: written against the public Thingiverse REST API (api.thingiverse.com); the developer pages refuse
automated reading, so field names are handled defensively - report anything that does not work.
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.error
import urllib.request
from pathlib import Path

API = os.environ.get("ENGAGENT_THINGIVERSE_API", "https://api.thingiverse.com").rstrip("/")
NO_TOKEN = ("Thingiverse needs a free app token: on thingiverse.com/developers choose 'Create an App', copy "
            "the App Token, and set it once - Windows: setx THINGIVERSE_TOKEN <token> (then reopen the "
            "terminal); macOS / Linux: export THINGIVERSE_TOKEN=<token>. Never paste it into a chat.")
MESH_OK = (".stl", ".3mf", ".obj")


def token() -> str | None:
    t = os.environ.get("THINGIVERSE_TOKEN")
    f = os.environ.get("ENGAGENT_THINGIVERSE_TOKEN_FILE")
    if not t and f:
        try:
            t = Path(os.path.expanduser(f)).read_text(encoding="utf-8-sig").strip()
        except OSError:
            t = None
    return t or None


def _get(path: str, raw: bool = False, timeout: float = 60):
    tok = token()
    if not tok:
        raise RuntimeError(NO_TOKEN)
    url = path if path.startswith("http") else API + path
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}", "User-Agent": "engagent",
                                               "Accept": "*/*" if raw else "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(200 * 1024 * 1024 + 1)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise RuntimeError(f"Thingiverse refused the request (HTTP {e.code}): check THINGIVERSE_TOKEN") from e
        raise
    return data if raw else json.loads(data.decode("utf-8"))


def _name(x) -> str:
    return (x or {}).get("name") or (x or {}).get("full_name") or "unknown" if isinstance(x, dict) else str(x or "")


def search(query: str, n: int = 5) -> list[dict]:
    q = urllib.parse.quote(query.strip())
    data = _get(f"/search/{q}/?type=things&per_page={int(n)}&page=1&sort=relevant")
    hits = data.get("hits", data) if isinstance(data, dict) else data
    out = []
    for h in (hits or [])[:n]:
        if not isinstance(h, dict):
            continue
        out.append({"id": h.get("id"), "name": h.get("name"), "author": _name(h.get("creator")),
                    "likes": h.get("like_count"), "url": h.get("public_url") or f"https://www.thingiverse.com/thing:{h.get('id')}",
                    "thumbnail": h.get("thumbnail") or h.get("preview_image")})
    return out


def details(thing_id) -> dict:
    d = _get(f"/things/{int(thing_id)}")
    lic = d.get("license") or "unknown licence"
    return {"id": d.get("id", thing_id), "name": d.get("name"), "author": _name(d.get("creator")),
            "url": d.get("public_url") or f"https://www.thingiverse.com/thing:{thing_id}", "license": lic,
            "noncommercial": bool(re.search(r"non[- ]?commercial|\bnc\b", str(lic), re.I))}


def files(thing_id) -> list[dict]:
    fl = _get(f"/things/{int(thing_id)}/files")
    out = []
    for f in fl if isinstance(fl, list) else fl.get("files", []):
        name = f.get("name") or ""
        out.append({"name": name, "size": int(f.get("size") or 0),
                    "url": f.get("direct_url") or f.get("download_url") or f.get("public_url")})
    return out


def fetch(thing_id, folder: Path, file: str | None = None) -> tuple[Path, dict]:
    """Download the design's mesh (the largest STL / 3MF / OBJ, or the named file) into the job folder."""
    thing_id = re.sub(r"\D", "", str(thing_id))
    info = details(thing_id)
    cands = [f for f in files(thing_id) if f["name"].lower().endswith(MESH_OK) and f["url"]]
    if file:
        cands = [f for f in cands if f["name"].lower() == file.lower()] or \
            [f for f in cands if file.lower() in f["name"].lower()]
    if not cands:
        raise RuntimeError(f"thing:{thing_id} has no STL / 3MF / OBJ file" + (f" named {file!r}" if file else ""))
    pick = max(cands, key=lambda f: f["size"])
    folder.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w.-]", "_", pick["name"])
    dest = folder / f"thingiverse-{safe}"
    dest.write_bytes(_get(pick["url"], raw=True, timeout=300))
    others = [f["name"] for f in cands if f is not pick]
    text = (f"{info['name']} by {info['author']} - {info['url']}\n"
            f"Licence: {info['license']}\nFile used: {pick['name']}"
            + (f"\nOther files in the design: {', '.join(others)} (use --file NAME)" if others else "")
            + ("\nNON-COMMERCIAL licence: do not sell this part or its prints." if info["noncommercial"] else "")
            + "\nKeep this credit with the part when you share it (most Creative Commons licences require it).")
    return dest, {**info, "file": pick["name"], "text": text}
