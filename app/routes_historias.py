"""Banco de historias (SAR): tabla story + extracción de candidatas desde la wiki con IA."""
import json
from db import rows, row, j, uj, now_iso, get_setting
import ai
from adapters import brain

THEMES = ("leadership", "teamwork", "failure", "impact", "curiosity", "initiative", "conflict", "ethics", "analytical", "growth", "community", "why-mba")
FIELDS = ("title", "situation", "action", "result", "learning", "themes", "sources", "year", "status")

EXTRACT_SYSTEM = """Eres un coach de admisiones MBA que lee las notas personales de un candidato (en español) y extrae
HISTORIAS concretas útiles para ensayos y entrevistas. Reglas estrictas:
- Solo historias que el texto respalde. No inventes cifras, nombres ni resultados. Si falta el resultado, escribe "[pendiente]".
- Cada historia en formato SAR: situación (contexto, tu rol, el reto), acción (qué hiciste TÚ, en primera persona), resultado (qué cambió, medible si el texto lo da), aprendizaje (una línea).
- Marca los temas que cubre entre: leadership, teamwork, failure, impact, curiosity, initiative, conflict, ethics, analytical, growth, community, why-mba.
- Las historias de fracaso valen oro: si el texto menciona algo que salió mal, inclúyelo aunque falten detalles.
- Responde en español, en JSON que cumpla el esquema. Máximo 8 historias por página."""

EXTRACT_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "stories": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {
                "title": {"type": "string"}, "situation": {"type": "string"}, "action": {"type": "string"},
                "result": {"type": "string"}, "learning": {"type": "string"},
                "themes": {"type": "array", "items": {"type": "string"}},
                "year": {"type": "string"}, "confidence": {"type": "string", "enum": ["alta", "media", "baja"]},
                "gaps": {"type": "string"}
            },
            "required": ["title", "situation", "action", "result", "learning", "themes", "year", "confidence", "gaps"]
        }}
    },
    "required": ["stories"]
}


def _pub(s):
    s = dict(s)
    s["themes"] = uj(s.get("themes"), []) or []
    s["sources"] = uj(s.get("sources"), []) or []
    return s


def register(router, ApiError):

    @router.route("GET", "/api/historias")
    def api_list(c, p, q, body):
        stories = [_pub(s) for s in rows(c.execute("SELECT * FROM story ORDER BY CASE status WHEN 'lista' THEN 0 WHEN 'borrador' THEN 1 ELSE 2 END, updated_at DESC"))]
        cover = {t: len([s for s in stories if t in s["themes"]]) for t in THEMES}
        return {"stories": stories, "themes": list(THEMES), "coverage": cover,
                "brain": brain.status(c), "ai": ai.status(c),
                "sources": brain.story_sources(c)}

    @router.route("POST", "/api/historias")
    def api_add(c, p, q, body):
        t = (body.get("title") or "").strip()
        if not t:
            raise ApiError(400, "la historia necesita título")
        c.execute("""INSERT INTO story(title,situation,action,result,learning,themes,sources,year,status,origin)
                     VALUES(?,?,?,?,?,?,?,?,?,?)""",
                  (t, body.get("situation"), body.get("action"), body.get("result"), body.get("learning"),
                   j(body.get("themes") or []), j(body.get("sources") or []), body.get("year"), body.get("status") or "candidata", body.get("origin") or "manual"))
        return _pub(row(c.execute("SELECT * FROM story WHERE id=last_insert_rowid()")))

    @router.route("PUT", "/api/historias/{sid}")
    def api_put(c, p, q, body):
        s = row(c.execute("SELECT * FROM story WHERE id=?", (p["sid"],)))
        if not s:
            raise ApiError(404, "no existe")
        if "status" in body and body["status"] not in ("candidata", "borrador", "lista"):
            raise ApiError(400, "status inválido")
        sets, vals = [], []
        for f in FIELDS:
            if f in body:
                v = body[f]
                if f in ("themes", "sources"):
                    v = j(v or [])
                sets.append("%s=?" % f); vals.append(v)
        if sets:
            sets.append("updated_at=?"); vals.append(now_iso()); vals.append(p["sid"])
            c.execute("UPDATE story SET %s WHERE id=?" % ", ".join(sets), vals)
        return _pub(row(c.execute("SELECT * FROM story WHERE id=?", (p["sid"],))))

    @router.route("DELETE", "/api/historias/{sid}")
    def api_del(c, p, q, body):
        c.execute("DELETE FROM story WHERE id=?", (p["sid"],))
        return {"ok": True}

    @router.route("GET", "/api/historias/wiki/{path}")
    def api_wiki_page(c, p, q, body):
        try:
            return brain.read_page(c, p["path"].replace("%2F", "/").replace("|", "/"))
        except FileNotFoundError:
            raise ApiError(404, "página no existe")
        except ValueError as e:
            raise ApiError(400, str(e))

    @router.route("POST", "/api/historias/extract")
    def api_extract(c, p, q, body):
        """Extrae candidatas de una o varias páginas de la wiki. body: {paths: [...]}. Guarda como 'candidata', origin 'ia'."""
        paths = body.get("paths") or []
        if not paths:
            raise ApiError(400, "indica paths de la wiki")
        created, errors = [], []
        for rel in paths[:6]:
            try:
                page = brain.read_page(c, rel)
            except Exception as e:
                errors.append({"path": rel, "error": str(e)}); continue
            user = "PÁGINA: %s\n\n%s" % (rel, page["body"][:24000])
            try:
                r = ai.ask(c, EXTRACT_SYSTEM, user, purpose="historias.extract", max_tokens=6000, effort="medium", json_schema=EXTRACT_SCHEMA)
            except ai.AIError as e:
                raise ApiError(e.status, str(e))
            data = r.get("json") or {}
            for st in data.get("stories", []):
                title = (st.get("title") or "").strip()
                if not title:
                    continue
                # no duplicar por título+fuente
                ex = row(c.execute("SELECT id FROM story WHERE title=? AND sources LIKE ?", (title, "%" + rel + "%")))
                if ex:
                    continue
                learning = st.get("learning") or ""
                if st.get("gaps"):
                    learning = (learning + "\n[pendiente] " + st["gaps"]).strip()
                c.execute("""INSERT INTO story(title,situation,action,result,learning,themes,sources,year,status,origin)
                             VALUES(?,?,?,?,?,?,?,?,?,?)""",
                          (title, st.get("situation"), st.get("action"), st.get("result"), learning,
                           j([t for t in (st.get("themes") or []) if t in THEMES]), j([rel]), st.get("year"), "candidata", "ia"))
                created.append(_pub(row(c.execute("SELECT * FROM story WHERE id=last_insert_rowid()"))))
        return {"created": created, "errors": errors, "ai_usage": ai.usage(c)}
