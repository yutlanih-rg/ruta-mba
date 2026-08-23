"""GET /api/frescura — qué del contenido está por confirmarse.

No es un panel de salud bonito: es la lista de lo que la app todavía no sabe con fuente. Se lee de
`content/` en cada llamada (barato: son ~1 MB de JSON) para que refleje el archivo, no la base.
"""
import frescura


def register(router, ApiError):

    @router.route("GET", "/api/frescura")
    def api_frescura(c, p, q, body):
        try:
            dias = int((q.get("dias") or [frescura.DIAS_VIEJO])[0])
        except ValueError:
            raise ApiError(400, "dias debe ser entero")
        if dias < 1 or dias > 3650:
            raise ApiError(400, "dias fuera de rango")
        try:
            return frescura.report(dias=dias)
        except FileNotFoundError as e:
            raise ApiError(500, "no se pudo leer content/: %s" % e)
