"""Gate duro del contenido de Ruta MBA. Solo biblioteca estándar.

    python tools/validate.py              valida content/*.json; sale ≠0 si algo falla
    python tools/validate.py --selftest   además corrompe una copia en memoria y exige que falle

Reglas (PLAN.md → "Procedencia de cada fecha" y PROGRESS.md B1):
  - IDs únicos (escuelas, rondas, hitos, ensayos).
  - Toda fecha es ISO YYYY-MM-DD y vive en un "bloque de fecha":
        { "date", "date_source": oficial|estimado, "date_basis", "source_url", "checked_on" }
    · estimado  → date_basis obligatorio y no vacío
    · oficial   → source_url obligatorio y no vacío
    · checked_on obligatorio (ISO)
  - Rondas de una misma escuela e intake en orden cronológico según `ord`.
  - `via` opcional por ronda ∈ 2027-r2 | 2028-r1 (fija qué vía usa esa ronda cuando el patrón
    R2-enero / R1-septiembre no aplica: INSEAD, HEC, IMD, rolling).
  - decision.date nunca anterior a deadline.date.
  - milestones: frente y via dentro de los catálogos; lead_days entero (negativo solo con anchor gate);
    anchor_ref resoluble; anchor fixed lleva bloque fixed_date con procedencia; sin ciclos.
  - essays: school_id existe; word_limit entero > 0 si se declara.
"""
import os
import sys
import json
import copy
import datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")

DATE_SOURCES = ("oficial", "estimado")
VIAS = ("2027-r2", "2028-r1", "ambas")
FRENTES = ("gmat", "toefl", "ensayos", "recomendaciones", "sponsorship",
           "financiamiento", "documentos", "fisico", "ingles", "logistica")
ANCHORS = ("round_deadline", "milestone", "gate", "fixed")
REGIONS = ("us", "eu")
ROUND_KEYS = ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "rolling")
ROUND_VIAS = ("2027-r2", "2028-r1")


class Problems:
    def __init__(self):
        self.items = []

    def add(self, where, msg):
        self.items.append("%s: %s" % (where, msg))

    def __bool__(self):
        return bool(self.items)


def is_iso(s):
    if not isinstance(s, str):
        return False
    try:
        dt.date.fromisoformat(s)
        return True
    except ValueError:
        return False


def nonempty(s):
    return isinstance(s, str) and s.strip() != ""


# ---------------------------------------------------------------- fechas
def check_date_block(blk, where, P, required=True):
    """Un bloque de fecha es un dict con la llave 'date'. Devuelve la fecha (date) o None."""
    if blk is None:
        if required:
            P.add(where, "falta el bloque de fecha")
        return None
    if not isinstance(blk, dict) or "date" not in blk:
        P.add(where, "el bloque de fecha debe ser un objeto con 'date'")
        return None
    d = blk.get("date")
    if d is None:
        # fecha aún desconocida: se permite solo si se declara estimado con base, o pendiente explícito
        if blk.get("date_source") == "pendiente":
            return None
        P.add(where, "date es null; si no se sabe, usar date_source='pendiente' (no recomendado: estima)")
        return None
    if not is_iso(d):
        P.add(where, "fecha malformada: %r (se espera YYYY-MM-DD)" % (d,))
        return None
    src = blk.get("date_source")
    if src not in DATE_SOURCES:
        P.add(where, "date_source debe ser 'oficial' o 'estimado', es %r" % (src,))
    if src == "estimado" and not nonempty(blk.get("date_basis")):
        P.add(where, "fecha 'estimado' sin date_basis")
    if src == "oficial" and not nonempty(blk.get("source_url")):
        P.add(where, "fecha 'oficial' sin source_url")
    if not is_iso(blk.get("checked_on")):
        P.add(where, "checked_on falta o está malformado")
    t = blk.get("time")
    if t is not None:
        try:
            dt.time.fromisoformat(t)
        except (ValueError, TypeError):
            P.add(where, "time malformado: %r (se espera HH:MM)" % (t,))
    return dt.date.fromisoformat(d)


def walk_date_blocks(obj, where, P, seen):
    """Recorre recursivamente y valida cualquier objeto que tenga llave 'date' y no haya sido
    validado ya por una regla específica (seen guarda id(obj))."""
    if isinstance(obj, dict):
        if "date" in obj and id(obj) not in seen:
            seen.add(id(obj))
            check_date_block(obj, where, P)
        for k, v in obj.items():
            walk_date_blocks(v, "%s.%s" % (where, k), P, seen)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            walk_date_blocks(v, "%s[%d]" % (where, i), P, seen)


# ---------------------------------------------------------------- schools.json
def validate_schools(doc, P):
    """Devuelve (school_ids, round_ids)."""
    school_ids, round_ids = set(), set()
    seen = set()
    schools = doc.get("schools")
    if not isinstance(schools, list):
        P.add("schools.json", "falta la lista 'schools'")
        return school_ids, round_ids
    for si, s in enumerate(schools):
        w = "schools[%d]" % si
        sid = s.get("id")
        if not nonempty(sid):
            P.add(w, "escuela sin id")
            continue
        w = "school:%s" % sid
        if sid in school_ids:
            P.add(w, "id de escuela repetido")
        school_ids.add(sid)
        for req in ("name", "country", "region"):
            if not nonempty(s.get(req)):
                P.add(w, "falta '%s'" % req)
        if s.get("region") not in REGIONS:
            P.add(w, "region debe ser una de %s" % (REGIONS,))
        dm = s.get("duration_months")
        if dm is not None and not (isinstance(dm, int) and dm > 0):
            P.add(w, "duration_months debe ser entero > 0 o null")
        rounds = s.get("rounds", [])
        if not isinstance(rounds, list):
            P.add(w, "'rounds' debe ser lista")
            rounds = []
        # orden por intake
        by_intake = {}
        for ri, r in enumerate(rounds):
            rw = "%s.rounds[%d]" % (w, ri)
            rid = r.get("id")
            if not nonempty(rid):
                P.add(rw, "ronda sin id")
                continue
            rw = "round:%s" % rid
            if rid in round_ids:
                P.add(rw, "id de ronda repetido")
            round_ids.add(rid)
            if not nonempty(r.get("intake")):
                P.add(rw, "falta intake")
            if r.get("round") not in ROUND_KEYS:
                P.add(rw, "round debe ser uno de %s" % (ROUND_KEYS,))
            ord_ = r.get("ord")
            if not isinstance(ord_, int):
                P.add(rw, "falta 'ord' entero")
            if r.get("via") is not None and r.get("via") not in ROUND_VIAS:
                P.add(rw, "via %r fuera de %s" % (r.get("via"), ROUND_VIAS))
            dl = r.get("deadline")
            if isinstance(dl, dict):
                seen.add(id(dl))
            ddate = check_date_block(dl, rw + ".deadline", P)
            dec = r.get("decision")
            decdate = None
            if dec is not None:
                if isinstance(dec, dict):
                    seen.add(id(dec))
                decdate = check_date_block(dec, rw + ".decision", P, required=False)
            if ddate and decdate and decdate < ddate:
                P.add(rw, "decision (%s) anterior al deadline (%s)" % (decdate, ddate))
            if ddate is not None and isinstance(ord_, int):
                by_intake.setdefault(r.get("intake"), []).append((ord_, ddate, rid))
        for intake, lst in by_intake.items():
            lst.sort()
            for (o1, d1, r1), (o2, d2, r2) in zip(lst, lst[1:]):
                if d2 < d1:
                    P.add("school:%s intake:%s" % (sid, intake),
                          "rondas fuera de orden: %s (%s) antes que %s (%s)" % (r2, d2, r1, d1))
        # cualquier otra fecha (becas, tuition checked, etc.)
        walk_date_blocks(s, w, P, seen)
    return school_ids, round_ids


# ---------------------------------------------------------------- milestones.json
def validate_milestones(doc, P, round_ids=None):
    ids = set()
    seen_fixed = set()
    ms = doc.get("milestones")
    if not isinstance(ms, list):
        P.add("milestones.json", "falta la lista 'milestones'")
        return ids
    for m in ms:
        mid = m.get("id")
        if not nonempty(mid):
            P.add("milestones", "hito sin id")
            continue
        w = "milestone:%s" % mid
        if mid in ids:
            P.add(w, "id repetido")
        ids.add(mid)
    for m in ms:
        mid = m.get("id")
        if not nonempty(mid):
            continue
        w = "milestone:%s" % mid
        if not nonempty(m.get("title")):
            P.add(w, "falta title")
        if m.get("frente") not in FRENTES:
            P.add(w, "frente %r fuera del catálogo %s" % (m.get("frente"), FRENTES))
        if m.get("via", "ambas") not in VIAS:
            P.add(w, "via %r fuera de %s" % (m.get("via"), VIAS))
        a = m.get("anchor")
        if a not in ANCHORS:
            P.add(w, "anchor %r fuera de %s" % (a, ANCHORS))
        ld = m.get("lead_days", 0)
        if not isinstance(ld, int):
            P.add(w, "lead_days debe ser entero")
        elif ld < 0 and a != "gate":
            P.add(w, "lead_days negativo solo se permite con anchor 'gate' (hito posterior a la compuerta)")
        ref = m.get("anchor_ref")
        if a == "milestone" and ref not in ids:
            P.add(w, "anchor_ref %r no es un hito conocido" % (ref,))
        if a == "fixed":
            fd = m.get("fixed_date")
            if not isinstance(fd, dict):
                P.add(w, "anchor fixed requiere bloque fixed_date con procedencia")
            else:
                seen_fixed.add(id(fd))
                check_date_block(fd, w + ".fixed_date", P)
        if m.get("critical", 0) not in (0, 1):
            P.add(w, "critical debe ser 0 o 1")
        if a == "milestone" and ref == mid:
            P.add(w, "un hito no puede colgar de sí mismo")
    # ciclos en la cadena de hitos
    parent = {m.get("id"): m.get("anchor_ref") for m in ms if m.get("anchor") == "milestone"}
    for start in parent:
        cur, hops = start, 0
        while cur in parent and hops <= len(parent):
            cur = parent[cur]
            hops += 1
        if hops > len(parent):
            P.add("milestone:%s" % start, "ciclo en la cadena de anclas")
    walk_date_blocks(ms, "milestones", P, seen_fixed)
    return ids


# ---------------------------------------------------------------- essays.json
def validate_essays(doc, P, school_ids=None):
    es = doc.get("essays")
    if not isinstance(es, list):
        P.add("essays.json", "falta la lista 'essays'")
        return
    ids = set()
    seen = set()
    for e in es:
        eid = e.get("id")
        if not nonempty(eid):
            P.add("essays", "ensayo sin id")
            continue
        w = "essay:%s" % eid
        if eid in ids:
            P.add(w, "id repetido")
        ids.add(eid)
        if school_ids is not None and e.get("school_id") not in school_ids:
            P.add(w, "school_id %r no existe en schools.json" % (e.get("school_id"),))
        if not nonempty(e.get("prompt")):
            P.add(w, "falta prompt")
        wl = e.get("word_limit")
        if wl is not None and not (isinstance(wl, int) and wl > 0):
            P.add(w, "word_limit debe ser entero > 0 o null")
        walk_date_blocks(e, w, P, seen)


# ---------------------------------------------------------------- schools/<id>.json (micrositios)
SITE_KEYS = {"id", "checked_on", "hero", "fame", "program", "ai", "life", "students", "clubs", "careers", "for_you", "links", "videos", "gallery", "sources"}
PROFILE_NUM = ("class_size", "intl_pct", "women_pct", "avg_age", "avg_work_years", "avg_gmat", "countries")


def _walk_urls(obj, where, P):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("url", "source_url", "report_url") and v is not None:
                # Una imagen servida por la propia app va como ruta relativa (/static/img/...), no como
                # URL absoluta: fijarla a http://127.0.0.1:8120 la rompe si el servidor corre en otro
                # puerto y obliga al export estatico a reescribir cadenas. Las fuentes siguen siendo http.
                ok = isinstance(v, str) and (v.startswith(("http://", "https://"))
                                             or (k == "url" and v.startswith("/static/")))
                if not ok:
                    P.add(where + "." + k, "URL inválida: %r" % (v,))
            else:
                _walk_urls(v, where + "." + k, P)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _walk_urls(v, "%s[%d]" % (where, i), P)
            if where.endswith("sources") and v is not None and not (isinstance(v, str) and v.startswith("http")):
                P.add(where, "fuente no es URL: %r" % (v,))


def validate_site(doc, fname, school_ids, P):
    sid = fname[:-5]
    w = "site:%s" % sid
    if doc.get("id") != sid:
        P.add(w, "id %r no coincide con el archivo" % (doc.get("id"),))
    if school_ids is not None and sid not in school_ids:
        P.add(w, "no existe esa escuela en schools.json")
    unknown = set(doc) - SITE_KEYS
    if unknown:
        P.add(w, "claves desconocidas: %s" % sorted(unknown))
    missing = SITE_KEYS - set(doc)
    if missing:
        P.add(w, "faltan claves: %s" % sorted(missing))
    if not is_iso(doc.get("checked_on")):
        P.add(w, "checked_on malformado")
    prof = ((doc.get("students") or {}).get("profile") or {})
    for k in PROFILE_NUM:
        v = prof.get(k)
        if v is not None and not isinstance(v, (int, float)):
            P.add(w + ".students.profile." + k, "debe ser número o null")
    if any(prof.get(k) is not None for k in PROFILE_NUM) and not prof.get("source_url"):
        P.add(w + ".students.profile", "cifras sin source_url")
    for key in ("links", "videos", "clubs", "gallery"):
        if not isinstance(doc.get(key), list):
            P.add(w, "%s debe ser lista" % key)
    for i, l in enumerate(doc.get("links") or []):
        if not nonempty(l.get("guide")):
            P.add("%s.links[%d]" % (w, i), "enlace sin 'guide' (qué vas a encontrar)")
    for i, g in enumerate(doc.get("gallery") or []):
        if not nonempty(g.get("placeholder")):
            P.add("%s.gallery[%d]" % (w, i), "hueco de imagen sin placeholder")
    _walk_urls(doc, w, P)


def load_sites():
    d = os.path.join(CONTENT, "schools")
    out = {}
    if not os.path.isdir(d):
        return out
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            with open(os.path.join(d, f), encoding="utf-8") as fh:
                out[f] = json.load(fh)
    return out


# ---------------------------------------------------------------- driver
def load(name):
    p = os.path.join(CONTENT, name)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def validate_all(schools=None, milestones=None, essays=None, verbose=True, extra=None):
    P = Problems()
    school_ids = round_ids = None
    if schools is not None:
        school_ids, round_ids = validate_schools(schools, P)
    if milestones is not None:
        validate_milestones(milestones, P, round_ids)
    if essays is not None:
        validate_essays(essays, P, school_ids)
    for name, doc in (extra or {}).items():
        if doc is not None:
            walk_date_blocks(doc, name, P, set())
    return P


def main(argv):
    docs = {}
    present = []
    for name in ("schools.json", "milestones.json", "essays.json", "sponsorship.json", "financing.json"):
        try:
            docs[name] = load(name)
        except json.JSONDecodeError as e:
            print("FAIL %s: JSON inválido — %s" % (name, e))
            return 1
        if docs[name] is not None:
            present.append(name)
    P = validate_all(docs["schools.json"], docs["milestones.json"], docs["essays.json"],
                     extra={"sponsorship.json": docs["sponsorship.json"], "financing.json": docs["financing.json"]})
    try:
        sites = load_sites()
    except json.JSONDecodeError as e:
        print("FAIL schools/*.json: JSON inválido — %s" % e)
        return 1
    sids = {s["id"] for s in (docs["schools.json"] or {}).get("schools", [])} if docs["schools.json"] else None
    for fname, doc in sites.items():
        validate_site(doc, fname, sids, P)
    n_sites = len(sites)
    if P:
        print("FAIL — %d problema(s):" % len(P.items))
        for it in P.items:
            print("  - " + it)
        return 1
    n_s = len(docs["schools.json"]["schools"]) if docs["schools.json"] else 0
    n_r = sum(len(s.get("rounds", [])) for s in docs["schools.json"]["schools"]) if docs["schools.json"] else 0
    n_m = len(docs["milestones.json"]["milestones"]) if docs["milestones.json"] else 0
    n_e = len(docs["essays.json"]["essays"]) if docs["essays.json"] else 0
    print("OK — %s · %d escuelas, %d rondas, %d hitos, %d ensayos, %d micrositios"
          % (", ".join(present) or "sin archivos de contenido", n_s, n_r, n_m, n_e, n_sites))
    if "--selftest" in argv:
        return selftest()
    return 0


# ---------------------------------------------------------------- selftest
FIXTURE = {
    "schools": [{
        "id": "x", "name": "X School", "country": "US", "region": "us", "duration_months": 20,
        "rounds": [
            {"id": "x-2027-r1", "intake": "2027-fall", "round": "R1", "ord": 1,
             "deadline": {"date": "2026-09-10", "date_source": "oficial", "date_basis": None,
                          "source_url": "https://x.edu/deadlines", "checked_on": "2026-08-19"},
             "decision": {"date": "2026-12-10", "date_source": "oficial", "date_basis": None,
                          "source_url": "https://x.edu/deadlines", "checked_on": "2026-08-19"}},
            {"id": "x-2027-r2", "intake": "2027-fall", "round": "R2", "ord": 2,
             "deadline": {"date": "2027-01-05", "date_source": "estimado",
                          "date_basis": "R2 de 2023-24, 2024-25 y 2025-26 cayó entre el 5 y el 7 de enero; se toma el 5",
                          "source_url": None, "checked_on": "2026-08-19"}},
        ],
    }],
}


def selftest():
    cases = []

    def expect_fail(label, mut):
        d = copy.deepcopy(FIXTURE)
        mut(d)
        P = validate_all(schools=d)
        cases.append((label, bool(P), P.items[:1]))

    assert not validate_all(schools=copy.deepcopy(FIXTURE)), "el fixture válido debe pasar"

    def corrupt_date(d):
        d["schools"][0]["rounds"][0]["deadline"]["date"] = "2026-13-45"
    expect_fail("fecha corrupta", corrupt_date)

    def empty_basis(d):
        d["schools"][0]["rounds"][1]["deadline"]["date_basis"] = ""
    expect_fail("estimado sin date_basis", empty_basis)

    def drop_url(d):
        d["schools"][0]["rounds"][0]["deadline"]["source_url"] = None
    expect_fail("oficial sin source_url", drop_url)

    def dup_id(d):
        d["schools"][0]["rounds"][1]["id"] = "x-2027-r1"
    expect_fail("id repetido", dup_id)

    def out_of_order(d):
        d["schools"][0]["rounds"][1]["deadline"]["date"] = "2026-09-01"
    expect_fail("rondas fuera de orden", out_of_order)

    def decision_before(d):
        d["schools"][0]["rounds"][0]["decision"]["date"] = "2026-09-01"
    expect_fail("decisión antes del deadline", decision_before)

    ok = True
    for label, failed, first in cases:
        print("  selftest %-28s %s  %s" % (label, "FALLA como debe" if failed else "NO FALLÓ ✗", first[0] if first else ""))
        ok = ok and failed
    print("selftest:", "OK" if ok else "FAIL")
    return 0 if ok else 2


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
