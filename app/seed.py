"""Carga idempotente de content/*.json a SQLite.

    python -m app.seed          (desde la raíz del proyecto)

Reglas:
  - Las filas sembradas se identifican por su `id` de contenido. Correr dos veces no duplica.
  - Los campos de CONTENIDO se actualizan siempre desde el JSON (el JSON es la fuente de verdad).
  - Los campos de ESTADO DEL USUARIO nunca se pisan: milestone.status/done_at/done_source/user_notes,
    y las tablas application/task/document/hours_log/evidence no se tocan aquí.
  - Antes de sembrar se corre el validador; si falla, no se siembra nada.
"""
import os
import sys
import json
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db as DB
from db import _db_lock, j, now_iso

CONTENT = DB.CONTENT_DIR
VALIDATOR = os.path.join(DB.ROOT, "tools", "validate.py")


def _load(name):
    p = os.path.join(CONTENT, name)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _validate():
    """Corre tools/validate.py como gate. Devuelve (ok, salida)."""
    if not os.path.isfile(VALIDATOR):
        return True, "sin validador"
    r = subprocess.run([sys.executable, VALIDATOR], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode == 0, (r.stdout or "") + (r.stderr or "")


def _dblock(b, prefix):
    """Aplana un bloque de fecha {date, time, tz, date_source, date_basis, source_url, checked_on}."""
    b = b or {}
    out = {
        prefix + "_date": b.get("date"),
        prefix + "_source": b.get("date_source"),
        prefix + "_basis": b.get("date_basis"),
        prefix + "_url": b.get("source_url"),
        prefix + "_checked_on": b.get("checked_on"),
    }
    if prefix == "deadline":
        out["deadline_time"] = b.get("time")
        out["deadline_tz"] = b.get("tz")
    return out


# ------------------------------------------------------------------ schools + rounds
def seed_schools(con, doc):
    now = now_iso()
    n_s = n_r = 0
    for s in doc.get("schools", []):
        tu = s.get("tuition") or {}
        lc = s.get("living_cost") or {}
        tf = s.get("toefl") or {}
        gm = s.get("gmat") or {}
        con.execute("""
            INSERT INTO school(id,name,short_name,country,region,city,duration_months,
                tuition_amount,tuition_currency,tuition_note,
                living_cost_amount,living_cost_currency,living_cost_note,
                toefl_policy,toefl_waiver,gmat_policy,website,admissions_url,fit_notes,json,seeded_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name, short_name=excluded.short_name, country=excluded.country,
                region=excluded.region, city=excluded.city, duration_months=excluded.duration_months,
                tuition_amount=excluded.tuition_amount, tuition_currency=excluded.tuition_currency,
                tuition_note=excluded.tuition_note, living_cost_amount=excluded.living_cost_amount,
                living_cost_currency=excluded.living_cost_currency, living_cost_note=excluded.living_cost_note,
                toefl_policy=excluded.toefl_policy, toefl_waiver=excluded.toefl_waiver,
                gmat_policy=excluded.gmat_policy, website=excluded.website,
                admissions_url=excluded.admissions_url, fit_notes=excluded.fit_notes,
                json=excluded.json, seeded_at=excluded.seeded_at
        """, (s["id"], s.get("name"), s.get("short_name"), s.get("country"), s.get("region"),
              s.get("city"), s.get("duration_months"),
              tu.get("amount"), tu.get("currency"), tu.get("note"),
              lc.get("amount"), lc.get("currency"), lc.get("note"),
              tf.get("policy"), 1 if tf.get("waiver_possible") else 0, gm.get("policy"),
              s.get("website"), s.get("admissions_url"), s.get("fit_notes"), j(s), now))
        n_s += 1
        for r in s.get("rounds", []):
            d = _dblock(r.get("deadline"), "deadline")
            dc = _dblock(r.get("decision"), "decision")
            con.execute("""
                INSERT INTO round(id,school_id,intake,round_key,label,ord,
                    deadline_date,deadline_time,deadline_tz,deadline_source,deadline_basis,deadline_url,deadline_checked_on,
                    decision_date,decision_source,decision_basis,decision_url,decision_checked_on,
                    notes,json,seeded_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    school_id=excluded.school_id, intake=excluded.intake, round_key=excluded.round_key,
                    label=excluded.label, ord=excluded.ord,
                    deadline_date=excluded.deadline_date, deadline_time=excluded.deadline_time,
                    deadline_tz=excluded.deadline_tz, deadline_source=excluded.deadline_source,
                    deadline_basis=excluded.deadline_basis, deadline_url=excluded.deadline_url,
                    deadline_checked_on=excluded.deadline_checked_on,
                    decision_date=excluded.decision_date, decision_source=excluded.decision_source,
                    decision_basis=excluded.decision_basis, decision_url=excluded.decision_url,
                    decision_checked_on=excluded.decision_checked_on,
                    notes=excluded.notes, json=excluded.json, seeded_at=excluded.seeded_at
            """, (r["id"], s["id"], r.get("intake"), r.get("round"), r.get("label"), r.get("ord", 0),
                  d["deadline_date"], d["deadline_time"], d["deadline_tz"], d["deadline_source"],
                  d["deadline_basis"], d["deadline_url"], d["deadline_checked_on"],
                  dc["decision_date"], dc["decision_source"], dc["decision_basis"], dc["decision_url"],
                  dc["decision_checked_on"], r.get("notes"), j(r), now))
            n_r += 1
    # rondas que desaparecieron del JSON y no tienen aplicación colgando se eliminan
    json_round_ids = {r["id"] for s in doc.get("schools", []) for r in s.get("rounds", [])}
    for row in con.execute("SELECT id FROM round").fetchall():
        if row["id"] not in json_round_ids:
            used = con.execute("SELECT 1 FROM application WHERE round_id=?", (row["id"],)).fetchone()
            if not used:
                con.execute("DELETE FROM round WHERE id=?", (row["id"],))
    return n_s, n_r


# ------------------------------------------------------------------ milestones
def seed_milestones(con, doc):
    now = now_iso()
    n = 0
    for m in doc.get("milestones", []):
        anchor = m.get("anchor")
        anchor_ref = m.get("anchor_ref")
        if anchor == "fixed":
            anchor_ref = (m.get("fixed_date") or {}).get("date")
        con.execute("""
            INSERT INTO milestone(id,title,frente,via,anchor,anchor_ref,lead_days,critical,
                evidence_key,description,ord,json,seeded_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title, frente=excluded.frente, via=excluded.via, anchor=excluded.anchor,
                anchor_ref=excluded.anchor_ref, lead_days=excluded.lead_days, critical=excluded.critical,
                evidence_key=excluded.evidence_key, description=excluded.description, ord=excluded.ord,
                json=excluded.json, seeded_at=excluded.seeded_at
            -- status / done_at / done_source / user_notes NO se tocan: son del usuario
        """, (m["id"], m.get("title"), m.get("frente"), m.get("via", "ambas"), anchor, anchor_ref,
              m.get("lead_days", 0), 1 if m.get("critical") else 0, m.get("evidence_key"),
              m.get("description"), m.get("ord", 0), j(m), now))
        n += 1
    return n


# ------------------------------------------------------------------ essays (en setting como blob)
def seed_essays(con, doc):
    """Los prompts no tienen estado de usuario en fase 1: se guardan como blob JSON en setting
    (`essays_json`) para que la API los sirva sin otra tabla. La fuente sigue siendo el archivo."""
    essays = doc.get("essays", [])
    DB.set_setting(con, "essays_json", j(essays))
    DB.set_setting(con, "essays_cycle", (doc.get("_meta") or {}).get("cycle", ""))
    return len(essays)


# ------------------------------------------------------------------ driver
def seed_all(con, verbose=False):
    ok, out = _validate()
    if not ok:
        msg = "seed abortado: validate.py falló\n" + out
        if verbose:
            print(msg)
        DB.set_setting(con, "seed_last_error", msg[:2000])
        return {"ok": False, "error": msg}
    result = {"ok": True}
    with _db_lock:
        own_tx = not con.in_transaction
        if own_tx:
            con.execute("BEGIN")
        try:
            schools = _load("schools.json")
            if schools is not None:
                result["schools"], result["rounds"] = seed_schools(con, schools)
            ms = _load("milestones.json")
            if ms is not None:
                result["milestones"] = seed_milestones(con, ms)
            es = _load("essays.json")
            if es is not None:
                result["essays"] = seed_essays(con, es)
            DB.set_setting(con, "seed_last_at", now_iso())
            DB.set_setting(con, "seed_last_error", "")
            if own_tx:
                con.execute("COMMIT")
        except Exception:
            if own_tx:
                con.execute("ROLLBACK")
            raise
    if verbose:
        print("seed:", result)
    return result


def main():
    con = DB.init()
    r = seed_all(con, verbose=True)
    print("counts:", DB.counts(con))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
