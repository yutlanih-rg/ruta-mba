"""Vista Aplicaciones: estado por escuela (ensayos, recomendadores, entrevista, documentos)."""
from db import rows, row, now_iso, uj
import engine as E

STATUSES = ("considerando", "aplicando", "enviada", "entrevista", "admitido", "rechazado", "descartada")
FIELDS = ("status", "priority", "essays_status", "recs_status", "interview_status", "docs_status", "notes", "round_id")


def register(router, ApiError):

    def _pub(c, a):
        s = row(c.execute("SELECT id,name,short_name,region,duration_months FROM school WHERE id=?", (a["school_id"],)))
        r = row(c.execute("SELECT * FROM round WHERE id=?", (a["round_id"],))) if a.get("round_id") else None
        a = dict(a)
        a["school"] = s
        a["round"] = r and {"id": r["id"], "label": r["label"], "round": r["round_key"], "intake": r["intake"],
                            "deadline": r["deadline_date"], "time": r["deadline_time"], "tz": r["deadline_tz"],
                            "source": r["deadline_source"], "basis": r["deadline_basis"]}
        essays = uj((row(c.execute("SELECT value FROM setting WHERE key='essays_json'")) or {"value": "[]"})["value"], [])
        a["essays"] = [e for e in essays if e.get("school_id") == a["school_id"]]
        a["docs"] = rows(c.execute("SELECT * FROM document WHERE school_id=? ORDER BY id", (a["school_id"],)))
        return a

    @router.route("GET", "/api/applications")
    def api_apps(c, p, q, body):
        apps = rows(c.execute("SELECT * FROM application ORDER BY COALESCE(priority,99), school_id"))
        track = E.active_track(c)
        targets = {r["school_id"]: r for r in E.target_rounds(c, track, only_captured=False)}
        out = []
        for a in apps:
            pa = _pub(c, a)
            t = targets.get(a["school_id"])
            pa["target_round"] = t and {"id": t["id"], "label": t["label"], "deadline": t["deadline_date"], "source": t["deadline_source"]}
            out.append(pa)
        available = rows(c.execute("SELECT id, short_name, name, region, duration_months FROM school WHERE id NOT IN (SELECT school_id FROM application) ORDER BY region, name"))
        docs_general = rows(c.execute("SELECT * FROM document WHERE school_id IS NULL ORDER BY id"))
        import routes_hoy
        return {"today": routes_hoy._today(c).isoformat(), "applications": out, "available_schools": available, "documents": docs_general, "statuses": list(STATUSES)}

    @router.route("POST", "/api/applications")
    def api_app_add(c, p, q, body):
        sid = body.get("school_id")
        s = row(c.execute("SELECT id FROM school WHERE id=?", (sid,)))
        if not s:
            raise ApiError(404, "escuela no existe")
        if row(c.execute("SELECT id FROM application WHERE school_id=?", (sid,))):
            raise ApiError(409, "ya existe una aplicación para esa escuela")
        track = E.active_track(c)
        t = next((r for r in E.target_rounds(c, track, only_captured=False) if r["school_id"] == sid), None)
        st = body.get("status", "aplicando")
        if st not in STATUSES:
            raise ApiError(400, "status inválido")
        c.execute("INSERT INTO application(school_id,round_id,status,priority,notes) VALUES(?,?,?,?,?)",
                  (sid, t and t["id"], st, body.get("priority"), body.get("notes")))
        return _pub(c, row(c.execute("SELECT * FROM application WHERE school_id=?", (sid,))))

    @router.route("PUT", "/api/applications/{aid}")
    def api_app_put(c, p, q, body):
        a = row(c.execute("SELECT * FROM application WHERE id=?", (p["aid"],)))
        if not a:
            raise ApiError(404, "aplicación no existe")
        if "status" in body and body["status"] not in STATUSES:
            raise ApiError(400, "status inválido")
        if "round_id" in body and body["round_id"]:
            r = row(c.execute("SELECT school_id FROM round WHERE id=?", (body["round_id"],)))
            if not r or r["school_id"] != a["school_id"]:
                raise ApiError(400, "la ronda no pertenece a esa escuela")
        sets, vals = [], []
        for f in FIELDS:
            if f in body:
                sets.append("%s=?" % f)
                vals.append(body[f])
        if sets:
            sets.append("updated_at=?")
            vals.append(now_iso())
            vals.append(p["aid"])
            c.execute("UPDATE application SET %s WHERE id=?" % ", ".join(sets), vals)
        return _pub(c, row(c.execute("SELECT * FROM application WHERE id=?", (p["aid"],))))

    @router.route("DELETE", "/api/applications/{aid}")
    def api_app_del(c, p, q, body):
        c.execute("DELETE FROM application WHERE id=?", (p["aid"],))
        return {"ok": True}

    # ---------------- documentos
    @router.route("POST", "/api/documents")
    def api_doc_add(c, p, q, body):
        name = (body.get("name") or "").strip()
        if not name:
            raise ApiError(400, "el documento necesita nombre")
        c.execute("INSERT INTO document(name,kind,status,required_by,location,school_id,notes) VALUES(?,?,?,?,?,?,?)",
                  (name, body.get("kind"), body.get("status", "pendiente"), body.get("required_by"), body.get("location"),
                   body.get("school_id"), body.get("notes")))
        return row(c.execute("SELECT * FROM document WHERE id=last_insert_rowid()"))

    @router.route("PUT", "/api/documents/{did}")
    def api_doc_put(c, p, q, body):
        d = row(c.execute("SELECT * FROM document WHERE id=?", (p["did"],)))
        if not d:
            raise ApiError(404, "documento no existe")
        st = body.get("status", d["status"])
        c.execute("UPDATE document SET name=?, kind=?, status=?, required_by=?, obtained_at=?, location=?, notes=? WHERE id=?",
                  (body.get("name", d["name"]), body.get("kind", d["kind"]), st, body.get("required_by", d["required_by"]),
                   (now_iso()[:10] if st == "obtenido" else d["obtained_at"]), body.get("location", d["location"]),
                   body.get("notes", d["notes"]), p["did"]))
        return row(c.execute("SELECT * FROM document WHERE id=?", (p["did"],)))

    @router.route("DELETE", "/api/documents/{did}")
    def api_doc_del(c, p, q, body):
        c.execute("DELETE FROM document WHERE id=?", (p["did"],))
        return {"ok": True}
