"""Coach de ensayos: borradores versionados por prompt (essay_draft) + feedback de IA contra el prompt y el banco de historias."""
import re
from db import rows, row, j, uj, now_iso
import ai

COACH_SYSTEM = """Eres un coach de ensayos de admisión MBA, exigente y concreto. Lees el prompt oficial de la escuela, el borrador
del candidato y su banco de historias, y devuelves feedback accionable en español. Reglas:
- Evalúa contra el prompt: ¿responde exactamente lo que pregunta? ¿dentro del límite de palabras?
- Estructura: una idea por párrafo, evidencia concreta (cifras, decisiones, qué hizo él), cierre con reflexión.
- Señala frases genéricas o vacías y propón cómo aterrizarlas con una historia del banco (cítala por título).
- Di qué historia del banco encajaría mejor si el borrador no usa ninguna.
- No reescribas el ensayo completo: máximo dos frases de ejemplo reescritas. El texto tiene que ser suyo.
- Formato: Markdown con secciones: Veredicto (2 líneas) · Qué funciona · Qué falta / qué sobra · Historias que encajan · Siguiente paso concreto.
- Nada de elogios vacíos. Si está flojo, dilo."""


def word_count(t):
    return len(re.findall(r"\S+", t or ""))


def register(router, ApiError):

    def essays(c):
        r = row(c.execute("SELECT value FROM setting WHERE key='essays_json'"))
        return uj(r["value"], []) if r else []

    @router.route("GET", "/api/ensayos")
    def api_list(c, p, q, body):
        es = essays(c)
        apps = {a["school_id"]: a for a in rows(c.execute("SELECT school_id, status, priority FROM application"))}
        # nombre corto de la escuela: la lista mostraba el id crudo ("booth", "hbs") y el resto de la app
        # usa siempre el nombre corto
        nombres = {s["id"]: (s["short_name"] or s["name"]) for s in rows(c.execute("SELECT id, name, short_name FROM school"))}
        latest = {}
        for d in rows(c.execute("SELECT essay_id, MAX(version) v, COUNT(*) n FROM essay_draft GROUP BY essay_id")):
            latest[d["essay_id"]] = d
        out = []
        for e in es:
            l = latest.get(e["id"])
            dr = row(c.execute("SELECT id, version, word_count, feedback_at, created_at FROM essay_draft WHERE essay_id=? ORDER BY version DESC LIMIT 1", (e["id"],))) if l else None
            out.append(dict(e, captured=e["school_id"] in apps, app=apps.get(e["school_id"]), latest=dr,
                             versions=(l or {}).get("n", 0), school=nombres.get(e["school_id"], e["school_id"])))
        # escuelas capturadas primero, luego el resto
        out.sort(key=lambda x: (0 if x["captured"] else 1, (x["app"] or {}).get("priority") or 99, x["school_id"], x["kind"] != "required"))
        return {"essays": out, "ai": ai.status(c), "stories_ready": row(c.execute("SELECT COUNT(*) n FROM story WHERE status IN ('borrador','lista')"))["n"]}

    @router.route("GET", "/api/ensayos/{eid}")
    def api_one(c, p, q, body):
        e = next((x for x in essays(c) if x["id"] == p["eid"]), None)
        if not e:
            raise ApiError(404, "prompt no existe")
        drafts = rows(c.execute("SELECT * FROM essay_draft WHERE essay_id=? ORDER BY version DESC", (p["eid"],)))
        return {"essay": e, "drafts": drafts}

    @router.route("POST", "/api/ensayos/{eid}/draft")
    def api_save(c, p, q, body):
        """Guarda una versión nueva (si el texto cambió respecto a la última)."""
        e = next((x for x in essays(c) if x["id"] == p["eid"]), None)
        if not e:
            raise ApiError(404, "prompt no existe")
        text = body.get("text") or ""
        last = row(c.execute("SELECT * FROM essay_draft WHERE essay_id=? ORDER BY version DESC LIMIT 1", (p["eid"],)))
        if last and last["text"] == text:
            return last
        v = (last["version"] + 1) if last else 1
        c.execute("INSERT INTO essay_draft(essay_id,school_id,version,text,word_count) VALUES(?,?,?,?,?)",
                  (p["eid"], e["school_id"], v, text, word_count(text)))
        return row(c.execute("SELECT * FROM essay_draft WHERE id=last_insert_rowid()"))

    @router.route("POST", "/api/ensayos/{eid}/feedback")
    def api_feedback(c, p, q, body):
        e = next((x for x in essays(c) if x["id"] == p["eid"]), None)
        if not e:
            raise ApiError(404, "prompt no existe")
        text = body.get("text") or ""
        if word_count(text) < 20:
            raise ApiError(400, "escribe al menos 20 palabras antes de pedir feedback")
        # guarda versión si cambió
        last = row(c.execute("SELECT * FROM essay_draft WHERE essay_id=? ORDER BY version DESC LIMIT 1", (p["eid"],)))
        if not last or last["text"] != text:
            v = (last["version"] + 1) if last else 1
            c.execute("INSERT INTO essay_draft(essay_id,school_id,version,text,word_count) VALUES(?,?,?,?,?)", (p["eid"], e["school_id"], v, text, word_count(text)))
            last = row(c.execute("SELECT * FROM essay_draft WHERE id=last_insert_rowid()"))
        stories = rows(c.execute("SELECT title, situation, action, result, learning, themes FROM story WHERE status IN ('borrador','lista','candidata') ORDER BY CASE status WHEN 'lista' THEN 0 WHEN 'borrador' THEN 1 ELSE 2 END LIMIT 20"))
        bank = "\n\n".join("### %s\nTemas: %s\nSituación: %s\nAcción: %s\nResultado: %s\nAprendizaje: %s" % (
            s["title"], ", ".join(uj(s["themes"], []) or []), s["situation"] or "", s["action"] or "", s["result"] or "", s["learning"] or "") for s in stories) or "(banco vacío)"
        user = ("ESCUELA: %s\nPROMPT (%s%s): %s\n\nBORRADOR (%d palabras):\n%s\n\nBANCO DE HISTORIAS:\n%s" % (
            e["school_id"], e.get("title") or e.get("kind"), (" · límite %s palabras" % e["word_limit"]) if e.get("word_limit") else (" · límite %s caracteres" % e["char_limit"] if e.get("char_limit") else ""),
            e["prompt"], word_count(text), text, bank))
        try:
            r = ai.ask(c, COACH_SYSTEM, user, purpose="ensayos.feedback", max_tokens=4000, effort=body.get("effort") or "high")
        except ai.AIError as ex:
            raise ApiError(ex.status, str(ex))
        c.execute("UPDATE essay_draft SET feedback=?, feedback_at=? WHERE id=?", (r["text"], now_iso(), last["id"]))
        return {"draft": row(c.execute("SELECT * FROM essay_draft WHERE id=?", (last["id"],))), "cost_usd": r["cost_usd"], "seconds": r["seconds"], "ai_usage": ai.usage(c)}
