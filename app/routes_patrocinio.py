"""Vista Patrocinio: evaluación de octubre, masa crítica de socios, contactos, preguntas abiertas."""
import os
import json
import datetime as dt
from db import rows, row, j, uj, now_iso, get_setting, set_setting
import db as DB

ROLES = ("socio", "ap", "manager", "colega-mba", "cliente", "externo")
SPONSOR_STATUSES = ("sin contactar", "contactado", "a favor", "neutral", "en contra", "no aplica")
FIELDS = ("name", "role", "level", "org", "project", "relationship", "sponsor_status", "recommender",
          "last_touch", "next_step", "next_step_date", "notes")


def load_content():
    p = os.path.join(DB.CONTENT_DIR, "sponsorship.json")
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _today(c):
    ov = get_setting(c, "today_override", "")
    try:
        return dt.date.fromisoformat(ov) if ov else dt.date.today()
    except ValueError:
        return dt.date.today()


def summary(c):
    content = load_content() or {}
    today = _today(c)
    contacts = rows(c.execute("SELECT * FROM contact ORDER BY CASE role WHEN 'socio' THEN 0 WHEN 'ap' THEN 1 WHEN 'manager' THEN 2 WHEN 'colega-mba' THEN 3 WHEN 'cliente' THEN 4 ELSE 5 END, name"))
    ev = content.get("evaluation") or {}
    ev_date = ev.get("date")
    days = (dt.date.fromisoformat(ev_date) - today).days if ev_date else None
    tgt = get_setting(c, "sponsorship_target", "")
    target = int(tgt) if tgt and tgt.isdigit() else None
    partners = [x for x in contacts if x["role"] in ("socio", "ap")]
    favor = [x for x in partners if x["sponsor_status"] == "a favor"]
    contacted = [x for x in partners if x["sponsor_status"] in ("contactado", "a favor", "neutral", "en contra")]
    qstate = uj(get_setting(c, "sponsorship_questions_json", "{}"), {}) or {}
    groups = []
    for g in (content.get("critical_mass") or {}).get("groups", []):
        members = [x for x in contacts if x["role"] in g["roles"]]
        groups.append(dict(g, count=len(members), favor=len([m for m in members if m["sponsor_status"] == "a favor"]),
                           recommenders=len([m for m in members if m["recommender"]])))
    return {
        "today": today.isoformat(),
        "firm": content.get("firm"),
        "evaluation": dict(ev, days=days),
        "mechanics": content.get("mechanics", []),
        "talking_points": content.get("talking_points", []),
        "critical_mass": {"text": (content.get("critical_mass") or {}).get("text"), "target": target,
                          "partners": len(partners), "contacted": len(contacted), "favor": len(favor),
                          "target_note": (content.get("critical_mass") or {}).get("target_note")},
        "groups": groups,
        "open_questions": [dict(q, state=qstate.get(q["id"], {})) for q in content.get("open_questions", [])],
        "contacts": contacts,
        "roles": list(ROLES), "statuses": list(SPONSOR_STATUSES),
        "next_steps": sorted([x for x in contacts if x["next_step"]], key=lambda x: (x["next_step_date"] or "9999")),
    }


def register(router, ApiError):

    @router.route("GET", "/api/patrocinio")
    def api_patrocinio(c, p, q, body):
        return summary(c)

    @router.route("PUT", "/api/patrocinio/target")
    def api_target(c, p, q, body):
        t = body.get("target")
        set_setting(c, "sponsorship_target", "" if t in (None, "") else str(int(t)))
        return summary(c)["critical_mass"]

    @router.route("PUT", "/api/patrocinio/question/{qid}")
    def api_question(c, p, q, body):
        st = uj(get_setting(c, "sponsorship_questions_json", "{}"), {}) or {}
        cur = st.get(p["qid"], {})
        if "answer" in body:
            cur["answer"] = body["answer"]
        if "resolved" in body:
            cur["resolved"] = bool(body["resolved"])
            cur["resolved_at"] = now_iso() if body["resolved"] else None
        st[p["qid"]] = cur
        set_setting(c, "sponsorship_questions_json", j(st))
        return {"id": p["qid"], "state": cur}

    @router.route("POST", "/api/contacts")
    def api_contact_add(c, p, q, body):
        name = (body.get("name") or "").strip()
        if not name:
            raise ApiError(400, "el contacto necesita nombre")
        role = body.get("role") or "externo"
        if role not in ROLES:
            raise ApiError(400, "rol inválido")
        st = body.get("sponsor_status") or "sin contactar"
        if st not in SPONSOR_STATUSES:
            raise ApiError(400, "estado inválido")
        c.execute("""INSERT INTO contact(name,role,level,org,project,relationship,sponsor_status,recommender,last_touch,next_step,next_step_date,notes)
                     VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (name, role, body.get("level"), body.get("org") or "McKinsey", body.get("project"), body.get("relationship"), st,
                   1 if body.get("recommender") else 0, body.get("last_touch"), body.get("next_step"), body.get("next_step_date"), body.get("notes")))
        return row(c.execute("SELECT * FROM contact WHERE id=last_insert_rowid()"))

    @router.route("PUT", "/api/contacts/{cid}")
    def api_contact_put(c, p, q, body):
        x = row(c.execute("SELECT * FROM contact WHERE id=?", (p["cid"],)))
        if not x:
            raise ApiError(404, "contacto no existe")
        if "role" in body and body["role"] not in ROLES:
            raise ApiError(400, "rol inválido")
        if "sponsor_status" in body and body["sponsor_status"] not in SPONSOR_STATUSES:
            raise ApiError(400, "estado inválido")
        sets, vals = [], []
        for f in FIELDS:
            if f in body:
                sets.append("%s=?" % f)
                vals.append(1 if (f == "recommender" and body[f]) else (0 if f == "recommender" else body[f]))
        if sets:
            sets.append("updated_at=?"); vals.append(now_iso()); vals.append(p["cid"])
            c.execute("UPDATE contact SET %s WHERE id=?" % ", ".join(sets), vals)
        return row(c.execute("SELECT * FROM contact WHERE id=?", (p["cid"],)))

    @router.route("DELETE", "/api/contacts/{cid}")
    def api_contact_del(c, p, q, body):
        c.execute("DELETE FROM contact WHERE id=?", (p["cid"],))
        return {"ok": True}
