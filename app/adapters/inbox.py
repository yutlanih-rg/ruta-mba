"""Inbox de evidencia: recibe los blobs de localStorage de las otras apps (vía tools/hub-sync.js) y
deriva evidencia + horas. Nunca pide nada a las apps: ellas empujan; si el hub no está, no pasa nada.

Apps conocidas y de dónde sale el tiempo:
  toefl-lab      localStorage['toefl-lab-v1']      log[{t, task, ms}] + days{YYYY-MM-DD:{minutes}}  → minutos reales   frente toefl
  sentence-lab   localStorage['sentence-lab-v1']   log[{t, task, ms}] + days                         → minutos reales   frente ingles
  chunk-trainer  localStorage['chunk-trainer-v2']  progress{id:{a, at, n, ...}}  (solo timestamps)  → minutos ESTIMADOS por agrupación  frente ingles
  primer-draft   localStorage['primer-draft-v1']   prog{id:{a, at, n, ...}}      (solo timestamps)  → minutos ESTIMADOS por agrupación  frente ingles
  pimsleur       localStorage['francais.progress.v1'] {id:{position, duration, completed, completedAt, lastOpened}} → minutos de audio reales  frente ingles (francés; tercer idioma INSEAD)

Regla: minutos reales → hours_log.kind='evidence'. Minutos estimados por agrupación de timestamps →
también kind='evidence' pero con note '[estimado] …' y evidence.json.estimated=true; la UI los separa.
Nada se inventa: sin timestamps no hay minutos.
"""
import os
import sys
import json
import datetime as dt

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP_DIR)
import db as DB  # noqa: E402
from db import rows, row, j, uj, now_iso, _db_lock  # noqa: E402

KNOWN = {
    "toefl-lab": {"keys": ["toefl-lab-v1"], "frente": "toefl", "label": "TOEFL Lab", "kind": "log"},
    "sentence-lab": {"keys": ["sentence-lab-v1"], "frente": "ingles", "label": "Sentence Lab", "kind": "log"},
    "chunk-trainer": {"keys": ["chunk-trainer-v2"], "frente": "ingles", "label": "Chunk Trainer", "kind": "progress", "field": "progress"},
    "primer-draft": {"keys": ["primer-draft-v1"], "frente": "ingles", "label": "Primer draft", "kind": "progress", "field": "prog"},
    "pimsleur": {"keys": ["francais.progress.v1"], "frente": "ingles", "label": "Pimsleur (francés)", "kind": "audio"},
}
CLUSTER_GAP_MIN = 15      # respuestas separadas por más de 15 min son otra sesión
MIN_PER_ANSWER = 0.5      # piso: media hora por... no: medio minuto por respuesta (una sesión de 1 respuesta = 0.5 min)
MAX_SESSION_MIN = 120     # tope de cordura por sesión agrupada


def _ms_to_date(ms):
    try:
        return dt.datetime.fromtimestamp(float(ms) / 1000.0)
    except Exception:
        return None


def _iso(d):
    return d.replace(microsecond=0).isoformat(sep=" ") if d else None


# ------------------------------------------------------------------ derivadores
def derive_log(blob):
    """{log:[{t, task, ms, p?}], days:{...}} → items por entrada de log."""
    out = []
    for e in (blob.get("log") or []):
        if e.get("p"):          # provisional (TOEFL Lab): no cuenta
            continue
        t = e.get("t")
        d = _ms_to_date(t)
        if not d:
            continue
        mins = round(float(e.get("ms") or 0) / 60000.0, 2)
        out.append({"kind": "log", "external_id": str(int(t)), "at": _iso(d), "minutes": mins,
                    "estimated": False, "task": e.get("task"), "score": e.get("score")})
    return out


def derive_progress(blob, field):
    """{field:{id:{at,...}}} → sesiones estimadas agrupando timestamps `at` (y `last`, `mastered`)."""
    prog = blob.get(field) or {}
    stamps = []
    for pid, r in prog.items():
        if not isinstance(r, dict):
            continue
        for k in ("at", "last", "m", "r", "l", "mastered"):
            v = r.get(k)
            if isinstance(v, (int, float)) and v > 1e12:
                stamps.append(float(v))
    stamps = sorted(set(stamps))
    out = []
    if not stamps:
        return out
    cur = [stamps[0]]
    for s in stamps[1:]:
        if (s - cur[-1]) / 60000.0 <= CLUSTER_GAP_MIN:
            cur.append(s)
        else:
            out.append(cur)
            cur = [s]
    out.append(cur)
    items = []
    for grp in out:
        span = (grp[-1] - grp[0]) / 60000.0
        mins = round(min(MAX_SESSION_MIN, max(span, MIN_PER_ANSWER * len(grp))), 2)
        d = _ms_to_date(grp[0])
        items.append({"kind": "session", "external_id": str(int(grp[0])), "at": _iso(d), "minutes": mins,
                      "estimated": True, "answers": len(grp), "span_min": round(span, 1)})
    return items


def derive_audio(blob):
    """Pimsleur: por lección, minutos escuchados = duration si completed, si no position (máximo alcanzado)."""
    items = []
    for lid, r in (blob or {}).items():
        if not isinstance(r, dict):
            continue
        pos = float(r.get("position") or 0)
        dur = float(r.get("duration") or 0)
        done = bool(r.get("completed"))
        secs = dur if (done and dur) else pos
        if secs <= 0:
            continue
        ts = r.get("completedAt") or r.get("lastOpened")
        d = _ms_to_date(ts) if ts else None
        items.append({"kind": "lesson", "external_id": str(lid), "at": _iso(d), "minutes": round(secs / 60.0, 2),
                      "estimated": False, "completed": done, "percent": r.get("percent")})
    return items


def derive(app, data):
    """data = {localStorageKey: rawString|obj}. Devuelve (items, info)."""
    spec = KNOWN.get(app)
    if not spec:
        return [], {"known": False}
    blob = None
    for k in spec["keys"]:
        v = data.get(k)
        if v is None:
            continue
        if isinstance(v, str):
            try:
                v = json.loads(v)
            except Exception:
                v = None
        if v is not None:
            blob = v
            break
    if blob is None:
        return [], {"known": True, "empty": True}
    if spec["kind"] == "log":
        items = derive_log(blob)
    elif spec["kind"] == "progress":
        items = derive_progress(blob, spec["field"])
    else:
        items = derive_audio(blob)
    return items, {"known": True, "empty": False, "items": len(items)}


# ------------------------------------------------------------------ persistencia
def ingest(con, app, data, origin=None):
    items, info = derive(app, data)
    spec = KNOWN.get(app, {"frente": None, "label": app})
    n_new = n_upd = 0
    with _db_lock:
        own = not con.in_transaction
        if own:
            con.execute("BEGIN")
        try:
            for it in items:
                ex = row(con.execute("SELECT id FROM evidence WHERE source=? AND kind=? AND external_id=?", (app, it["kind"], it["external_id"])))
                con.execute("""INSERT INTO evidence(source,kind,external_id,at,minutes,json,synced_at) VALUES(?,?,?,?,?,?,?)
                               ON CONFLICT(source,kind,external_id) DO UPDATE SET at=excluded.at, minutes=excluded.minutes, json=excluded.json, synced_at=excluded.synced_at""",
                            (app, it["kind"], it["external_id"], it["at"], it["minutes"], j(it), now_iso()))
                eid = row(con.execute("SELECT id FROM evidence WHERE source=? AND kind=? AND external_id=?", (app, it["kind"], it["external_id"])))["id"]
                if it["minutes"] and it["minutes"] > 0:
                    note = ("[estimado] " if it.get("estimated") else "") + "%s %s" % (it["kind"], it["external_id"])
                    date = (it["at"] or now_iso())[:10]
                    hl = row(con.execute("SELECT id FROM hours_log WHERE evidence_id=?", (eid,)))
                    if hl:
                        con.execute("UPDATE hours_log SET date=?, hours=?, frente=?, note=? WHERE id=?", (date, round(it["minutes"] / 60.0, 4), spec["frente"], note, hl["id"]))
                        n_upd += 1
                    else:
                        con.execute("INSERT INTO hours_log(date,hours,frente,kind,source,evidence_id,note) VALUES(?,?,?,?,?,?,?)",
                                    (date, round(it["minutes"] / 60.0, 4), spec["frente"], "evidence", app, eid, note))
                        n_new += 1
                if ex:
                    pass
            # estado de sync por app (blob crudo NO se guarda completo para no engordar la BD; sí un resumen)
            DB.set_setting(con, "ingest_%s_last" % app, now_iso())
            DB.set_setting(con, "ingest_%s_origin" % app, origin or "")
            DB.set_setting(con, "ingest_%s_items" % app, str(len(items)))
            if own:
                con.execute("COMMIT")
        except Exception:
            if own:
                con.execute("ROLLBACK")
            raise
    return {"ok": True, "app": app, "label": spec.get("label"), "known": info.get("known", False), "items": len(items),
            "hours_new": n_new, "hours_updated": n_upd,
            "minutes_total": round(sum(i["minutes"] for i in items), 1),
            "minutes_estimated": round(sum(i["minutes"] for i in items if i.get("estimated")), 1)}


def status(con):
    out = []
    for app, spec in KNOWN.items():
        last = DB.get_setting(con, "ingest_%s_last" % app)
        agg = row(con.execute("""SELECT COUNT(*) n, COALESCE(SUM(h.hours),0) hours,
                                        COALESCE(SUM(CASE WHEN h.note LIKE '[estimado]%' THEN h.hours ELSE 0 END),0) est,
                                        MAX(h.date) last_date
                                 FROM hours_log h WHERE h.source=? AND h.kind='evidence'""", (app,)))
        out.append({"app": app, "label": spec["label"], "frente": spec["frente"], "keys": spec["keys"],
                    "last_sync": last, "rows": agg["n"], "hours": round(agg["hours"], 2), "hours_estimated": round(agg["est"], 2),
                    "last_date": agg["last_date"]})
    return out
