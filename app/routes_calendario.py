"""Vista Calendario: línea de tiempo de la vía activa con la restricción activa marcada."""
import datetime as dt
from db import rows, row
import engine as E
import routes_hoy


def register(router, ApiError):

    @router.route("GET", "/api/calendario")
    def api_calendario(c, p, q, body):
        plan, today = routes_hoy._plan(c)
        events = []
        # deadlines de las rondas objetivo de la vía activa
        for ps in plan["per_school"]:
            events.append({
                "kind": "deadline", "date": ps["deadline"], "time": ps["deadline_time"], "tz": ps["deadline_tz"],
                "title": "%s — %s" % (ps["school"], ps["round"]), "school_id": ps["school_id"], "round_id": ps["round_id"],
                "source": ps["deadline_source"], "basis": ps["deadline_basis"], "captured": ps["captured"],
                "days": ps["days_to_deadline"],
            })
        # hitos de la cadena global (contra el ancla)
        for m in plan["chain"]:
            if m["due"]:
                events.append({
                    "kind": "milestone", "date": m["due"], "title": m["title"], "id": m["id"], "frente": m["frente"],
                    "source": m["source"], "basis": m["basis"], "critical": m["critical"], "done": m["done"],
                    "skipped": m["skipped"], "overdue": m["overdue"], "days": m["days_left"],
                    "anchor_title": m["anchor_title"], "evidence_key": m["evidence_key"],
                    "is_active_constraint": bool(plan["active_constraint"] and plan["active_constraint"]["id"] == m["id"]),
                    "description": m["description"], "done_source": m["done_source"], "user_notes": m["user_notes"],
                })
        g = plan["gate"]
        if g:
            events.append({"kind": "gate", "date": g["fecha_resolucion"], "title": "Go / no-go", "source": "oficial",
                           "days": g["days_to_resolution"], "estado": g["estado"], "resultado": g.get("resultado")})
        # evaluación de sponsorship (content/sponsorship.json), si existe
        try:
            import routes_patrocinio
            sp = routes_patrocinio.load_content() or {}
            ev = sp.get("evaluation") or {}
            if ev.get("date"):
                events.append({"kind": "gate", "date": ev["date"], "title": "Evaluación de sponsorship (McKinsey)",
                               "source": ev.get("date_source", "estimado"), "basis": ev.get("date_basis"),
                               "days": (dt.date.fromisoformat(ev["date"]) - today).days, "estado": "patrocinio", "resultado": None})
        except Exception:
            pass
        events.sort(key=lambda e: (e["date"], 0 if e["kind"] == "gate" else 1 if e["kind"] == "milestone" else 2))
        # rango de la línea: desde plan_start hasta el deadline más lejano de la vía
        start = plan["hours"]["plan_start"]
        end = max([e["date"] for e in events] + [today.isoformat()])
        return {
            "today": today.isoformat(), "start": start, "end": end,
            "via": plan["via"], "track": plan["track"],
            "anchor": plan["anchor"], "anchor_mode": plan["anchor_mode"],
            "active_constraint": plan["active_constraint"], "constraint_on_estimate": plan["constraint_on_estimate"],
            "root_blocker": plan["root_blocker"],
            "gate": g,
            "events": events,
            "per_school": [{k: v for k, v in ps.items() if k != "milestones"} | {"active_constraint": ps["active_constraint"]} for ps in plan["per_school"]],
        }

    @router.route("GET", "/api/calendario/escuela/{sid}")
    def api_calendario_escuela(c, p, q, body):
        plan, today = routes_hoy._plan(c)
        ps = next((x for x in plan["per_school"] if x["school_id"] == p["sid"]), None)
        if not ps:
            raise ApiError(404, "la escuela no tiene ronda objetivo en la vía activa")
        return ps
