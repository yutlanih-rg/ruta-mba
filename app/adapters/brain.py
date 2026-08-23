"""Lector del segundo cerebro: 19.Second-brain/wiki/**.md (frontmatter YAML simple + cuerpo). SOLO LECTURA.
Nunca escribe en wiki/ (eso es del agente del cerebro); la app solo escribe en raw/inbox/ vía routes_export."""
import os
import re
import sys

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP_DIR)
import db as DB  # noqa: E402
from db import get_setting  # noqa: E402

FM_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)
LINK_RE = re.compile(r"\[\[([^\]|#]+)(?:[#|][^\]]*)?\]\]")


def brain_dir(con=None):
    d = (get_setting(con, "brain_dir") if con is not None else None) or DB.DEFAULT_SETTINGS["brain_dir"]
    return d


def wiki_dir(con=None):
    return os.path.join(brain_dir(con), "wiki")


def parse_frontmatter(text):
    """YAML mínimo: clave: valor; listas [a, b]; sin anidación. Suficiente para la wiki."""
    m = FM_RE.match(text)
    if not m:
        return {}, text
    fm = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v.startswith("[") and v.endswith("]"):
            fm[k] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
        else:
            fm[k] = v.strip("'\"")
    return fm, text[m.end():]


def list_pages(con=None, sections=None):
    """Lista páginas con frontmatter, sin cuerpo. sections: subcarpetas a incluir (None = todas)."""
    root = wiki_dir(con)
    out = []
    if not os.path.isdir(root):
        return out
    for dp, dn, fn in os.walk(root):
        rel_dir = os.path.relpath(dp, root).replace("\\", "/")
        if sections and rel_dir.split("/")[0] not in sections:
            continue
        for f in fn:
            if not f.endswith(".md"):
                continue
            path = os.path.join(dp, f)
            rel = os.path.relpath(path, root).replace("\\", "/")
            try:
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
            except Exception:
                continue
            fm, body = parse_frontmatter(text)
            out.append({"path": rel, "section": rel_dir if rel_dir != "." else "", "title": fm.get("title") or f[:-3],
                        "type": fm.get("type"), "status": fm.get("status"), "updated": fm.get("updated"),
                        "tags": fm.get("tags") or [], "words": len(body.split()),
                        "links": sorted(set(LINK_RE.findall(body)))[:30]})
    out.sort(key=lambda p: (p["section"], p["title"]))
    return out


def read_page(con, rel):
    rel = rel.replace("\\", "/")
    if ".." in rel.split("/"):
        raise ValueError("ruta inválida")
    path = os.path.join(wiki_dir(con), rel)
    if not os.path.isfile(path):
        raise FileNotFoundError(rel)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    fm, body = parse_frontmatter(text)
    return {"path": rel, "frontmatter": fm, "body": body, "words": len(body.split())}


def story_sources(con):
    """Páginas con más probabilidad de contener historias: work/, projects/, me/perfil, me/formacion..."""
    pages = list_pages(con, sections=("work", "projects", "me", "synthesis"))
    return [p for p in pages if p["words"] > 80]


def status(con):
    d = brain_dir(con)
    ok = os.path.isdir(os.path.join(d, "wiki"))
    pages = list_pages(con) if ok else []
    return {"available": ok, "dir": d, "pages": len(pages), "sections": sorted({p["section"] for p in pages}),
            "story_candidates": len(story_sources(con)) if ok else 0}
