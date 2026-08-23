"""Vista Escuelas: comparador. Todo sale de school/round sembrados desde content/schools.json."""
from db import rows, row, uj
import engine as E


def register(router, ApiError):

    @router.route("GET", "/api/schools")
    def api_schools(c, p, q, body):
        track = E.active_track(c)
        targets = {r["school_id"]: r for r in E.target_rounds(c, track, only_captured=False)}
        # también la ronda de la otra vía, para el comparador
        other_id = "via-2028-r1" if track["id"] == "via-2027-r2" else "via-2027-r2"
        other = row(c.execute("SELECT * FROM track WHERE id=?", (other_id,)))
        other_targets = {r["school_id"]: r for r in E.target_rounds(c, other, only_captured=False)} if other else {}
        schools = rows(c.execute("SELECT * FROM school ORDER BY region, duration_months DESC, name"))
        apps = {a["school_id"]: a for a in rows(c.execute("SELECT * FROM application"))}
        out = []
        for s in schools:
            sj = uj(s.get("json"), {}) or {}
            t = targets.get(s["id"])
            o = other_targets.get(s["id"])
            out.append({
                "id": s["id"], "name": s["name"], "short_name": s["short_name"], "country": s["country"],
                "region": s["region"], "city": s["city"], "duration_months": s["duration_months"],
                "duration_note": sj.get("duration_note"),
                "two_years": bool(s["duration_months"] and s["duration_months"] >= 18),
                "tuition": sj.get("tuition"), "living_cost": sj.get("living_cost"),
                "toefl": sj.get("toefl"), "gmat": sj.get("gmat"), "application": sj.get("application"),
                "website": s["website"], "admissions_url": s["admissions_url"], "fit_notes": s["fit_notes"],
                "target_round": t and _round_pub(t),
                "other_round": o and _round_pub(o),
                "rounds": [_round_pub(r) for r in rows(c.execute("SELECT * FROM round WHERE school_id=? ORDER BY deadline_date", (s["id"],)))],
                "app": apps.get(s["id"]),
            })
        return {"track": track, "other_track": other, "schools": out}

    @router.route("GET", "/api/schools/{sid}")
    def api_school(c, p, q, body):
        s = row(c.execute("SELECT * FROM school WHERE id=?", (p["sid"],)))
        if not s:
            raise ApiError(404, "escuela no existe")
        s["json"] = uj(s.get("json"), {})
        s["rounds"] = [_round_pub(r) for r in rows(c.execute("SELECT * FROM round WHERE school_id=? ORDER BY deadline_date", (p["sid"],)))]
        s["app"] = row(c.execute("SELECT * FROM application WHERE school_id=?", (p["sid"],)))
        essays = uj(row(c.execute("SELECT value FROM setting WHERE key='essays_json'"))["value"], []) if row(c.execute("SELECT value FROM setting WHERE key='essays_json'")) else []
        s["essays"] = [e for e in essays if e.get("school_id") == p["sid"]]
        return s

    @router.route("GET", "/api/essays")
    def api_essays(c, p, q, body):
        r = row(c.execute("SELECT value FROM setting WHERE key='essays_json'"))
        essays = uj(r["value"], []) if r else []
        if q.get("school"):
            essays = [e for e in essays if e.get("school_id") == q["school"]]
        return {"essays": essays}


def _round_pub(r):
    rj = uj(r.get("json"), {}) or {}
    return {
        "id": r["id"], "school_id": r["school_id"], "intake": r["intake"], "round": r["round_key"], "label": r["label"], "ord": r["ord"],
        "via": rj.get("via"),
        "deadline": {"date": r["deadline_date"], "time": r["deadline_time"], "tz": r["deadline_tz"],
                     "source": r["deadline_source"], "basis": r["deadline_basis"], "url": r["deadline_url"], "checked_on": r["deadline_checked_on"]},
        "decision": ({"date": r["decision_date"], "source": r["decision_source"], "basis": r["decision_basis"],
                      "url": r["decision_url"], "checked_on": r["decision_checked_on"]} if r["decision_date"] else None),
        "notes": r["notes"],
    }
