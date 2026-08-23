"""Motor de Ruta MBA: planificación inversa, ruta crítica, compuerta go/no-go, presupuesto de horas.

Todo es función pura sobre la conexión + la fecha de hoy; nada aquí escribe salvo
`resolve_gate` y `log_replan`, que son acciones explícitas del usuario.

Conceptos
  vía (track)        : 'via-2027-r2' | 'via-2028-r1'. Solo una activa. El gate la conmuta.
  ronda objetivo     : la ronda de cada escuela que sirve a la vía activa. Por defecto
                       (intake == track.intake y round_key == track.round_key); si la ronda trae
                       `via` en su json, ese valor manda (INSEAD R3, HEC R5, IMD ene-2028, IE rolling).
  ancla              : el deadline más temprano entre las rondas objetivo de las escuelas
                       *capturadas* (application.status en aplicando/enviada/entrevista); si no hay
                       ninguna capturada, de todas las escuelas. Contra él se calcula la cadena global.
  cadena             : milestones.json × ancla → fecha límite segura de cada hito.
  restricción activa : el hito pendiente con menos holgura (días desde hoy); en empate gana critical.
  procedencia        : cada fecha derivada hereda oficial/estimado del deadline del que cuelga.
"""
import os
import sys
import json
import datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db as DB
from db import rows, row, uj, get_setting, set_setting, now_iso, _db_lock

GATE_ID = "go-nogo-nov-2026"
CAPTURED_STATUSES = ("aplicando", "enviada", "entrevista", "admitido")


def D(s):
    return dt.date.fromisoformat(s) if s else None


# ------------------------------------------------------------------ vías y rondas objetivo
def active_track(con):
    t = row(con.execute("SELECT * FROM track WHERE active=1 ORDER BY id LIMIT 1"))
    if not t:
        t = row(con.execute("SELECT * FROM track ORDER BY id LIMIT 1"))
    return t


def track_via(track):
    """'via-2027-r2' -> '2027-r2'"""
    return track["id"].replace("via-", "", 1)


def target_rounds(con, track, only_captured=None):
    """Rondas que sirven a la vía, una por escuela (la más temprana si hubiera varias).
    Devuelve lista de dicts ronda+escuela ordenada por deadline."""
    via = track_via(track)
    rs = rows(con.execute("""
        SELECT r.*, s.name school_name, s.short_name, s.region, s.duration_months,
               a.status app_status, a.id app_id
        FROM round r JOIN school s ON s.id=r.school_id
        LEFT JOIN application a ON a.school_id=s.id
        ORDER BY r.deadline_date"""))
    # Si una escuela declara `via` en alguna ronda, solo cuentan sus rondas explícitas (Cambridge R3,
    # INSEAD R3, HEC R5...): la R2 "natural" de esa escuela no sirve a la vía.
    explicit_schools = set()
    for r in rs:
        rj = uj(r.get("json"), {}) or {}
        if rj.get("via"):
            explicit_schools.add(r["school_id"])
    out = {}
    for r in rs:
        rj = uj(r.get("json"), {}) or {}
        rvia = rj.get("via")
        if r["school_id"] in explicit_schools:
            serves = (rvia == via)
        else:
            serves = (r["intake"] == track["intake"] and r["round_key"] == track["round_key"])
        if not serves:
            continue
        sid = r["school_id"]
        if sid not in out:       # ya viene ordenado por deadline: la primera es la más temprana
            out[sid] = r
    lst = list(out.values())
    captured = [r for r in lst if r.get("app_status") in CAPTURED_STATUSES]
    if only_captured is None:
        only_captured = bool(captured)
    if only_captured and captured:
        lst = captured
    lst.sort(key=lambda r: (r["deadline_date"], r["school_id"]))
    return lst


def anchor_round(con, track):
    lst = target_rounds(con, track)
    return lst[0] if lst else None


# ------------------------------------------------------------------ planificación inversa (C1)
def load_templates(con):
    ms = rows(con.execute("SELECT * FROM milestone ORDER BY ord, id"))
    for m in ms:
        m["json_obj"] = uj(m.get("json"), {}) or {}
    return ms


def compute_chain(templates, deadline_date, deadline_source, deadline_basis, gate, via,
                  today, evidence=None, anchor_label=None):
    """Dado un deadline (date, source, basis) y las plantillas, devuelve la lista de hitos con su
    fecha límite segura, procedencia heredada, holgura y estado.

    evidence: dict evidence_key -> {"done": bool, "at": str|None, "detail": str|None} (del adaptador).
    """
    evidence = evidence or {}
    by_id = {m["id"]: m for m in templates}
    memo = {}

    def resolve(mid, stack=()):
        if mid in memo:
            return memo[mid]
        m = by_id[mid]
        a = m["anchor"]
        lead = int(m["lead_days"] or 0)
        if a == "round_deadline":
            base, src, basis, anc = deadline_date, deadline_source, deadline_basis, anchor_label or "deadline"
        elif a == "gate":
            base, src, basis, anc = D(gate["fecha_resolucion"]), "oficial", None, "go/no-go"
        elif a == "fixed":
            fd = (m["json_obj"].get("fixed_date") or {})
            base, src, basis, anc = D(fd.get("date")), fd.get("date_source") or "estimado", fd.get("date_basis"), "fecha fija"
        elif a == "milestone":
            ref = m["anchor_ref"]
            if ref in stack or ref not in by_id:
                base, src, basis, anc = None, "estimado", "ancla irresoluble", ref
            else:
                parent = resolve(ref, stack + (mid,))
                base, src, basis, anc = parent["due"], parent["source"], parent["basis"], parent["title"]
        else:
            base, src, basis, anc = None, "estimado", "ancla desconocida", None
        due = (base - dt.timedelta(days=lead)) if base else None
        memo[mid] = {"due": due, "source": src, "basis": basis, "anchor_title": anc, "title": m["title"]}
        return memo[mid]

    out = []
    for m in templates:
        mvia = m["via"] or "ambas"
        if mvia not in ("ambas", via):
            continue
        r = resolve(m["id"])
        due = r["due"]
        ev = evidence.get(m["evidence_key"]) if m.get("evidence_key") else None
        # estado: evidencia del adaptador manda; si no, lo marcado por el usuario
        if ev is not None:
            done = bool(ev.get("done"))
            done_source = "evidencia" if done else None
            done_at = ev.get("at") if done else None
        else:
            done = (m.get("status") == "hecho")
            done_source = m.get("done_source") or ("manual" if done else None)
            done_at = m.get("done_at")
        skipped = (m.get("status") == "omitido")
        days_left = (due - today).days if due else None
        out.append({
            "id": m["id"], "title": m["title"], "frente": m["frente"], "via": mvia,
            "anchor": m["anchor"], "anchor_ref": m["anchor_ref"], "anchor_title": r["anchor_title"],
            "lead_days": m["lead_days"], "critical": int(m["critical"] or 0),
            "evidence_key": m.get("evidence_key"),
            "evidence": ev,
            "description": m.get("description"),
            "due": due.isoformat() if due else None,
            "source": r["source"], "basis": r["basis"],
            "days_left": days_left,
            "overdue": (days_left is not None and days_left < 0 and not done and not skipped),
            "done": done, "done_at": done_at, "done_source": done_source,
            "skipped": skipped,
            "user_notes": m.get("user_notes"),
            "ord": m["ord"],
        })
    out.sort(key=lambda x: (x["due"] or "9999-12-31", x["ord"]))
    return out


# ------------------------------------------------------------------ ruta crítica (C2 / C2b)
def active_constraint(chain):
    """El eslabón más cerca de romperse: hito pendiente con menor holgura. En empate gana critical=1,
    luego el de menor ord. Devuelve el hito o None."""
    pend = [m for m in chain if not m["done"] and not m["skipped"] and m["days_left"] is not None]
    if not pend:
        return None
    pend.sort(key=lambda m: (m["days_left"], -m["critical"], m["ord"]))
    return pend[0]


def root_blocker(chain, gate):
    """El diagnóstico GMAT es el bloqueo raíz mientras no exista (PLAN.md). Si ya existe, el bloqueo
    raíz es el umbral del gate (si sigue null) y si no, la restricción activa."""
    diag = next((m for m in chain if m["id"] == "gmat_diagnostico_hecho"), None)
    if diag and not diag["done"]:
        return {"kind": "diagnostico", "milestone": diag,
                "text": "Sin el Examen de Práctica Oficial 1 no se puede fijar el umbral del go/no-go ni dimensionar las horas."}
    if gate and gate.get("umbral") is None and not gate.get("resuelto_en"):
        return {"kind": "umbral", "milestone": next((m for m in chain if m["id"] == "umbral_gonogo_fijado"), None),
                "text": "Diagnóstico hecho; falta fijar el umbral del go/no-go."}
    return {"kind": "restriccion", "milestone": active_constraint(chain), "text": None}


# ------------------------------------------------------------------ compuerta (C3)
def get_gate(con):
    return row(con.execute("SELECT * FROM gate WHERE id=?", (GATE_ID,)))


def gate_state(con, today, evidence=None):
    g = get_gate(con)
    if not g:
        return None
    fr = D(g["fecha_resolucion"])
    ev = (evidence or {}).get("gmat_diagnostico_hecho") or {}
    score_ev = (evidence or {}).get("gmat_score_oficial") or {}
    out = dict(g)
    out["days_to_resolution"] = (fr - today).days
    out["diagnostico_hecho"] = bool(ev.get("done"))
    out["umbral_fijable"] = bool(ev.get("done"))
    out["score_oficial"] = score_ev.get("value")
    if g["resuelto_en"]:
        out["estado"] = "resuelto:" + (g["resultado"] or "")
    elif g["umbral"] is None:
        out["estado"] = "bloqueado-sin-umbral"
    elif out["score_oficial"] is not None:
        out["estado"] = "evaluable"
        out["cumple"] = out["score_oficial"] >= g["umbral"]
    else:
        out["estado"] = "pendiente-score"
    return out


def set_gate_threshold(con, umbral, note=None):
    with _db_lock:
        con.execute("UPDATE gate SET umbral=?, notes=COALESCE(?, notes) WHERE id=?", (umbral, note, GATE_ID))
    return get_gate(con)


def resolve_gate(con, result, note=None, when=None):
    """Resuelve la compuerta y conmuta la vía activa. No borra nada: escuelas, aplicaciones, hitos
    marcados, ensayos y recomendadores son independientes de la vía; solo cambian las fechas."""
    if result not in ("go", "no-go"):
        raise ValueError("result debe ser 'go' o 'no-go'")
    g = get_gate(con)
    target = g["rama_go"] if result == "go" else g["rama_nogo"]
    with _db_lock:
        con.execute("UPDATE gate SET resuelto_en=?, resultado=?, notes=COALESCE(?, notes) WHERE id=?",
                    (when or now_iso(), result, note, GATE_ID))
        con.execute("UPDATE track SET active=CASE WHEN id=? THEN 1 ELSE 0 END", (target,))
        # las aplicaciones capturadas se re-apuntan a la ronda objetivo de la nueva vía (misma escuela)
        track = row(con.execute("SELECT * FROM track WHERE id=?", (target,)))
        for r in target_rounds(con, track, only_captured=False):
            con.execute("UPDATE application SET round_id=?, updated_at=? WHERE school_id=?",
                        (r["id"], now_iso(), r["school_id"]))
    return get_gate(con)


def reopen_gate(con):
    """Deshace una resolución (solo para pruebas / error humano). Vuelve a la rama go."""
    g = get_gate(con)
    with _db_lock:
        con.execute("UPDATE gate SET resuelto_en=NULL, resultado=NULL WHERE id=?", (GATE_ID,))
        con.execute("UPDATE track SET active=CASE WHEN id=? THEN 1 ELSE 0 END", (g["rama_go"],))
        track = row(con.execute("SELECT * FROM track WHERE id=?", (g["rama_go"],)))
        for r in target_rounds(con, track, only_captured=False):
            con.execute("UPDATE application SET round_id=?, updated_at=? WHERE school_id=?",
                        (r["id"], now_iso(), r["school_id"]))
    return get_gate(con)


# ------------------------------------------------------------------ horas y deuda (C4)
def week_start(d):
    return d - dt.timedelta(days=d.weekday())  # lunes


def hours_budget(con, today, track=None):
    """planeadas = semanas desde plan_start × hours_per_week (semanas completas + fracción).
    evidencia = Σ hours_log.kind='evidence'. replan = Σ hours_log.kind='replan' (horas que una
    replanificación explícita descuenta del plan). deuda = planeadas − evidencia − replan. Nunca se
    reinicia sola: solo baja con evidencia o con una fila replan."""
    track = track or active_track(con)
    start = D(track.get("plan_start") or get_setting(con, "plan_start")) or today
    hpw = float(track.get("hours_per_week") or get_setting(con, "hours_per_week", 13) or 13)
    days = max(0, (today - start).days + 1)
    planned = round(hpw * days / 7.0, 2)
    ev = row(con.execute("SELECT COALESCE(SUM(hours),0) h, COUNT(*) n FROM hours_log WHERE kind='evidence'"))
    rp = row(con.execute("SELECT COALESCE(SUM(hours),0) h, COUNT(*) n FROM hours_log WHERE kind='replan'"))
    ws = week_start(today)
    wk = row(con.execute("SELECT COALESCE(SUM(hours),0) h FROM hours_log WHERE kind='evidence' AND date>=? AND date<=?",
                         (ws.isoformat(), (ws + dt.timedelta(days=6)).isoformat())))
    by_front = rows(con.execute("SELECT COALESCE(frente,'sin-frente') frente, ROUND(SUM(hours),2) hours FROM hours_log WHERE kind='evidence' GROUP BY frente"))
    last = row(con.execute("SELECT MAX(date) d FROM hours_log WHERE kind='evidence'"))
    weeks = []
    # últimas 8 semanas: planeadas vs evidencia
    for i in range(7, -1, -1):
        w0 = ws - dt.timedelta(days=7 * i)
        w1 = w0 + dt.timedelta(days=6)
        if w1 < start:
            continue
        h = row(con.execute("SELECT COALESCE(SUM(hours),0) h FROM hours_log WHERE kind='evidence' AND date>=? AND date<=?",
                            (w0.isoformat(), w1.isoformat())))["h"]
        # planeadas de esa semana (parcial si empieza antes de plan_start o termina después de hoy)
        eff0 = max(w0, start)
        eff1 = min(w1, today)
        pdays = max(0, (eff1 - eff0).days + 1)
        weeks.append({"week_start": w0.isoformat(), "planned": round(hpw * pdays / 7.0, 2), "evidence": round(h, 2)})
    return {
        "plan_start": start.isoformat(), "hours_per_week": hpw, "days_elapsed": days,
        "planned": planned, "evidence": round(ev["h"], 2), "evidence_rows": ev["n"],
        "replan": round(rp["h"], 2), "replan_rows": rp["n"],
        "debt": round(planned - ev["h"] - rp["h"], 2),
        "week": {"start": ws.isoformat(), "evidence": round(wk["h"], 2), "planned": hpw},
        "by_front": by_front, "last_evidence_date": last["d"], "weeks": weeks,
    }


def log_replan(con, hours, note, date=None):
    """Replanificación explícita y registrada: descuenta horas de la deuda. Es la única forma de
    bajar la deuda sin evidencia."""
    if not note or not note.strip():
        raise ValueError("una replanificación requiere nota")
    with _db_lock:
        con.execute("INSERT INTO hours_log(date,hours,frente,kind,source,note) VALUES(?,?,?,?,?,?)",
                    (date or dt.date.today().isoformat(), float(hours), None, "replan", "replan", note))


# ------------------------------------------------------------------ plan completo
def plan(con, today=None, evidence=None):
    """Todo lo que la UI necesita: vía, ancla, cadena global, cadena por escuela, restricción activa,
    bloqueo raíz, gate, horas. `evidence` viene del adaptador (dict por evidence_key)."""
    today = today or dt.date.today()
    track = active_track(con)
    via = track_via(track)
    gate = get_gate(con)
    templates = load_templates(con)
    anchor = anchor_round(con, track)
    if anchor:
        chain = compute_chain(templates, D(anchor["deadline_date"]), anchor["deadline_source"],
                              anchor["deadline_basis"], gate, via, today, evidence,
                              anchor_label="%s %s" % (anchor["short_name"] or anchor["school_name"], anchor["label"] or anchor["round_key"]))
    else:
        chain = []
    constraint = active_constraint(chain)
    per_school = []
    for r in target_rounds(con, track, only_captured=False):
        ch = compute_chain(templates, D(r["deadline_date"]), r["deadline_source"], r["deadline_basis"],
                           gate, via, today, evidence,
                           anchor_label="%s %s" % (r["short_name"] or r["school_name"], r["label"] or r["round_key"]))
        per_school.append({
            "school_id": r["school_id"], "school": r["short_name"] or r["school_name"],
            "round_id": r["id"], "round": r["label"] or r["round_key"], "intake": r["intake"],
            "deadline": r["deadline_date"], "deadline_time": r["deadline_time"], "deadline_tz": r["deadline_tz"],
            "deadline_source": r["deadline_source"], "deadline_basis": r["deadline_basis"],
            "captured": r.get("app_status") in CAPTURED_STATUSES, "app_status": r.get("app_status"),
            "days_to_deadline": (D(r["deadline_date"]) - today).days,
            "milestones": ch,
            "active_constraint": active_constraint(ch),
        })
    return {
        "today": today.isoformat(),
        "track": track, "via": via,
        "anchor": anchor and {
            "school_id": anchor["school_id"], "school": anchor["short_name"] or anchor["school_name"],
            "round_id": anchor["id"], "round": anchor["label"] or anchor["round_key"],
            "deadline": anchor["deadline_date"], "deadline_time": anchor["deadline_time"], "deadline_tz": anchor["deadline_tz"],
            "source": anchor["deadline_source"], "basis": anchor["deadline_basis"],
            "captured": anchor.get("app_status") in CAPTURED_STATUSES,
            "days_to_deadline": (D(anchor["deadline_date"]) - today).days,
        },
        "anchor_mode": "capturadas" if (anchor and anchor.get("app_status") in CAPTURED_STATUSES) else "todas",
        "chain": chain,
        "active_constraint": constraint,
        "constraint_on_estimate": bool(constraint and constraint["source"] == "estimado"),
        "root_blocker": root_blocker(chain, gate),
        "gate": gate_state(con, today, evidence),
        "hours": hours_budget(con, today, track),
        "per_school": per_school,
    }


if __name__ == "__main__":
    con = DB.init()
    p = plan(con)
    print("vía:", p["via"], "ancla:", p["anchor"] and (p["anchor"]["school"], p["anchor"]["deadline"]))
    for m in p["chain"]:
        print("  %-38s %s  %-8s %4s d  %s" % (m["id"], m["due"], m["source"], m["days_left"], "HECHO" if m["done"] else ""))
    print("restricción activa:", p["active_constraint"] and p["active_constraint"]["id"])
    print("bloqueo raíz:", p["root_blocker"]["kind"])
    print("horas:", p["hours"]["planned"], "planeadas /", p["hours"]["evidence"], "evidencia / deuda", p["hours"]["debt"])
