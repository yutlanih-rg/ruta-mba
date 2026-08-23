"""Adaptador de evidencia: 16.-GMAT-Tutor/data/gmat.db, SOLO LECTURA.

Reglas (PLAN.md):
  - Se abre SIEMPRE con URI `file:...?mode=ro`. Nunca se escribe. El mtime no debe cambiar.
  - La tabla `setting` se excluye (puede contener ai_api_key). No se lee ni se copia.
  - `journey_step` no se migra: solo se derivan 4 hitos de alto nivel.
  - Las horas vienen de `attempt.time_taken_seconds` y de `study_session` (ended_at − started_at).
    Una sesión abierta (sin ended_at) no cuenta: no es evidencia todavía.
  - Si la base no existe o está bloqueada, se reporta `available: False` con la razón; la app
    arranca igual y la UI muestra "no disponible", no cero.

Uso:
    snap = gmat.snapshot(path)              # dict con evidencia derivada (no toca ruta.db)
    gmat.sync(con_ruta, snap)               # copia idempotente a evidence + hours_log
    evidence = gmat.evidence_map(snap)      # dict evidence_key -> {done, at, detail, value}
"""
import os
import sys
import sqlite3
import pathlib
import datetime as dt

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP_DIR)
import db as DB  # noqa: E402
from db import rows, row, j, now_iso, _db_lock  # noqa: E402

SOURCE = "gmat-tutor"

# journey_step.id -> evidence_key de Ruta MBA
STEP_MAP = {
    "step.create_mba_account": "gmat_cuenta_creada",
    "step.take_diagnostic_exam_1": "gmat_diagnostico_hecho",
    "step.register_exam": "gmat_cita_agendada",
    "step.exam_sections_and_break": "gmat_examen_presentado",
    "step.wait_for_official_score_report": "gmat_score_oficial",
}
# pasos alternativos que también implican el hito (cualquiera hecho basta)
STEP_ALT = {
    "gmat_examen_presentado": ("step.score_preview_and_send_decision",),
    "gmat_score_oficial": ("step.send_free_score_reports",),
}
EVIDENCE_KEYS = ("gmat_cuenta_creada", "gmat_diagnostico_hecho", "gmat_cita_agendada",
                 "gmat_examen_presentado", "gmat_score_oficial")


def default_path(con=None):
    p = None
    if con is not None:
        p = DB.get_setting(con, "gmat_db_path")
    return p or DB.DEFAULT_SETTINGS["gmat_db_path"]


def open_ro(path):
    """Abre en solo lectura. Lanza FileNotFoundError / sqlite3.Error."""
    p = pathlib.Path(path)
    if not p.is_file():
        raise FileNotFoundError(path)
    uri = p.resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=2.0)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=1")
    return con


def _tables(c):
    return {r["name"] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def _parse(ts):
    if not ts:
        return None
    try:
        return dt.datetime.fromisoformat(str(ts).replace("T", " ")[:19])
    except ValueError:
        return None


def snapshot(path=None, today=None):
    """Lee gmat.db y devuelve la evidencia derivada. Nunca lanza: si falla, available=False."""
    path = path or default_path()
    today = today or dt.date.today()
    out = {"source": SOURCE, "path": path, "available": False, "error": None, "read_at": now_iso(),
           "attempts": None, "attempt_hours": None, "sessions": None, "session_hours": None, "hours": None,
           "last_attempt_at": None, "days_since_last_attempt": None,
           "last_session_at": None, "steps": {}, "milestones": {}, "mock_scores": [], "official_score": None,
           "attempt_rows": [], "session_rows": [], "mtime_before": None, "mtime_after": None}
    try:
        out["mtime_before"] = os.stat(path).st_mtime
    except OSError:
        pass
    try:
        c = open_ro(path)
    except FileNotFoundError:
        out["error"] = "no existe: %s" % path
        return out
    except sqlite3.Error as e:
        out["error"] = "no se pudo abrir (%s): %s" % (type(e).__name__, e)
        return out
    try:
        t = _tables(c)
        # --- intentos
        if "attempt" in t:
            out["attempts"] = row(c.execute("SELECT COUNT(*) n FROM attempt"))["n"]
            out["attempt_hours"] = round((row(c.execute("SELECT COALESCE(SUM(time_taken_seconds),0) s FROM attempt"))["s"] or 0) / 3600.0, 2)
            la = row(c.execute("SELECT MAX(logged_at) t FROM attempt"))["t"]
            out["last_attempt_at"] = la
            if la:
                d = _parse(la)
                out["days_since_last_attempt"] = (today - d.date()).days if d else None
            out["attempt_rows"] = rows(c.execute(
                "SELECT id, logged_at, time_taken_seconds, outcome, mode FROM attempt ORDER BY id"))
        # --- sesiones de estudio
        if "study_session" in t:
            srows = rows(c.execute("SELECT id, started_at, ended_at, kind, topic_id, planned_minutes FROM study_session ORDER BY id"))
            out["sessions"] = len(srows)
            secs = 0.0
            for s in srows:
                a, b = _parse(s["started_at"]), _parse(s["ended_at"])
                s["minutes"] = round((b - a).total_seconds() / 60.0, 1) if (a and b and b > a) else None
                if s["minutes"]:
                    secs += s["minutes"] * 60
            out["session_hours"] = round(secs / 3600.0, 2)
            out["session_rows"] = srows
            ls = row(c.execute("SELECT MAX(started_at) t FROM study_session"))["t"]
            out["last_session_at"] = ls
        if out["attempt_hours"] is not None or out["session_hours"] is not None:
            out["hours"] = round((out["attempt_hours"] or 0) + (out["session_hours"] or 0), 2)
        # --- hitos desde journey_step (solo lectura, solo 4-5 ids)
        if "journey_step" in t:
            steps = {r["id"]: r["done_at"] for r in c.execute("SELECT id, done_at FROM journey_step")}
            out["steps"] = {k: steps.get(k) for k in list(STEP_MAP) + [a for v in STEP_ALT.values() for a in v]}
            for sid, key in STEP_MAP.items():
                done_at = steps.get(sid)
                for alt in STEP_ALT.get(key, ()):
                    done_at = done_at or steps.get(alt)
                out["milestones"][key] = {"done": bool(done_at), "at": done_at, "detail": "journey_step %s" % sid}
        # --- mocks / score
        if "mock_score" in t:
            ms = rows(c.execute("SELECT id, taken_at, source, total, quant, verbal, di FROM mock_score ORDER BY taken_at"))
            out["mock_scores"] = ms
            # diagnóstico también cuenta si hay un mock oficial registrado
            if ms and not out["milestones"].get("gmat_diagnostico_hecho", {}).get("done"):
                off = [m for m in ms if (m.get("source") or "").lower().startswith("official") or "oficial" in (m.get("source") or "").lower()]
                if off:
                    out["milestones"]["gmat_diagnostico_hecho"] = {"done": True, "at": off[0]["taken_at"], "detail": "mock_score %s" % off[0]["source"]}
            real = [m for m in ms if (m.get("source") or "").lower() in ("real", "exam", "official_exam", "examen", "gmat")]
            if real:
                out["official_score"] = real[-1]["total"]
                out["milestones"]["gmat_score_oficial"] = {"done": True, "at": real[-1]["taken_at"], "detail": "mock_score source=%s" % real[-1]["source"], "value": real[-1]["total"]}
        out["available"] = True
    except sqlite3.Error as e:
        out["error"] = "error leyendo (%s): %s" % (type(e).__name__, e)
    finally:
        try:
            c.close()
        except Exception:
            pass
    try:
        out["mtime_after"] = os.stat(path).st_mtime
    except OSError:
        pass
    return out


def evidence_map(snap):
    """dict evidence_key -> {done, at, detail, value}. Vacío si la base no está disponible
    (así el motor cae al estado manual y la UI muestra 'no disponible')."""
    if not snap or not snap.get("available"):
        return {}
    ev = dict(snap.get("milestones") or {})
    ev["applications_count"] = None  # lo resuelve engine con la tabla application, no aquí
    ev.pop("applications_count")
    return ev


def sync(con, snap):
    """Copia idempotente a ruta.db: evidence (cruda) + hours_log (kind=evidence, source=gmat-tutor).
    Nunca toca gmat.db. Si snap no está disponible, no borra nada: la evidencia vieja se conserva."""
    if not snap or not snap.get("available"):
        return {"synced": False, "reason": snap.get("error") if snap else "sin snapshot"}
    n_ev = n_h = 0
    with _db_lock:
        own_tx = not con.in_transaction      # dentro de una petición el servidor ya abrió la transacción
        if own_tx:
            con.execute("BEGIN")
        try:
            for a in snap.get("attempt_rows", []):
                mins = round((a.get("time_taken_seconds") or 0) / 60.0, 2)
                con.execute("""INSERT INTO evidence(source,kind,external_id,at,minutes,json,synced_at)
                               VALUES(?,?,?,?,?,?,?)
                               ON CONFLICT(source,kind,external_id) DO UPDATE SET at=excluded.at, minutes=excluded.minutes,
                               json=excluded.json, synced_at=excluded.synced_at""",
                            (SOURCE, "attempt", str(a["id"]), a.get("logged_at"), mins, j(a), now_iso()))
                n_ev += 1
                eid = row(con.execute("SELECT id FROM evidence WHERE source=? AND kind=? AND external_id=?", (SOURCE, "attempt", str(a["id"]))))["id"]
                _upsert_hours(con, eid, (a.get("logged_at") or "")[:10], mins / 60.0, "gmat", "attempt %s" % a["id"])
                n_h += 1
            for s in snap.get("session_rows", []):
                con.execute("""INSERT INTO evidence(source,kind,external_id,at,minutes,json,synced_at)
                               VALUES(?,?,?,?,?,?,?)
                               ON CONFLICT(source,kind,external_id) DO UPDATE SET at=excluded.at, minutes=excluded.minutes,
                               json=excluded.json, synced_at=excluded.synced_at""",
                            (SOURCE, "study_session", str(s["id"]), s.get("started_at"), s.get("minutes"), j(s), now_iso()))
                n_ev += 1
                if s.get("minutes"):
                    eid = row(con.execute("SELECT id FROM evidence WHERE source=? AND kind=? AND external_id=?", (SOURCE, "study_session", str(s["id"]))))["id"]
                    _upsert_hours(con, eid, (s.get("started_at") or "")[:10], s["minutes"] / 60.0, "gmat", "study_session %s" % s["id"])
                    n_h += 1
            for key, m in (snap.get("milestones") or {}).items():
                con.execute("""INSERT INTO evidence(source,kind,external_id,at,minutes,json,synced_at)
                               VALUES(?,?,?,?,?,?,?)
                               ON CONFLICT(source,kind,external_id) DO UPDATE SET at=excluded.at, json=excluded.json, synced_at=excluded.synced_at""",
                            (SOURCE, "milestone", key, m.get("at"), None, j(m), now_iso()))
                # reflejar en milestone.status solo si la evidencia dice hecho y el usuario no lo marcó manualmente
                if m.get("done"):
                    con.execute("""UPDATE milestone SET status='hecho', done_at=COALESCE(?, done_at), done_source='gmat-tutor'
                                   WHERE evidence_key=? AND (status!='hecho' OR done_source='gmat-tutor')""", (m.get("at"), key))
            DB.set_setting(con, "gmat_last_sync", now_iso())
            DB.set_setting(con, "gmat_last_sync_attempts", str(snap.get("attempts")))
            if own_tx:
                con.execute("COMMIT")
        except Exception:
            if own_tx:
                con.execute("ROLLBACK")
            raise
    return {"synced": True, "evidence": n_ev, "hours_rows": n_h}


def _upsert_hours(con, evidence_id, date, hours, frente, note):
    ex = row(con.execute("SELECT id FROM hours_log WHERE evidence_id=?", (evidence_id,)))
    if ex:
        con.execute("UPDATE hours_log SET date=?, hours=?, frente=?, note=? WHERE id=?", (date, round(hours, 4), frente, note, ex["id"]))
    else:
        con.execute("INSERT INTO hours_log(date,hours,frente,kind,source,evidence_id,note) VALUES(?,?,?,?,?,?,?)",
                    (date, round(hours, 4), frente, "evidence", SOURCE, evidence_id, note))


def status(con, today=None, do_sync=True):
    """Snapshot + sync + resumen para la API. Es lo que llama la portada."""
    snap = snapshot(default_path(con), today)
    res = sync(con, snap) if do_sync else {"synced": False}
    return {
        "available": snap["available"], "error": snap["error"], "path": snap["path"], "read_at": snap["read_at"],
        "attempts": snap["attempts"], "hours": snap["hours"], "attempt_hours": snap["attempt_hours"],
        "session_hours": snap["session_hours"], "sessions": snap["sessions"],
        "last_attempt_at": snap["last_attempt_at"], "days_since_last_attempt": snap["days_since_last_attempt"],
        "last_session_at": snap["last_session_at"],
        "milestones": snap["milestones"], "mock_scores": snap["mock_scores"], "official_score": snap["official_score"],
        "mtime_unchanged": (snap["mtime_before"] == snap["mtime_after"]) if snap["mtime_before"] else None,
        "sync": res,
    }, evidence_map(snap)


if __name__ == "__main__":
    con = DB.init()
    st, ev = status(con)
    for k, v in st.items():
        if k not in ("milestones", "mock_scores"):
            print("%-24s %s" % (k, v))
    print("milestones:")
    for k, v in st["milestones"].items():
        print("   %-26s %s" % (k, v))
