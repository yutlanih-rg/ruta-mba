"""Frescura del contenido: qué sabemos de verdad y qué está por confirmarse.

La app promete fechas reales. Este módulo es el que la obliga a admitir cuándo no las tiene:
cuenta fechas `estimado`, verificaciones viejas (`checked_on`), huecos de cobertura por vía y
`[pendiente]` en los micrositios. No inventa nada y no corrige nada: solo lo pone a la vista.

Se lee de `content/` (la fuente de verdad), no de la base: la base guarda estado del usuario.
Lo usan `tools/frescura.py` (CLI) y `GET /api/frescura`.
"""
import datetime as dt
import json
import os
import re

import db as DB

VIAS = ("2027-r2", "2028-r1")
DIAS_VIEJO = 60          # una verificación más antigua que esto pide re-chequeo
DIAS_MUY_VIEJO = 180


def _load(name):
    p = os.path.join(DB.CONTENT_DIR, name)
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _iso(s):
    try:
        return dt.date.fromisoformat(str(s))
    except Exception:
        return None


def _walk_dates(obj, path, out):
    """Todo objeto con llave `date` lleva bloque de procedencia (regla de CLAUDE.md)."""
    if isinstance(obj, dict):
        if "date" in obj and isinstance(obj.get("date"), str):
            out.append((path, obj))
        for k, v in obj.items():
            _walk_dates(v, "%s.%s" % (path, k), out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _walk_dates(v, "%s[%d]" % (path, i), out)


# Misma definicion que la tabla `track`: cada via es (intake, round_key).
TRACK = {"2027-r2": ("2027-fall", "R2"), "2028-r1": ("2028-fall", "R1")}


def _rondas_por_via(escuela):
    """Que ronda sirve a cada via, con la regla EXACTA de engine.target_rounds():
    si la escuela declara `via` en alguna ronda, solo cuentan sus rondas explicitas
    (INSEAD R3, Cambridge R3, HEC R5, IE rolling, IMD ene-2028); si no, vale el patron
    intake+round de la via. Entre varias candidatas gana la de deadline mas temprano.

    Se replica aqui en vez de importar el motor porque esto lee `content/`, no la base:
    tiene que poder decir la verdad del archivo aunque la base este sin sembrar."""
    rondas = escuela.get("rounds", [])
    explicita = any(r.get("via") in VIAS for r in rondas)
    out = {}
    for r in sorted(rondas, key=lambda x: ((x.get("deadline") or {}).get("date") or "9999-12-31")):
        if explicita:
            v = r.get("via") if r.get("via") in VIAS else None
        else:
            v = next((k for k, (i, rk) in TRACK.items()
                      if r.get("intake") == i and (r.get("round") or "").upper() == rk), None)
        if v and v not in out:
            out[v] = {"round_id": r.get("id"), "round": r.get("round"),
                      "deadline": (r.get("deadline") or {}).get("date"),
                      "source": (r.get("deadline") or {}).get("date_source")}
    return {v: out.get(v) for v in VIAS}


def report(hoy=None, dias=DIAS_VIEJO):
    hoy = hoy or dt.date.today()
    sc = _load("schools.json")
    escuelas = sc.get("schools", [])

    fechas = []
    for s in escuelas:
        bloques = []
        _walk_dates(s.get("rounds", []), "rounds", bloques)
        _walk_dates(s.get("scholarships", []), "scholarships", bloques)
        for path, b in bloques:
            d = _iso(b.get("date"))
            chk = _iso(b.get("checked_on"))
            edad = (hoy - chk).days if chk else None
            fechas.append({
                "school_id": s["id"], "school": s.get("short_name") or s.get("name"),
                "path": path, "date": b.get("date"),
                "source": b.get("date_source"), "basis": b.get("date_basis"),
                "source_url": b.get("source_url"),
                "checked_on": b.get("checked_on"), "edad_dias": edad,
                "pasada": bool(d and d < hoy),
            })

    estimadas = [f for f in fechas if f["source"] == "estimado" and not f["pasada"]]
    viejas = [f for f in fechas if f["edad_dias"] is not None and f["edad_dias"] >= dias and not f["pasada"]]
    sin_check = [f for f in fechas if f["checked_on"] is None]

    # cobertura: cada escuela debería servir a las dos vías
    cobertura = []
    for s in escuelas:
        tiene = _rondas_por_via(s)
        faltan = [v for v in VIAS if tiene[v] is None]
        if faltan:
            cobertura.append({"school_id": s["id"], "school": s.get("short_name") or s.get("name"),
                              "faltan": faltan, "tiene": tiene})

    # cifras de dinero sin monto
    dinero = []
    for s in escuelas:
        for k in ("tuition", "living_cost"):
            b = s.get(k) or {}
            if b.get("amount") is None:
                dinero.append({"school_id": s["id"], "school": s.get("short_name") or s.get("name"),
                               "campo": k, "nota": (b.get("note") or "")[:120]})

    # micrositios: verificación y [pendiente]
    sitios = []
    sdir = os.path.join(DB.CONTENT_DIR, "schools")
    if os.path.isdir(sdir):
        for fn in sorted(os.listdir(sdir)):
            if not fn.endswith(".json") or fn.startswith("_"):
                continue
            with open(os.path.join(sdir, fn), encoding="utf-8") as f:
                raw = f.read()
            doc = json.loads(raw)
            chk = _iso(doc.get("checked_on"))
            prof = (doc.get("students") or {}).get("profile") or {}
            sitios.append({
                "school_id": doc.get("id"),
                "checked_on": doc.get("checked_on"),
                "edad_dias": (hoy - chk).days if chk else None,
                "pendientes": len(re.findall(r"\[pendiente", raw)),
                "sin_cifra_clase": prof.get("class_size") is None,
                "imagenes_por_llenar": sum(1 for g in (doc.get("gallery") or []) if not g.get("url")),
                "enlaces": len(doc.get("links") or []),
                "fuentes": len(doc.get("sources") or []),
            })

    return {
        "hoy": hoy.isoformat(),
        "umbral_dias": dias,
        "totales": {
            "fechas": len(fechas),
            "estimadas_vigentes": len(estimadas),
            "verificacion_vieja": len(viejas),
            "sin_checked_on": len(sin_check),
            "escuelas_con_hueco_de_via": len(cobertura),
            "montos_nulos": len(dinero),
            "pendientes_en_micrositios": sum(s["pendientes"] for s in sitios),
        },
        "estimadas": sorted(estimadas, key=lambda f: f["date"]),
        "viejas": sorted(viejas, key=lambda f: -(f["edad_dias"] or 0)),
        "sin_checked_on": sin_check,
        "cobertura": cobertura,
        "montos_nulos": dinero,
        "micrositios": sitios,
    }
