"""Servidor local de Ruta MBA. Solo biblioteca estándar. Escucha únicamente en 127.0.0.1.

    python app/server.py            -> http://127.0.0.1:8120
    python app/server.py --port N

Patrón de 16.-GMAT-Tutor/app/server.py: ThreadingHTTPServer + Router regex, una sola
conexión SQLite bajo `_db_lock`, cada petición /api/ corre en su propia transacción.
Las rutas de cada vista viven en routes_*.py y se registran con `router.route(...)`.
"""
import os
import sys
import re
import json
import mimetypes
import traceback
import inspect
import urllib.parse
import datetime as dt
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db as DB
from db import connect, init_db, rows, row, j, uj, get_setting, set_setting, now_iso, _db_lock  # noqa

WEB = os.path.join(DB.APP_DIR, "web")
HOST = "127.0.0.1"
PORT = 8120
APP_KEY = "ruta-mba"
APP_NAME = "Ruta MBA"


class ApiError(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status = status
        self.msg = msg


class Router:
    def __init__(self):
        self.routes = []  # (method, regex, fn)

    def add(self, method, pattern, fn):
        rx = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", pattern) + "$")
        self.routes.append((method, rx, fn))

    def route(self, method, pattern):
        def deco(fn):
            self.add(method, pattern, fn)
            return fn
        return deco

    def match(self, method, path):
        for m, rx, fn in self.routes:
            if m == method:
                mm = rx.match(path)
                if mm:
                    return fn, mm.groupdict()
        return None, None


router = Router()
_con = None


def con():
    return _con


# ------------------------------------------------------------------ helpers
def public_settings(c):
    s = {r["key"]: r["value"] for r in c.execute("SELECT key,value FROM setting")}
    # Nunca exponer claves; hoy no hay ninguna en la base por diseño, pero la regla queda.
    for k in list(s):
        if "key" in k.lower() and k != "app_key":
            s.pop(k, None)
    return s


def today(c=None):
    """Fecha de hoy. `today_override` en setting permite probar el motor en otra fecha."""
    if c is not None:
        ov = get_setting(c, "today_override", "")
        if ov:
            try:
                return dt.date.fromisoformat(ov)
            except ValueError:
                pass
    return dt.date.today()


# ------------------------------------------------------------------ rutas base
@router.route("GET", "/api/bootstrap")
def api_bootstrap(c, p, q, body):
    """Responde aunque la base esté vacía: es lo que run.bat espera para abrir el navegador."""
    tracks = rows(c.execute("SELECT * FROM track ORDER BY id"))
    active = next((t for t in tracks if t["active"]), None)
    gate = row(c.execute("SELECT * FROM gate WHERE id='go-nogo-nov-2026'"))
    t = today(c)
    return {
        "app": APP_KEY,
        "name": APP_NAME,
        "version": DB.SCHEMA_VERSION,
        "today": t.isoformat(),
        "settings": public_settings(c),
        "tracks": tracks,
        "active_track": active["id"] if active else None,
        "gate": gate,
        "days_to_gate": (dt.date.fromisoformat(gate["fecha_resolucion"]) - t).days if gate else None,
        "counts": DB.counts(c),
    }


@router.route("GET", "/api/health")
def api_health(c, p, q, body):
    return {"ok": True, "app": APP_KEY, "db": DB.DB_PATH, "integrity": DB.integrity_check(c)}


@router.route("GET", "/api/settings")
def api_settings_get(c, p, q, body):
    return public_settings(c)


@router.route("PUT", "/api/settings")
def api_settings_put(c, p, q, body):
    if not isinstance(body, dict):
        raise ApiError(400, "se espera un objeto")
    for k, v in body.items():
        if "key" in k.lower() and k != "app_key":
            raise ApiError(400, "las claves no se guardan en la base")
        set_setting(c, k, v)
    return public_settings(c)


# ------------------------------------------------------------------ módulos de rutas
def _load_route_modules():
    """Importa routes_*.py si existen. Cada módulo registra sus rutas al importarse."""
    for name in ("routes_hoy", "routes_escuelas", "routes_calendario", "routes_aplicaciones",
                 "routes_ingest", "routes_export", "routes_patrocinio", "routes_finanzas",
                 "routes_historias", "routes_ensayos", "routes_entrevista", "routes_ai", "routes_sitios",
                 "routes_frescura"):
        try:
            mod = __import__(name)
        except ImportError as e:
            if getattr(e, "name", None) != name:
                raise
            continue
        if hasattr(mod, "register"):
            mod.register(router, ApiError)


_HDR_CACHE = {}


def _wants_headers(fn):
    if fn not in _HDR_CACHE:
        try:
            _HDR_CACHE[fn] = "headers" in inspect.signature(fn).parameters
        except (TypeError, ValueError):
            _HDR_CACHE[fn] = False
    return _HDR_CACHE[fn]


# ------------------------------------------------------------------ handler
class Handler(BaseHTTPRequestHandler):
    server_version = "RutaMBA/1.0"

    def log_message(self, fmt, *args):
        # Con pythonw no hay consola y sys.stderr es None: escribir ahí tiraría la petición.
        if os.environ.get("RUTA_QUIET") or not sys.stderr:
            return
        try:
            sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))
        except Exception:
            pass

    def _send(self, status, ctype, data, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, obj, extra=None):
        self._send(status, "application/json; charset=utf-8",
                   json.dumps(obj, ensure_ascii=False).encode("utf-8"), extra)

    def _cors(self):
        """Cabeceras CORS solo para /api/ingest/* y solo para orígenes locales (ver routes_ingest)."""
        origin = self.headers.get("Origin")
        if not origin or not self.path.startswith("/api/ingest/"):
            return {}
        try:
            import routes_ingest
            ok = routes_ingest.origin_allowed(origin)
        except ImportError:
            ok = False
        if not ok:
            return {}
        return {"Access-Control-Allow-Origin": origin, "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type", "Access-Control-Max-Age": "600", "Vary": "Origin"}

    def do_OPTIONS(self):
        cors = self._cors()
        if not cors:
            return self._send(403, "text/plain", b"origen no permitido")
        self.send_response(204)
        for k, v in cors.items():
            self.send_header(k, v)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _handle(self, method):
        u = urllib.parse.urlsplit(self.path)
        path = u.path
        q = {k: v[-1] for k, v in urllib.parse.parse_qs(u.query).items()}
        if path.startswith("/api/"):
            body = {}
            ln = int(self.headers.get("Content-Length") or 0)
            if ln:
                raw = self.rfile.read(ln)
                try:
                    body = json.loads(raw.decode("utf-8")) if raw else {}
                except Exception:
                    return self._json(400, {"error": "JSON inválido"})
            fn, params = router.match(method, path)
            if not fn:
                return self._json(404, {"error": "ruta no existe: %s %s" % (method, path)})
            try:
                with _db_lock:
                    c = con()
                    c.execute("BEGIN")
                    try:
                        if _wants_headers(fn):
                            res = fn(c, params, q, body, headers={k: v for k, v in self.headers.items()})
                        else:
                            res = fn(c, params, q, body)
                        c.execute("COMMIT")
                    except Exception:
                        c.execute("ROLLBACK")
                        raise
            except ApiError as e:
                return self._json(e.status, {"error": e.msg}, self._cors())
            except Exception as e:
                traceback.print_exc()
                return self._json(500, {"error": "%s: %s" % (type(e).__name__, e)}, self._cors())
            if isinstance(res, tuple):
                ctype, data, fname = res
                return self._send(200, ctype, data,
                                  {"Content-Disposition": 'attachment; filename="%s"' % fname})
            return self._json(200, res, self._cors())
        # estático
        if method != "GET":
            return self._json(405, {"error": "método"})
        if path == "/" or not path.startswith("/static/"):
            fp = os.path.join(WEB, "index.html")
        else:
            rel = os.path.normpath(path[len("/static/"):]).replace("\\", "/")
            if rel.startswith("..") or rel.startswith("/"):
                return self._send(404, "text/plain", b"no")
            fp = os.path.join(WEB, "static", rel)
        if not os.path.isfile(fp):
            return self._send(404, "text/plain", b"not found")
        ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
        if fp.endswith(".js"):
            ctype = "text/javascript"
        if ctype.startswith("text/") or ctype in ("application/json", "image/svg+xml", "text/javascript"):
            ctype += "; charset=utf-8"
        with open(fp, "rb") as f:
            self._send(200, ctype, f.read())

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_DELETE(self):
        self._handle("DELETE")


def boot(db_path=None, do_seed=True):
    global _con
    _con = connect(db_path)
    init_db(_con)
    if do_seed:
        try:
            import seed
            seed.seed_all(_con)
        except ImportError:
            pass  # seed.py llega en B9; hasta entonces la base arranca vacía
    _load_route_modules()
    return _con


def main():
    port = PORT
    args = sys.argv[1:]
    if "--port" in args:
        port = int(args[args.index("--port") + 1])
    boot()
    httpd = ThreadingHTTPServer((HOST, port), Handler)
    if sys.stdout:  # sin consola (pythonw) no hay dónde imprimir
        print("%s -> http://%s:%d   (Ctrl+C para detener)" % (APP_NAME, HOST, port))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
