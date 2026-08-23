"""Simulador de entrevista: preguntas por escuela (banco local + generadas), respuesta escrita o cronometrada, feedback en inglés."""
import json
import random
from db import rows, row, j, uj, now_iso
import ai

# Banco base (en inglés, como la entrevista). Las de escuela se suman.
BANK = {
    "general": [
        "Walk me through your resume.",
        "Why an MBA, and why now?",
        "What are your short-term and long-term career goals?",
        "Tell me about a time you led a team through a difficult situation.",
        "Tell me about a failure. What did you learn?",
        "Describe a time you had to influence someone without formal authority.",
        "What would your colleagues say is your biggest weakness?",
        "Tell me about a time you received tough feedback.",
        "How will you contribute to our community?",
        "What will you do if you don't get in this year?",
    ],
    "wharton": ["Wharton uses a Team-Based Discussion: how do you make a group decision when you disagree?", "Why Wharton specifically?"],
    "hbs": ["Your application says X — tell me more about the decision behind it.", "What is something you would want to change about your current firm?"],
    "kellogg": ["Why Kellogg? What will you contribute to the classroom?", "Describe your leadership style with an example."],
    "mit-sloan": ["Tell me about a time you pushed back on a manager.", "Describe a time you used data to change a decision."],
    "insead": ["Which two cultures have you worked across, and what did you learn about yourself?", "Why a one-year program?"],
    "lbs": ["Give me a 2-minute presentation on a topic you know well.", "Why London, and why now?"],
    "iese": ["Why Barcelona and why IESE's case method?", "How do you handle a plan B if your target industry doesn't hire?"],
    "imd": ["How do you behave in a small team under pressure?", "What do you want to be doing in ten years, and why does that require this program?"],
}

FEEDBACK_SYSTEM = """You are a tough, fair MBA admissions interviewer and coach. You receive the school, the question(s) and the candidate's written answer(s)
(English, from a Spanish speaker). Give feedback IN ENGLISH, concise and specific:
- Structure: is there a clear point, then evidence (STAR/PREP), then a takeaway? Is it 60-120 seconds spoken?
- Substance: specifics (numbers, decisions, his own role) vs. generic claims. Flag every generic sentence.
- Language: 3-5 concrete wording fixes (calques from Spanish, verb tense, filler). Do not rewrite the whole answer.
- End with: one question the interviewer would ask next, and a one-line verdict (strong / ok / weak).
Markdown, short."""

GEN_SYSTEM = """You generate realistic MBA interview questions for a specific school. Return JSON matching the schema: 5 questions,
varied (goals, leadership, failure, fit, behavioral), in English, school-specific where it makes sense. No commentary."""
GEN_SCHEMA = {"type": "object", "additionalProperties": False, "properties": {"questions": {"type": "array", "items": {"type": "string"}}}, "required": ["questions"]}


def register(router, ApiError):

    @router.route("GET", "/api/entrevista")
    def api_list(c, p, q, body):
        sessions = rows(c.execute("SELECT id, school_id, mode, started_at, finished_at, questions, feedback FROM interview_session ORDER BY started_at DESC LIMIT 30"))
        for s in sessions:
            s["questions"] = uj(s["questions"], [])
            s["has_feedback"] = bool(s.pop("feedback"))
        schools = rows(c.execute("SELECT id, short_name FROM school ORDER BY short_name"))
        apps = [a["school_id"] for a in rows(c.execute("SELECT school_id FROM application"))]
        return {"sessions": sessions, "schools": schools, "captured": apps, "bank": BANK, "ai": ai.status(c)}

    @router.route("POST", "/api/entrevista/start")
    def api_start(c, p, q, body):
        sid = body.get("school_id") or "general"
        mode = body.get("mode") or "escrita"
        n = int(body.get("n") or (5 if mode == "cronometrada" else 3))
        pool = list(BANK["general"]) + list(BANK.get(sid, []))
        random.shuffle(pool)
        qs = pool[:n]
        if body.get("generate") and ai.status(c)["available"]:
            try:
                r = ai.ask(c, GEN_SYSTEM, "School: %s. Mode: %s." % (sid, mode), purpose="entrevista.generate", max_tokens=800, effort="low", json_schema=GEN_SCHEMA)
                gen = ((r.get("json") or {}).get("questions") or [])[:n]
                if gen:
                    qs = gen
            except ai.AIError as e:
                pass  # se cae al banco local sin ruido
        c.execute("INSERT INTO interview_session(school_id,mode,questions,answers) VALUES(?,?,?,?)", (sid if sid != "general" else None, mode, j(qs), j([""] * len(qs))))
        s = row(c.execute("SELECT * FROM interview_session WHERE id=last_insert_rowid()"))
        s["questions"] = uj(s["questions"], []); s["answers"] = uj(s["answers"], [])
        return s

    @router.route("GET", "/api/entrevista/{sid}")
    def api_one(c, p, q, body):
        s = row(c.execute("SELECT * FROM interview_session WHERE id=?", (p["sid"],)))
        if not s:
            raise ApiError(404, "sesión no existe")
        s["questions"] = uj(s["questions"], []); s["answers"] = uj(s["answers"], [])
        return s

    @router.route("PUT", "/api/entrevista/{sid}")
    def api_save(c, p, q, body):
        s = row(c.execute("SELECT * FROM interview_session WHERE id=?", (p["sid"],)))
        if not s:
            raise ApiError(404, "sesión no existe")
        if "answers" in body:
            c.execute("UPDATE interview_session SET answers=? WHERE id=?", (j(body["answers"]), p["sid"]))
        return api_one(c, p, q, body)

    @router.route("POST", "/api/entrevista/{sid}/feedback")
    def api_feedback(c, p, q, body):
        s = row(c.execute("SELECT * FROM interview_session WHERE id=?", (p["sid"],)))
        if not s:
            raise ApiError(404, "sesión no existe")
        qs = uj(s["questions"], []); ans = body.get("answers") or uj(s["answers"], [])
        if not any((a or "").strip() for a in ans):
            raise ApiError(400, "responde al menos una pregunta")
        c.execute("UPDATE interview_session SET answers=? WHERE id=?", (j(ans), p["sid"]))
        pairs = "\n\n".join("Q%d: %s\nA%d: %s" % (i + 1, qq, i + 1, (ans[i] if i < len(ans) else "") or "(no answer)") for i, qq in enumerate(qs))
        user = "School: %s. Mode: %s.\n\n%s" % (s["school_id"] or "general", s["mode"], pairs)
        try:
            r = ai.ask(c, FEEDBACK_SYSTEM, user, purpose="entrevista.feedback", max_tokens=3000, effort="high")
        except ai.AIError as e:
            raise ApiError(e.status, str(e))
        c.execute("UPDATE interview_session SET feedback=?, finished_at=? WHERE id=?", (r["text"], now_iso(), p["sid"]))
        out = api_one(c, p, q, body)
        out["cost_usd"] = r["cost_usd"]; out["seconds"] = r["seconds"]
        return out

    @router.route("DELETE", "/api/entrevista/{sid}")
    def api_del(c, p, q, body):
        c.execute("DELETE FROM interview_session WHERE id=?", (p["sid"],))
        return {"ok": True}
