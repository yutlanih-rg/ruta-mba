"""POST /api/ingest/{app}: recibe blobs de localStorage de las apps hermanas (tools/hub-sync.js).
CORS restringido: solo orígenes locales (127.0.0.1 / localhost en cualquier puerto) o 'null' (archivo local).
El servidor solo escucha en 127.0.0.1, así que nada remoto llega aquí; el filtro es cinturón y tirantes.
"""
import re
from db import rows, row
from adapters import inbox

ALLOWED_ORIGIN = re.compile(r"^(https?://(127\.0\.0\.1|localhost)(:\d+)?|null)$")


def origin_allowed(origin):
    if origin is None:
        return True          # misma-origen (la propia UI) no manda Origin
    return bool(ALLOWED_ORIGIN.match(origin))


def register(router, ApiError):

    @router.route("POST", "/api/ingest/{app}")
    def api_ingest(c, p, q, body, headers=None):
        origin = (headers or {}).get("Origin")
        if not origin_allowed(origin):
            raise ApiError(403, "origen no permitido: %s" % origin)
        app = p["app"]
        data = body.get("data") if isinstance(body, dict) else None
        if not isinstance(data, dict):
            raise ApiError(400, "se espera {data: {localStorageKey: valor}}")
        return inbox.ingest(c, app, data, origin)

    @router.route("GET", "/api/ingest/status")
    def api_ingest_status(c, p, q, body, headers=None):
        return {"apps": inbox.status(c)}
