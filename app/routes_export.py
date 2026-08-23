"""Exportaciones. POST /api/export/brain escribe un .md con el estado de Ruta MBA en
19.Second-brain/raw/inbox/ (material sin procesar; el agente del cerebro lo ingiere y lo mueve).
Reglas del cerebro respetadas: frontmatter, etiquetas [dicho]/[inferido]/[pendiente], sin credenciales,
sin inventar; el archivo se escribe una vez por día (sobrescribe el del mismo día) y nunca borra nada."""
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
