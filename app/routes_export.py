"""Exportaciones. POST /api/export/brain escribe un .md con el estado de Ruta MBA en
19.Second-brain/raw/inbox/ (material sin procesar; el agente del cerebro lo ingiere y lo mueve).
Reglas del cerebro respetadas: frontmatter, etiquetas [dicho]/[inferido]/[pendiente], sin credenciales,
sin inventar; el archivo se escribe una vez por día (sobrescribe el del mismo día) y nunca borra nada.

GET /api/export/ics descarga la cadena de hitos, los deadlines de la vía activa y el go/no-go como
calendario iCalendar. La procedencia viaja con el dato: un evento derivado de una fecha estimada lleva
"(est.)" en el título, igual que en toda la UI. Sin dependencias: el .ics se arma a mano."""
import os
import datetime as dt
from db import rows, row, get_setting, set_setting, now_iso, uj
import db as DB
import routes_hoy


def brain_dir(c):
    return get_setting(c, "brain_dir") or DB.DEFAULT_SETTINGS["brain_dir"]


def build_markdown(c):
    plan, today = routes_hoy._plan(c)
    ev = plan["evidence_source"]
    h = plan["hours"]
    g = plan["gate"]
    rb = plan["root_blocker"]
    ac = plan["active_constraint"]
    apps = rows(c.execute("SELECT a.*, s.short_name FROM application a JOIN school s ON s.id=a.school_id ORDER BY COALESCE(priority,99), s.short_name"))
    contacts = row(c.execute("SELECT COUNT(*) n, SUM(CASE WHEN sponsor_status='a favor' AND role IN ('socio','ap') THEN 1 ELSE 0 END) favor FROM contact"))
    try:
        import adapters.inbox as inbox
        ing = inbox.status(c)
    except Exception:
        ing = []
    lines = []
    lines.append("---")
    lines.append("title: Ruta MBA — estado %s" % today.isoformat())
    lines.append("type: export")
    lines.append("source_app: ruta-mba")
    lines.append("generated: %s" % now_iso())
    lines.append("tags: [mba, ruta-mba, evidencia, export-automatico]")
    lines.append("---")
    lines.append("")
    lines.append("# Ruta MBA — estado al %s" % today.isoformat())
    lines.append("")
    lines.append("Export automático de la app `18.MBA-application`. Todo lo de aquí es `[doc]` (leído de la base de la app) salvo lo marcado.")
    lines.append("")
    lines.append("## Evidencia de estudio")
    lines.append("")
    if ev["available"]:
        lines.append("- Semana actual: **%.1f h** con evidencia de %.0f planeadas." % (h["week"]["evidence"], h["week"]["planned"]))
        lines.append("- Desde el arranque (%s): %.1f h con evidencia de %.1f planeadas → **deuda %.1f h**." % (h["plan_start"], h["evidence"], h["planned"], h["debt"]))
        lines.append("- GMAT-Tutor: %s intentos en total; último intento: %s." % (ev["attempts"], ev["last_attempt_at"] or "ninguno"))
    else:
        lines.append("- GMAT-Tutor no disponible al exportar (%s). Evidencia no leída, no es cero. `[pendiente]`" % (ev["error"] or ""))
    for a in ing:
        if a["rows"]:
            lines.append("- %s: %.2f h (%.2f estimadas), última %s." % (a["label"], a["hours"], a["hours_estimated"], a["last_date"]))
    lines.append("")
    lines.append("## Bloqueo raíz y restricción activa")
    lines.append("")
    if rb["kind"] == "diagnostico":
        lines.append("- Bloqueo raíz: **Examen de Práctica Oficial 1 sin presentar** (fecha segura %s)." % (rb["milestone"]["due"] if rb["milestone"] else "[pendiente]"))
    elif rb["kind"] == "umbral":
        lines.append("- Diagnóstico hecho; **umbral del go/no-go sin fijar**.")
    if ac:
        lines.append("- Restricción activa: %s — %s (%s, %s días)." % (ac["title"], ac["due"], ac["source"], ac["days_left"]))
    if plan["anchor"]:
        an = plan["anchor"]
        lines.append("- Ancla del calendario: %s %s — %s (%s)." % (an["school"], an["round"], an["deadline"], an["source"]))
    lines.append("")
    lines.append("## Go / no-go")
    lines.append("")
    if g:
        lines.append("- Fecha: %s (%s días). Estado: %s. Umbral: %s. Vía activa: %s." % (g["fecha_resolucion"], g["days_to_resolution"], g["estado"], g["umbral"] if g["umbral"] is not None else "[pendiente]", plan["via"]))
    lines.append("")
    lines.append("## Aplicaciones capturadas")
    lines.append("")
    if apps:
        for a in apps:
            lines.append("- %s — %s (prioridad %s); ensayos: %s; recomendadores: %s; entrevista: %s; documentos: %s." % (
                a["short_name"], a["status"], a["priority"] or "—", a["essays_status"] or "—", a["recs_status"] or "—", a["interview_status"] or "—", a["docs_status"] or "—"))
    else:
        lines.append("- Ninguna todavía. `[pendiente]`")
    lines.append("")
    lines.append("## Patrocinio")
    lines.append("")
    lines.append("- Contactos capturados: %s; socios/APs a favor: %s. Masa crítica fijada: %s." % (contacts["n"], contacts["favor"] or 0, get_setting(c, "sponsorship_target") or "[pendiente]"))
    lines.append("")
    lines.append("## Próximos 14 días")
    lines.append("")
    soon = [m for m in plan["chain"] if not m["done"] and not m["skipped"] and m["days_left"] is not None and m["days_left"] <= 14]
    if soon:
        for m in soon:
            lines.append("- %s · %s (%s) — %s%s" % (m["due"], m["title"], m["frente"], "vencido" if m["overdue"] else "en %s días" % m["days_left"], " · estimado" if m["source"] == "estimado" else ""))
    else:
        lines.append("- Nada en la cadena para los próximos 14 días.")
    lines.append("")
    lines.append("_Generado por Ruta MBA. No contiene credenciales ni datos del día a día._")
    return "\n".join(lines) + "\n", today



# ---------------------------------------------------------------- iCalendar (.ics)
PRODID = "-//Ruta MBA//es//ES"
CRLF = "\r\n"


def _esc_ics(s):
    """Escapa segun RFC 5545: barra, punto y coma, coma y saltos de linea.
    Se construye con chr(92) para no tener secuencias de escape en el fuente."""
    bs = chr(92)
    s = str(s or "")
    s = s.replace(bs, bs + bs).replace(";", bs + ";").replace(",", bs + ",")
    return s.replace(chr(13) + chr(10), bs + "n").replace(chr(10), bs + "n")


def _fold(line):
    """Plegado a 75 octetos (no caracteres): el espanol tiene multibyte."""
    if len(line.encode("utf-8")) <= 75:
        return line
    out, cur = [], b""
    for ch in line:
        e = ch.encode("utf-8")
        if len(cur) + len(e) > (75 if not out else 74):
            out.append(cur.decode("utf-8"))
            cur = b""
        cur += e
    if cur:
        out.append(cur.decode("utf-8"))
    return (CRLF + " ").join(out)


def _ics_date(d):
    return d.replace("-", "")


def _next_day(d):
    return (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat().replace("-", "")


def _vevent(uid, date, summary, description, stamp, alarm_days=None):
    ev = ["BEGIN:VEVENT",
          "UID:%s" % uid,
          "DTSTAMP:%s" % stamp,
          "DTSTART;VALUE=DATE:%s" % _ics_date(date),
          "DTEND;VALUE=DATE:%s" % _next_day(date),
          "SUMMARY:%s" % _esc_ics(summary),
          "DESCRIPTION:%s" % _esc_ics(description),
          "TRANSP:TRANSPARENT"]
    if alarm_days:
        ev += ["BEGIN:VALARM", "ACTION:DISPLAY",
               "TRIGGER:-P%dD" % alarm_days,
               "DESCRIPTION:%s" % _esc_ics(summary),
               "END:VALARM"]
    ev.append("END:VEVENT")
    return ev


def build_ics(c, incluir="todo"):
    """incluir en {todo, deadlines, hitos}. Devuelve (texto, n_eventos)."""
    plan, today = routes_hoy._plan(c)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:%s" % PRODID, "CALSCALE:GREGORIAN",
         "METHOD:PUBLISH", "X-WR-CALNAME:Ruta MBA - %s" % plan["via"],
         "X-WR-CALDESC:Deadlines, cadena de hitos y go/no-go. Generado el %s. (est.) = fecha estimada, no publicada." % today.isoformat()]
    n = 0

    if incluir in ("todo", "deadlines"):
        for s in plan["per_school"]:
            if not s.get("deadline"):
                continue
            est = s.get("deadline_source") == "estimado"
            desc = ["Deadline de %s, %s (%s)." % (s["school"], s["round"], s.get("intake") or "")]
            desc.append("Procedencia: %s.%s" % (s.get("deadline_source") or "?",
                                                " Base: " + s["deadline_basis"] if s.get("deadline_basis") else ""))
            desc.append("Aplicacion capturada en Ruta MBA: %s." % (
                "si, estado " + str(s.get("app_status")) if s.get("captured") else "no"))
            desc.append("Hora oficial: %s %s" % (s.get("deadline_time") or "?", s.get("deadline_tz") or ""))
            L += _vevent("deadline-%s@ruta-mba" % s["round_id"], s["deadline"],
                         "%s %s - deadline%s" % (s["school"], s["round"], " (est.)" if est else ""),
                         "\n".join(desc), stamp, alarm_days=7)
            n += 1

    if incluir in ("todo", "hitos"):
        for m in plan["chain"]:
            if m.get("done") or m.get("skipped") or not m.get("due"):
                continue
            est = m.get("source") == "estimado"
            desc = [m.get("description") or ""]
            desc.append("Frente: %s. Via: %s." % (m.get("frente"), m.get("via")))
            desc.append("Procedencia: %s.%s" % (m.get("source") or "?",
                                                " Base: " + m["basis"] if m.get("basis") else ""))
            if m.get("anchor_title"):
                desc.append("Ancla: %s (%s dias antes)." % (m["anchor_title"], m.get("lead_days")))
            L += _vevent("hito-%s@ruta-mba" % m["id"], m["due"],
                         "%s%s%s" % (m["title"], " (est.)" if est else "",
                                     " - ruta critica" if m.get("critical") else ""),
                         "\n".join([x for x in desc if x]), stamp)
            n += 1

    g = plan.get("gate")
    if g and g.get("fecha_resolucion") and incluir in ("todo", "deadlines"):
        L += _vevent("gate-%s@ruta-mba" % g["id"], g["fecha_resolucion"],
                     "Compuerta go/no-go - se decide la via",
                     "Condicion: %s. Umbral: %s. Estado hoy: %s.\nGo -> %s; no-go -> %s." % (
                         g.get("condicion"), g["umbral"] if g.get("umbral") is not None else "[pendiente]",
                         g.get("estado"), g.get("rama_go"), g.get("rama_nogo")),
                     stamp, alarm_days=14)
        n += 1

    L.append("END:VCALENDAR")
    return CRLF.join(_fold(x) for x in L) + CRLF, n


def register(router, ApiError):

    @router.route("POST", "/api/export/brain")
    def api_export_brain(c, p, q, body):
        d = brain_dir(c)
        inbox = os.path.join(d, "raw", "inbox")
        if not os.path.isdir(os.path.join(d, "raw")):
            raise ApiError(404, "no se encontró el segundo cerebro en %s (setting brain_dir)" % d)
        os.makedirs(inbox, exist_ok=True)
        md, today = build_markdown(c)
        fname = "%s-ruta-mba-estado.md" % today.isoformat()
        path = os.path.join(inbox, fname)
        with open(path, "w", encoding="utf-8") as f:
            f.write(md)
        set_setting(c, "brain_last_export", now_iso())
        set_setting(c, "brain_last_export_path", path)
        return {"ok": True, "path": path, "bytes": len(md.encode("utf-8")), "preview": md[:600]}

    @router.route("GET", "/api/export/brain/preview")
    def api_export_preview(c, p, q, body):
        md, today = build_markdown(c)
        return {"markdown": md, "last_export": get_setting(c, "brain_last_export"), "last_path": get_setting(c, "brain_last_export_path"), "brain_dir": brain_dir(c)}

    @router.route("GET", "/api/export/ics")
    def api_export_ics(c, p, q, body):
        incluir = (q.get("incluir") or ["todo"])[0]
        if incluir not in ("todo", "deadlines", "hitos"):
            raise ApiError(400, "incluir debe ser todo | deadlines | hitos")
        ics, n = build_ics(c, incluir)
        set_setting(c, "ics_last_export", now_iso())
        return ("text/calendar; charset=utf-8", ics.encode("utf-8"), "ruta-mba-%s.ics" % incluir)

    @router.route("GET", "/api/export/ics/preview")
    def api_export_ics_preview(c, p, q, body):
        ics, n = build_ics(c, (q.get("incluir") or ["todo"])[0])
        return {"eventos": n, "bytes": len(ics.encode("utf-8")), "last_export": get_setting(c, "ics_last_export"),
                "preview": ics[:900]}
