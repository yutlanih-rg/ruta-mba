"""Material honesto de Reddit para el bloque `plans_underground` de cada micrositio.

Por que existe
--------------
El buscador que usa el agente tiene bloqueado reddit.com, y la API publica (.json) devuelve 403.
Pero Reddit sigue sirviendo sus **feeds RSS publicos** a cualquier cliente que se identifique:

    https://www.reddit.com/r/<sub>/search.rss?q=...&restrict_sr=1&sort=top&t=all
    https://www.reddit.com/r/<sub>/comments/<id>/.rss?sort=top&limit=100

Eso es lo que se usa aqui. Sin credenciales, sin disfrazarse de navegador (el agente que se manda
dice lo que es), y con freno: Reddit devuelve 429 si se le pide rapido, asi que hay espera entre
peticiones y reintento con espera creciente.

Uso
---
    python tools/reddit_dig.py --escuela booth            baja y cachea una escuela
    python tools/reddit_dig.py --todas                    las 15 (tarda; conviene dejarlo correr)
    python tools/reddit_dig.py --digest booth             imprime lo cacheado, listo para leer
    python tools/reddit_dig.py --digest booth --min 240   solo comentarios largos

El cache crudo va a `data/reddit/<escuela>.json` (data/ esta en .gitignore). Nada se escribe solo
en `content/`: esto es materia prima para leer, no una fuente que se copie sin criterio.

Reglas al usar lo que salga de aqui
----------------------------------
- Reddit es anonimo y sin verificar. En el texto se marca `[doc, Reddit r/MBA]`, nunca `[doc]` a secas.
- Nunca una cifra dura solo con Reddit: si nadie mas la respalda, va como lo que es, un dicho.
- Se cita textual y con permalink; el permalink va al array `sources` del micrositio.
- Un hilo de hace cinco anios puede describir una escuela que ya cambio: la fecha importa.
"""
import argparse
import html
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "reddit")
UA = "ruta-mba/1.0 (lector RSS personal; investigacion de escuelas de MBA)"
ESPERA = 4.0          # segundos entre peticiones; por debajo de esto Reddit empieza a devolver 429
MAX_REINTENTOS = 4

# Subreddit de la ciudad + como se nombra la escuela en r/MBA. Editar a mano es parte del trabajo:
# no hay forma de adivinar el subreddit correcto de cada sitio.
ESCUELAS = {
    "booth":           {"alias": ["Booth", "Chicago Booth"],       "ciudad": ["chicago"]},
    "kellogg":         {"alias": ["Kellogg"],                       "ciudad": ["chicago", "evanston"]},
    "columbia":        {"alias": ["CBS", "Columbia Business"],      "ciudad": ["nyc", "AskNYC"]},
    "hbs":             {"alias": ["HBS", "Harvard Business"],       "ciudad": ["boston"]},
    "mit-sloan":       {"alias": ["MIT Sloan", "Sloan"],            "ciudad": ["boston", "CambridgeMA"]},
    "wharton":         {"alias": ["Wharton"],                       "ciudad": ["philadelphia"]},
    "stanford-gsb":    {"alias": ["Stanford GSB", "GSB"],           "ciudad": ["bayarea", "PaloAlto"]},
    "lbs":             {"alias": ["LBS", "London Business School"], "ciudad": ["london"]},
    "cambridge-judge": {"alias": ["Cambridge MBA", "Judge"],        "ciudad": ["cambridge"]},
    "oxford-said":     {"alias": ["Oxford MBA", "Said Business"],   "ciudad": ["oxforduni", "oxford"]},
    "insead":          {"alias": ["INSEAD"],                        "ciudad": ["Fontainebleau", "paris"]},
    "hec-paris":       {"alias": ["HEC Paris", "HEC"],              "ciudad": ["paris"]},
    "imd":             {"alias": ["IMD"],                           "ciudad": ["Switzerland", "lausanne"]},
    "ie":              {"alias": ["IE Business School"],            "ciudad": ["Madrid", "askspain"]},
    "iese":            {"alias": ["IESE"],                          "ciudad": ["Barcelona"]},
}

# Lo que de verdad interesa: dinero, arrepentimientos y vida diaria. No "is X a good school".
ANGULOS_ESCUELA = [
    "%s cost of living",
    "%s worth it honest",
    "%s student life reality",
    "%s treks cost",
]
ANGULOS_CIUDAD = [
    "grad student rent neighborhood",
    "moving here what nobody tells you",
]


def _pedir(url, intento=0):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/atom+xml"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (429, 503) and intento < MAX_REINTENTOS:
            espera = ESPERA * (2 ** intento) + 4
            print("    %d — espero %.0f s" % (e.code, espera), file=sys.stderr)
            time.sleep(espera)
            return _pedir(url, intento + 1)
        print("    HTTP %s en %s" % (e.code, url[:80]), file=sys.stderr)
        return None
    except Exception as e:
        print("    %s en %s" % (type(e).__name__, url[:80]), file=sys.stderr)
        return None


def _limpio(s):
    s = html.unescape(html.unescape(s or ""))
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _entradas(xml):
    """Atom a mano: es un formato fijo y meter un parser seria traer dependencia."""
    out = []
    for e in re.findall(r"<entry>(.*?)</entry>", xml or "", re.S):
        t = re.search(r"<title>(.*?)</title>", e, re.S)
        l = re.search(r'<link href="(.*?)"', e)
        c = re.search(r'<content type="html">(.*?)</content>', e, re.S)
        a = re.search(r"<name>(.*?)</name>", e, re.S)
        f = re.search(r"<updated>(.*?)</updated>", e, re.S)
        out.append({
            "titulo": _limpio(t.group(1)) if t else "",
            "url": l.group(1) if l else "",
            "autor": _limpio(a.group(1)) if a else "",
            "fecha": (f.group(1)[:10] if f else ""),
            "texto": _limpio(c.group(1)) if c else "",
        })
    return out


def buscar(sub, consulta, periodo="all", limite=6):
    url = ("https://www.reddit.com/r/%s/search.rss?q=%s&restrict_sr=1&sort=top&t=%s&limit=%d"
           % (urllib.parse.quote(sub), urllib.parse.quote(consulta), periodo, limite))
    print("  buscar r/%s: %s" % (sub, consulta))
    xml = _pedir(url)
    time.sleep(ESPERA)
    return _entradas(xml)


def comentarios(url_hilo, limite=80):
    m = re.search(r"/comments/([a-z0-9]+)/", url_hilo)
    if not m:
        return []
    sub = re.search(r"reddit\.com/r/([^/]+)/", url_hilo)
    url = ("https://www.reddit.com/r/%s/comments/%s/.rss?sort=top&limit=%d"
           % (sub.group(1) if sub else "MBA", m.group(1), limite))
    xml = _pedir(url)
    time.sleep(ESPERA)
    ent = _entradas(xml)
    return ent[1:] if ent else []       # la primera entrada es el post, no un comentario


def excavar(escuela, con_comentarios=True):
    cfg = ESCUELAS[escuela]
    hilos = []
    for alias in cfg["alias"][:2]:
        for patron in ANGULOS_ESCUELA:
            for e in buscar("MBA", patron % alias):
                e["origen"] = "r/MBA · " + (patron % alias)
                hilos.append(e)
    for sub in cfg["ciudad"]:
        for patron in ANGULOS_CIUDAD:
            for e in buscar(sub, patron, periodo="year", limite=4):
                e["origen"] = "r/%s · %s" % (sub, patron)
                hilos.append(e)

    vistos, unicos = set(), []
    for h in hilos:
        if h["url"] and h["url"] not in vistos:
            vistos.add(h["url"])
            unicos.append(h)

    if con_comentarios:
        # solo los hilos cuyo titulo o cuerpo menciona la escuela: bajar comentarios cuesta tiempo
        claves = [a.lower() for a in cfg["alias"]]
        candidatos = [h for h in unicos
                      if any(k in (h["titulo"] + " " + h["texto"]).lower() for k in claves)][:8]
        for i, h in enumerate(candidatos):
            print("  comentarios %d/%d: %s" % (i + 1, len(candidatos), h["titulo"][:60]))
            h["comentarios"] = comentarios(h["url"])

    return {"escuela": escuela, "bajado": time.strftime("%Y-%m-%d %H:%M"),
            "hilos": unicos, "n_hilos": len(unicos),
            "n_comentarios": sum(len(h.get("comentarios") or []) for h in unicos)}


def guardar(datos):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, datos["escuela"] + ".json")
    with io.open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    return p


def digest(escuela, minimo=180):
    p = os.path.join(CACHE, escuela + ".json")
    if not os.path.isfile(p):
        raise SystemExit("No hay cache de %s. Corre primero: python tools/reddit_dig.py --escuela %s"
                         % (escuela, escuela))
    d = json.load(io.open(p, encoding="utf-8"))
    print("== %s — %d hilos, %d comentarios (bajado %s)"
          % (escuela, d["n_hilos"], d["n_comentarios"], d["bajado"]))
    for h in d["hilos"]:
        largos = [c for c in (h.get("comentarios") or []) if len(c["texto"]) >= minimo]
        if len(h["texto"]) < minimo and not largos:
            continue
        print("\n--- %s   [%s]" % (h["titulo"], h["fecha"]))
        print("    %s" % h["url"])
        if len(h["texto"]) >= minimo:
            print("    POST: %s" % h["texto"][:900])
        for c in largos[:6]:
            print("    · %s: %s" % (c["autor"] or "?", c["texto"][:600]))


def main():
    ap = argparse.ArgumentParser(description="Baja material de Reddit por RSS para plans_underground")
    ap.add_argument("--escuela")
    ap.add_argument("--todas", action="store_true")
    ap.add_argument("--digest")
    ap.add_argument("--min", type=int, default=180)
    ap.add_argument("--sin-comentarios", action="store_true")
    a = ap.parse_args()

    if a.digest:
        digest(a.digest, a.min)
        return 0
    objetivos = list(ESCUELAS) if a.todas else ([a.escuela] if a.escuela else [])
    if not objetivos:
        ap.print_help()
        return 2
    for e in objetivos:
        if e not in ESCUELAS:
            raise SystemExit("Escuela desconocida: %s" % e)
        print("== %s" % e)
        d = excavar(e, con_comentarios=not a.sin_comentarios)
        print("   %d hilos, %d comentarios -> %s" % (d["n_hilos"], d["n_comentarios"], guardar(d)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
