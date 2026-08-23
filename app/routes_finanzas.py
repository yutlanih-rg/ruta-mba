"""Vista Finanzas: costo total por escuela (tuition + vida) en MXN con tipo de cambio capturado a mano,
fuentes de financiamiento (content/financing.json + finance_item del usuario), brecha. Sin cifras del día a día."""
import os
import json
import math
from db import rows, row, j, uj, now_iso, get_setting, set_setting
import db as DB

KINDS = ("ahorro", "patrocinio", "beca", "credito", "banca", "familia", "otro")
STATUSES = ("posible", "solicitado", "aprobado", "descartado", "disponible")
FX_KEYS = {"USD": "fx_usd_mxn", "EUR": "fx_eur_mxn", "GBP": "fx_gbp_mxn", "CHF": "fx_chf_mxn"}


def load_content():
    p = os.path.join(DB.CONTENT_DIR, "financing.json")
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def fx(c):
    out = {"MXN": 1.0}
    for cur, k in FX_KEYS.items():
        v = get_setting(c, k, "")
        try:
            out[cur] = float(v) if v else None
        except ValueError:
            out[cur] = None
    return out


def to_mxn(amount, cur, rates):
    if amount is None:
        return None
    r = rates.get(cur or "MXN")
    return round(amount * r) if r else None


def school_costs(c, rates):
    """Costo total del programa por escuela: tuition + vida, en moneda original y en MXN.
    period 'year' se multiplica por los años del programa (ceil(meses/12), mín 1); 'total' se toma tal cual."""
    out = []
    for s in rows(c.execute("SELECT * FROM school ORDER BY region, name")):
        sj = uj(s.get("json"), {}) or {}
        months = s["duration_months"] or 12
        years = max(1, math.ceil(months / 12.0))
        tu = sj.get("tuition") or {}
        lc = sj.get("living_cost") or {}
        cur = tu.get("currency") or lc.get("currency")

        def total(block):
            if not block or block.get("amount") is None:
                return None
            if block.get("period") == "year":
                return block["amount"] * years
            return block["amount"]
        t_tot, l_tot = total(tu), total(lc)
        both = (t_tot or 0) + (l_tot or 0) if (t_tot is not None or l_tot is not None) else None
        app = row(c.execute("SELECT status, priority FROM application WHERE school_id=?", (s["id"],)))
        out.append({
            "school_id": s["id"], "school": s["short_name"] or s["name"], "region": s["region"], "duration_months": s["duration_months"], "years": years,
            "currency": cur, "tuition_total": t_tot, "living_total": l_tot, "total": both,
            "tuition_note": tu.get("note"), "living_note": lc.get("note"), "living_pending": lc.get("amount") is None,
            "tuition_mxn": to_mxn(t_tot, cur, rates), "living_mxn": to_mxn(l_tot, cur, rates), "total_mxn": to_mxn(both, cur, rates),
            "captured": bool(app), "app_status": app and app["status"], "priority": app and app["priority"],
        })
    return out


def summary(c):
    content = load_content() or {}
    rates = fx(c)
    costs = school_costs(c, rates)
    items = rows(c.execute("SELECT * FROM finance_item ORDER BY kind, name"))
    for it in items:
        it["amount_mxn"] = to_mxn(it["amount"], it["currency"], rates)
    secured = sum((it["amount_mxn"] or 0) for it in items if it["status"] in ("aprobado", "disponible"))
    possible = sum((it["amount_mxn"] or 0) for it in items if it["status"] in ("posible", "solicitado"))
    # escuela de referencia: la capturada con prioridad 1, si no la más cara capturada, si no la más cara de todas con total
    cap = [x for x in costs if x["captured"] and x["total_mxn"]]
    ref = None
    if cap:
        cap.sort(key=lambda x: ((x["priority"] or 99), -(x["total_mxn"] or 0)))
        ref = cap[0]
    deposits = []
    for d in content.get("deposits", []):
        deposits.append(dict(d, amount_mxn=to_mxn(d["amount"], d["currency"], rates),
                             captured=any(x["school_id"] == d["school_id"] and x["captured"] for x in costs)))
    return {
        "fx": rates, "fx_missing": [k for k, v in rates.items() if v is None],
        "hard_facts": content.get("hard_facts", []),
        "content_sources": content.get("sources", []),
        "deposits": deposits,
        "costs": costs,
        "items": items, "kinds": list(KINDS), "statuses": list(STATUSES),
        "secured_mxn": round(secured), "possible_mxn": round(possible),
        "reference": ref,
        "gap_mxn": (round(ref["total_mxn"] - secured) if ref and ref["total_mxn"] is not None else None),
    }


def register(router, ApiError):

    @router.route("GET", "/api/finanzas")
    def api_fin(c, p, q, body):
        return summary(c)

    @router.route("PUT", "/api/finanzas/fx")
    def api_fx(c, p, q, body):
        for cur, k in FX_KEYS.items():
            if cur in body:
                v = body[cur]
                if v in (None, ""):
                    set_setting(c, k, "")
                else:
                    try:
                        set_setting(c, k, str(float(v)))
                    except (TypeError, ValueError):
                        raise ApiError(400, "tipo de cambio inválido para %s" % cur)
        set_setting(c, "fx_updated_at", now_iso())
        return fx(c)

    @router.route("POST", "/api/finanzas/items")
    def api_item_add(c, p, q, body):
        name = (body.get("name") or "").strip()
        if not name:
            raise ApiError(400, "nombre requerido")
        kind = body.get("kind") or "otro"
        if kind not in KINDS:
            raise ApiError(400, "kind inválido")
        st = body.get("status") or "posible"
        if st not in STATUSES:
            raise ApiError(400, "status inválido")
        c.execute("""INSERT INTO finance_item(kind,name,amount,currency,status,requires_admission,school_id,deadline,source_url,notes)
                     VALUES(?,?,?,?,?,?,?,?,?,?)""",
                  (kind, name, body.get("amount"), body.get("currency") or "MXN", st, 1 if body.get("requires_admission") else 0,
                   body.get("school_id"), body.get("deadline"), body.get("source_url"), body.get("notes")))
        return row(c.execute("SELECT * FROM finance_item WHERE id=last_insert_rowid()"))

    @router.route("PUT", "/api/finanzas/items/{iid}")
    def api_item_put(c, p, q, body):
        it = row(c.execute("SELECT * FROM finance_item WHERE id=?", (p["iid"],)))
        if not it:
            raise ApiError(404, "no existe")
        if "kind" in body and body["kind"] not in KINDS:
            raise ApiError(400, "kind inválido")
        if "status" in body and body["status"] not in STATUSES:
            raise ApiError(400, "status inválido")
        sets, vals = [], []
        for f in ("kind", "name", "amount", "currency", "status", "requires_admission", "school_id", "deadline", "source_url", "notes"):
            if f in body:
                sets.append("%s=?" % f)
                v = body[f]
                if f == "requires_admission":
                    v = 1 if v else 0
                if f == "amount" and v in ("", None):
                    v = None
                vals.append(v)
        if sets:
            sets.append("updated_at=?"); vals.append(now_iso()); vals.append(p["iid"])
            c.execute("UPDATE finance_item SET %s WHERE id=?" % ", ".join(sets), vals)
        return row(c.execute("SELECT * FROM finance_item WHERE id=?", (p["iid"],)))

    @router.route("DELETE", "/api/finanzas/items/{iid}")
    def api_item_del(c, p, q, body):
        c.execute("DELETE FROM finance_item WHERE id=?", (p["iid"],))
        return {"ok": True}
