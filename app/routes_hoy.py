"""Vista Hoy: evidencia de la semana, bloqueo raíz, días al go/no-go, tareas del día. Y la compuerta."""
import datetime as dt
from db import rows, row, j, uj, now_iso, get_setting, set_setting
import engine as E
from adapters import gmat


def _today(c):
    ov = get_setting(c, "today_override", "")
    if ov:
        try:
            return dt.date.fromisoformat(ov)
        except ValueError:
            pass
    return dt.date.today()


def _plan(c):
    today = _today(c)
    ev_status, evidence = gmat.status(c, today)
    # applications_count lo resuelve aquí (no es del adaptador)
    n_apps = row(c.execute("SELECT COUNT(*) n FROM application WHERE status IN ('aplicando','enviada','entrevista','admitido')"))["n"]
    evidence = dict(evidence)
    evidence["applications_count"] = {"done": n_apps > 0, "at": None, "detail": "%d aplicaciones capturadas" % n_apps, "value": n_apps}
    # umbral del gate como evidencia del hito umbral_gonogo_fijado
    g = E.get_gate(c)
    evidence["gate_umbral"] = {"done": g is not None and g["umbral"] is not None, "at": None,
                               "detail": ("umbral %s" % g["umbral"]) if g and g["umbral"] is not None else "umbral sin fijar", "value": g and g["umbral"]}
    p = E.plan(c, today, evidence)
    p["evidence_source"] = ev_status
    return p, today


def register(router, ApiError):

    @router.route("GET", "/api/hoy")
    def api_hoy(c, p, q, body):
        plan, today = _plan(c)
        tasks = rows(c.execute("""SELECT * FROM task WHERE status='pendiente' AND (due_date IS NULL OR due_date<=?)
                                  ORDER BY COALESCE(due_date,'9999') , id""", ((today + dt.timedelta(days=1)).isoformat(),)))
        overdue = [m for m in plan["chain"] if m["overdue"]]
        soon = [m for m in plan["chain"] if not m["done"] and not m["skipped"] and m["days_left"] is not None and 0 <= m["days_left"] <= 14]
        ev = plan["evidence_source"]
        SHORT = {"gmat_cuenta_creada": "cuenta", "gmat_diagnostico_hecho": "diagnóstico", "umbral_gonogo_fijado": "umbral",
                 "gmat_cita_agendada": "cita", "gmat_examen_presentado": "examen", "gmat_score_oficial": "score"}
        chain_gmat = [dict(m, short=SHORT[m["id"]]) for m in plan["chain"] if m["id"] in SHORT]
        chain_gmat.sort(key=lambda m: m["due"] or "9999")
        gate = dict(plan["gate"]) if plan["gate"] else None
        if gate:
            ps = dt.date.fromisoformat(plan["hours"]["plan_start"])
            gate["total_days"] = (dt.date.fromisoformat(gate["fecha_resolucion"]) - ps).days
        return {
            "today": today.isoformat(),
            "chain_gmat": chain_gmat,
            "evidence": {
                "available": ev["available"], "error": ev["error"],
                "week_hours": plan["hours"]["week"]["evidence"], "week_planned": plan["hours"]["week"]["planned"],
                "days_since_last_attempt": ev["days_since_last_attempt"], "attempts": ev["attempts"],
                "hours_total": ev["hours"], "last_attempt_at": ev["last_attempt_at"],
                "debt": plan["hours"]["debt"], "planned": plan["hours"]["planned"], "evidence_hours": plan["hours"]["evidence"],
                "plan_start": plan["hours"]["plan_start"], "weeks": plan["hours"]["weeks"],
                "read_at": ev["read_at"], "path": ev["path"],
            },
            "root_blocker": plan["root_blocker"],
            "gate": gate,
            "track": plan["track"], "via": plan["via"],
            "anchor": plan["anchor"], "anchor_mode": plan["anchor_mode"],
            "active_constraint": plan["active_constraint"],
            "constraint_on_estimate": plan["constraint_on_estimate"],
            "overdue": overdue, "soon": soon,
            "tasks": tasks,
        }

    @router.route("GET", "/api/plan")
    def api_plan(c, p, q, body):
        plan, today = _plan(c)
        return plan

    # ---------------- tareas del día
    @router.route("POST", "/api/tasks")
    def api_task_add(c, p, q, body):
        title = (body.get("title") or "").strip()
        if not title:
            raise ApiError(400, "la tarea necesita título")
        c.execute("INSERT INTO task(title,frente,milestone_id,school_id,due_date,notes) VALUES(?,?,?,?,?,?)",
                  (title, body.get("frente"), body.get("milestone_id"), body.get("school_id"), body.get("due_date"), body.get("notes")))
        return row(c.execute("SELECT * FROM task WHERE id=last_insert_rowid()"))

    @router.route("PUT", "/api/tasks/{tid}")
    def api_task_put(c, p, q, body):
        t = row(c.execute("SELECT * FROM task WHERE id=?", (p["tid"],)))
        if not t:
            raise ApiError(404, "tarea no existe")
        st = body.get("status", t["status"])
        if st not in ("pendiente", "hecha", "cancelada"):
            raise ApiError(400, "status inválido")
        c.execute("UPDATE task SET title=?, frente=?, due_date=?, status=?, done_at=?, notes=? WHERE id=?",
                  (body.get("title", t["title"]), body.get("frente", t["frente"]), body.get("due_date", t["due_date"]), st,
                   now_iso() if st == "hecha" else None, body.get("notes", t["notes"]), p["tid"]))
        return row(c.execute("SELECT * FROM task WHERE id=?", (p["tid"],)))

    @router.route("DELETE", "/api/tasks/{tid}")
    def api_task_del(c, p, q, body):
        c.execute("DELETE FROM task WHERE id=?", (p["tid"],))
        return {"ok": True}

    # ---------------- hitos: marcar a mano (solo los que NO tienen evidence_key)
    @router.route("PUT", "/api/milestones/{mid}")
    def api_milestone_put(c, p, q, body):
        m = row(c.execute("SELECT * FROM milestone WHERE id=?", (p["mid"],)))
        if not m:
            raise ApiError(404, "hito no existe")
        st = body.get("status")
        if st is not None:
            if st not in ("pendiente", "hecho", "omitido"):
                raise ApiError(400, "status inválido")
            if m["evidence_key"] and st == "hecho" and m["evidence_key"].startswith("gmat_"):
                raise ApiError(409, "este hito lo resuelve la evidencia de GMAT-Tutor, no una casilla")
            c.execute("UPDATE milestone SET status=?, done_at=?, done_source=? WHERE id=?",
                      (st, now_iso() if st == "hecho" else None, "manual" if st == "hecho" else None, p["mid"]))
        if "user_notes" in body:
            c.execute("UPDATE milestone SET user_notes=? WHERE id=?", (body.get("user_notes"), p["mid"]))
        return row(c.execute("SELECT * FROM milestone WHERE id=?", (p["mid"],)))

    # ---------------- compuerta
    @router.route("GET", "/api/gate")
    def api_gate(c, p, q, body):
        plan, today = _plan(c)
        return plan["gate"]

    @router.route("PUT", "/api/gate/umbral")
    def api_gate_umbral(c, p, q, body):
        u = body.get("umbral")
        if u is None:
            E.set_gate_threshold(c, None, body.get("note"))
            return E.get_gate(c)
        try:
            u = int(u)
        except (TypeError, ValueError):
            raise ApiError(400, "umbral debe ser entero")
        # regla: no se fija sin diagnóstico
        _, evidence = gmat.status(c, _today(c), do_sync=False)
        if not (evidence.get("gmat_diagnostico_hecho") or {}).get("done") and not body.get("force"):
            raise ApiError(409, "el umbral no se puede fijar sin el diagnóstico (Examen de Práctica Oficial 1). Usa force=true solo si el diagnóstico está registrado fuera de GMAT-Tutor.")
        return E.set_gate_threshold(c, u, body.get("note"))

    @router.route("POST", "/api/gate/resolve")
    def api_gate_resolve(c, p, q, body):
        r = body.get("result")
        if r not in ("go", "no-go"):
            raise ApiError(400, "result debe ser 'go' o 'no-go'")
        g = E.resolve_gate(c, r, body.get("note"))
        plan, today = _plan(c)
        return {"gate": g, "via": plan["via"], "anchor": plan["anchor"]}

    @router.route("POST", "/api/gate/reopen")
    def api_gate_reopen(c, p, q, body):
        g = E.reopen_gate(c)
        plan, today = _plan(c)
        return {"gate": g, "via": plan["via"], "anchor": plan["anchor"]}

    # ---------------- horas
    @router.route("GET", "/api/hours")
    def api_hours(c, p, q, body):
        plan, today = _plan(c)
        return plan["hours"]

    @router.route("POST", "/api/hours/replan")
    def api_hours_replan(c, p, q, body):
        try:
            E.log_replan(c, float(body.get("hours", 0)), body.get("note"), body.get("date"))
        except ValueError as e:
            raise ApiError(400, str(e))
        return E.hours_budget(c, _today(c))

    @router.route("GET", "/api/evidence")
    def api_evidence(c, p, q, body):
        st, ev = gmat.status(c, _today(c))
        return st
