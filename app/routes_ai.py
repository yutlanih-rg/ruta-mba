"""Estado y ajustes de IA. Nunca expone ni recibe la clave (vive en anthropic-key.txt)."""
from db import get_setting, set_setting
import ai


def register(router, ApiError):

    @router.route("GET", "/api/ai/status")
    def api_ai_status(c, p, q, body):
        return ai.status(c)

    @router.route("PUT", "/api/ai/settings")
    def api_ai_settings(c, p, q, body):
        if "model" in body and body["model"]:
            set_setting(c, "ai_model", str(body["model"]))
        if "budget_usd_month" in body:
            try:
                set_setting(c, "ai_budget_usd_month", str(float(body["budget_usd_month"])))
            except (TypeError, ValueError):
                raise ApiError(400, "presupuesto inválido")
        return ai.status(c)

    @router.route("POST", "/api/ai/ping")
    def api_ai_ping(c, p, q, body):
        try:
            r = ai.ask(c, "Responde en una sola palabra, en español.", "¿Estás ahí?", purpose="ping", max_tokens=50, effort="low")
        except ai.AIError as e:
            raise ApiError(e.status, str(e))
        return r
