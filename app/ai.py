"""Cliente mínimo a la Messages API de Claude, solo biblioteca estándar (el proyecto no usa pip).

Clave: `anthropic-key.txt` junto a `app/web/index.html` (patrón de 17.-Writting-practice), en .gitignore,
leída a memoria en cada llamada. NUNCA en la base de datos. También acepta ANTHROPIC_API_KEY en el entorno.
Presupuesto mensual en setting `ai_budget_usd_month`; cada llamada se registra en `ai_call` (sin clave).
Degradación honesta: sin clave → `available=False` y la UI lo dice; nunca se inventa una respuesta.

Modelo por defecto: claude-opus-5 (setting `ai_model`); thinking adaptativo (es el default del modelo);
`output_config.effort` configurable; fallbacks de rechazo activados por defecto (beta server-side-fallback).
"""
import os
import sys
import json
import time
import urllib.request
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db as DB
from db import row, get_setting, set_setting, now_iso, _db_lock

KEY_FILE = os.path.join(DB.APP_DIR, "web", "anthropic-key.txt")
API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"
DEFAULT_MODEL = "claude-opus-5"
# precio USD por millón de tokens (tabla cacheada 2026-06-24 en la skill claude-api)
PRICES = {
    "claude-opus-5": (5.00, 25.00), "claude-opus-4-8": (5.00, 25.00), "claude-opus-4-7": (5.00, 25.00), "claude-opus-4-6": (5.00, 25.00),
    "claude-sonnet-5": (3.00, 15.00), "claude-sonnet-4-6": (3.00, 15.00), "claude-haiku-4-5": (1.00, 5.00),
    "claude-fable-5": (10.00, 50.00),
}


def resolve_key():
    """(key, source) — source ∈ 'env' | 'file' | ''."""
    k = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if k:
        return k, "env"
    # 1) la propia app; 2) respaldo: la misma clave que ya usan TOEFL Lab / Sentence Lab (mismo patrón de archivo)
    candidates = [(KEY_FILE, "file")]
    for sib in ("14.-TOEFL", "17.-Writting-practice"):
        candidates.append((os.path.join(os.path.dirname(DB.ROOT), sib, "anthropic-key.txt"), "file:" + sib))
    for path, src in candidates:
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as f:
                    lines = [ln.strip() for ln in f.read().splitlines() if ln.strip() and not ln.strip().startswith("#")]
                if lines:
                    return lines[0], src
            except Exception:
                pass
    return "", ""


def usage(con):
    mp = time.strftime("%Y-%m")
    r = row(con.execute("SELECT COALESCE(SUM(cost_usd),0) cost, COUNT(*) n, COALESCE(SUM(input_tokens),0) it, COALESCE(SUM(output_tokens),0) ot FROM ai_call WHERE substr(at,1,7)=? AND ok=1", (mp,)))
    budget = float(get_setting(con, "ai_budget_usd_month", "5") or 5)
    return {"month": mp, "cost_usd": round(r["cost"], 4), "calls": r["n"], "input_tokens": r["it"], "output_tokens": r["ot"],
            "budget_usd": budget, "remaining_usd": round(max(0.0, budget - r["cost"]), 4), "blocked": r["cost"] >= budget}


def status(con):
    key, src = resolve_key()
    return {"available": bool(key), "key_source": src, "key_file": KEY_FILE,
            "model": get_setting(con, "ai_model", DEFAULT_MODEL) or DEFAULT_MODEL, "usage": usage(con)}


def cost(model, it, ot):
    p = PRICES.get(model, (5.0, 25.0))
    return round(it / 1e6 * p[0] + ot / 1e6 * p[1], 6)


class AIError(Exception):
    def __init__(self, msg, status=502):
        super().__init__(msg)
        self.status = status


def ask(con, system, user, purpose="general", max_tokens=4000, effort="medium", model=None, json_schema=None, timeout=180):
    """Una llamada, una respuesta (texto o JSON si json_schema). Registra uso y costo. Lanza AIError."""
    key, src = resolve_key()
    if not key:
        raise AIError("Sin clave de API. Crea app/web/anthropic-key.txt con la clave (una línea) o exporta ANTHROPIC_API_KEY.", 409)
    u = usage(con)
    if u["blocked"]:
        raise AIError("Presupuesto mensual de IA agotado (%.2f de %.2f USD). Súbelo en ajustes si quieres seguir." % (u["cost_usd"], u["budget_usd"]), 402)
    model = model or get_setting(con, "ai_model", DEFAULT_MODEL) or DEFAULT_MODEL
    body = {
        "model": model, "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user}],
        "output_config": {"effort": effort},
    }
    if json_schema:
        body["output_config"]["format"] = {"type": "json_schema", "schema": json_schema}
    headers = {"Content-Type": "application/json", "x-api-key": key, "anthropic-version": API_VERSION}
    if model.startswith("claude-opus-5") or model.startswith("claude-fable-5"):
        headers["anthropic-beta"] = "server-side-fallback-2026-07-01"
        body["fallbacks"] = "default"
    req = urllib.request.Request(API_URL, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8"))
            msg = (err.get("error") or {}).get("message") or str(err)
        except Exception:
            msg = str(e)
        _log(con, purpose, model, 0, 0, 0.0, 0)
        raise AIError("API %s: %s" % (e.code, msg), 502)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        _log(con, purpose, model, 0, 0, 0.0, 0)
        raise AIError("Sin conexión con la API: %s" % e, 503)
    us = data.get("usage") or {}
    it, ot = int(us.get("input_tokens") or 0), int(us.get("output_tokens") or 0)
    c = cost(data.get("model") or model, it, ot)
    _log(con, purpose, data.get("model") or model, it, ot, c, 1)
    if data.get("stop_reason") == "refusal":
        det = data.get("stop_details") or {}
        raise AIError("El modelo rechazó la petición (%s)." % (det.get("category") or "refusal"), 422)
    text = "".join(b.get("text", "") for b in (data.get("content") or []) if b.get("type") == "text")
    out = {"text": text, "model": data.get("model") or model, "input_tokens": it, "output_tokens": ot, "cost_usd": c,
           "seconds": round(time.time() - t0, 1), "stop_reason": data.get("stop_reason")}
    if json_schema:
        try:
            out["json"] = json.loads(text)
        except Exception:
            out["json"] = None
    return out


def _log(con, purpose, model, it, ot, c, ok):
    with _db_lock:
        con.execute("INSERT INTO ai_call(purpose,model,input_tokens,output_tokens,cost_usd,ok) VALUES(?,?,?,?,?,?)",
                    (purpose, model, it, ot, c, ok))


if __name__ == "__main__":
    con = DB.init()
    st = status(con)
    print("clave:", "sí (%s)" % st["key_source"] if st["available"] else "no", "| modelo:", st["model"], "| uso:", st["usage"])
    if st["available"] and "--ping" in sys.argv:
        r = ask(con, "Responde en una palabra.", "¿Estás ahí?", purpose="ping", max_tokens=50, effort="low")
        print(r)
