"""Regenera vercel-site/static/data/*.json desde el servidor real, para el espejo estatico
de Vercel (vercel-site/). Correr esto de nuevo despues de editar content/schools/*.json.

Requiere el servidor real corriendo: python app/server.py --port 8120

Quita 'app', 'essays', 'stories' (estado personal) de cada respuesta, y quita el prefijo
http://127.0.0.1:8120 de las URLs de imagen locales para que queden relativas (/static/img/...),
ya que en Vercel esa carpeta vive junto al propio index.html, no en localhost.
"""
import json
import os
import shutil
import urllib.request

BASE = "http://127.0.0.1:8120"
LOCALHOST_PREFIX = "http://127.0.0.1:8120"
OUT = os.path.join(os.path.dirname(__file__), "..", "vercel-site", "static", "data")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def sync_public_ui():
    """Copia la UI que comparte el micrositio; main.js sigue siendo el router estático propio."""
    app_static = os.path.join(ROOT, "app", "web", "static")
    public_static = os.path.join(ROOT, "vercel-site", "static")
    files = [
        ("css", "app.css"),
        ("js", "api.js"),
        ("js", "util.js"),
        ("js", "views", "escuela.js"),
        ("js", "views", "escuelas.js"),
    ]
    for parts in files:
        src = os.path.join(app_static, *parts)
        dst = os.path.join(public_static, *parts)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    shutil.copytree(
        os.path.join(app_static, "img"),
        os.path.join(public_static, "img"),
        dirs_exist_ok=True,
    )
    print("ui: CSS, vistas compartibles e imagenes sincronizadas")


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=10) as r:
        return json.load(r)


def strip_localhost(obj):
    if isinstance(obj, str):
        return obj.replace(LOCALHOST_PREFIX, "")
    if isinstance(obj, list):
        return [strip_localhost(x) for x in obj]
    if isinstance(obj, dict):
        return {k: strip_localhost(v) for k, v in obj.items()}
    return obj


def main():
    sync_public_ui()
    os.makedirs(os.path.join(OUT, "sitios"), exist_ok=True)
    idx = get("/api/sitios")
    ids = [s["id"] for s in idx["schools"]]
    for s in idx["schools"]:
        s.pop("app", None)
    idx = strip_localhost(idx)
    with open(os.path.join(OUT, "sitios.json"), "w", encoding="utf-8") as f:
        json.dump(idx, f, ensure_ascii=False)
    print("index:", len(ids), "escuelas ->", ids)

    for sid in ids:
        d = get("/api/sitios/" + sid)
        d.pop("app", None)
        d["essays"] = []
        d["stories"] = []
        d = strip_localhost(d)
        with open(os.path.join(OUT, "sitios", sid + ".json"), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    print("OK:", len(ids), "archivos de detalle escritos en", OUT)


if __name__ == "__main__":
    main()
