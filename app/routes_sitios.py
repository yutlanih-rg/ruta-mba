"""Micrositios por escuela: sirve content/schools/<id>.json + datos de la app (ronda objetivo, aplicación, costo)."""
import os
import json
from db import rows, row, uj
import db as DB
import engine as E

SITES_DIR = os.path.join(DB.CONTENT_DIR, "schools")


def load_site(sid):
    if not sid.replace("-", "").isalnum():
        return None
    p = os.path.join(SITES_DIR, sid + ".json")
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def list_sites():
    out = {}
    if os.path.isdir(SITES_DIR):
        for f in os.listdir(SITES_DIR):
            if f.endswith(".json") and not f.startswith("_"):
                try:
                    with open(os.path.join(SITES_DIR, f), encoding="utf-8") as fh:
                        out[f[:-5]] = json.load(fh)
                except Exception:
                    pass
    return out


def register(router, ApiError):

    @router.route("GET", "/api/sitios")
    def api_sitios(c, p, q, body):
        sites = list_sites()
        track = E.active_track(c)
        targets = {r["school_id"]: r for r in E.target_rounds(c, track, only_captured=False)}
        apps = {a["school_id"]: a for a in rows(c.execute("SELECT school_id, status, priority FROM application"))}
        out = []
        for s in rows(c.execute("SELECT id, name, short_name, city, country, region, duration_months, fit_notes FROM school ORDER BY region, name")):
            site = sites.get(s["id"])
            t = targets.get(s["id"])
            out.append({
                "id": s["id"], "name": s["name"], "short_name": s["short_name"], "city": s["city"], "country": s["country"],
                "region": s["region"], "duration_months": s["duration_months"],
                "has_site": bool(site),
                "tagline": (site or {}).get("hero", {}).get("tagline") if site else None,
                "hero_image": (site or {}).get("hero", {}).get("image") if site else None,
                "fame": ((site or {}).get("fame") or {}).get("is") if site else None,
                "target": t and {"label": t["label"], "deadline": t["deadline_date"], "source": t["deadline_source"], "basis": t["deadline_basis"]},
                "app": apps.get(s["id"]),
                "links": len((site or {}).get("links") or []), "videos": len((site or {}).get("videos") or []), "clubs": len((site or {}).get("clubs") or []),
            })
        return {"schools": out, "via": E.track_via(track)}

    @router.route("GET", "/api/sitios/{sid}")
    def api_sitio(c, p, q, body):
        sid = p["sid"]
        s = row(c.execute("SELECT * FROM school WHERE id=?", (sid,)))
        if not s:
            raise ApiError(404, "escuela no existe")
        site = load_site(sid)
        track = E.active_track(c)
        t = next((r for r in E.target_rounds(c, track, only_captured=False) if r["school_id"] == sid), None)
        app = row(c.execute("SELECT * FROM application WHERE school_id=?", (sid,)))
        sj = uj(s.get("json"), {}) or {}
        essays = uj((row(c.execute("SELECT value FROM setting WHERE key='essays_json'")) or {"value": "[]"})["value"], [])
        stories = rows(c.execute("SELECT id, title, themes, status FROM story ORDER BY status"))
        for st in stories:
            st["themes"] = uj(st["themes"], []) or []
        return {
            "school": {"id": s["id"], "name": s["name"], "short_name": s["short_name"], "city": s["city"], "country": s["country"],
                       "region": s["region"], "duration_months": s["duration_months"], "duration_note": sj.get("duration_note"),
                       "website": s["website"], "admissions_url": s["admissions_url"], "fit_notes": s["fit_notes"],
                       "tuition": sj.get("tuition"), "living_cost": sj.get("living_cost"), "toefl": sj.get("toefl"), "gmat": sj.get("gmat"),
                       "application": sj.get("application"), "rounds": sj.get("rounds", [])},
            "target": t and {"id": t["id"], "label": t["label"], "deadline": t["deadline_date"], "time": t["deadline_time"], "tz": t["deadline_tz"],
                             "source": t["deadline_source"], "basis": t["deadline_basis"]},
            "app": app,
            "essays": [e for e in essays if e.get("school_id") == sid],
            "stories": stories,
            "site": site,
            "via": E.track_via(track),
        }
