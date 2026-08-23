# Ruta MBA

Hub local de preparación pre-MBA para una sola persona. Sabe las fechas reales de las escuelas,
calcula hacia atrás qué toca hoy, mide el avance con **evidencia leída de GMAT-Tutor** (no con
casillas) y tiene una compuerta go/no-go en noviembre de 2026 que conmuta el plan entre la vía
2027-R2 y la vía 2028-R1.

Sin XP, sin insignias, sin rachas. Si llevas cero horas, la portada dice cero.

## Levantar

Doble clic en `run.bat` (libera el puerto 8120, lanza `pythonw` oculto, espera a que la API
responda y abre el navegador). O a mano:

```bash
python app/server.py --port 8120
```

Solo Python 3 estándar. Sin pip, sin internet. Escucha únicamente en `127.0.0.1:8120`.

## Dónde vive el dato

| Qué | Dónde | Quién lo escribe |
|---|---|---|
| Escuelas, rondas, fechas con procedencia | `content/schools.json` | tú, a mano; `tools/validate.py` lo vigila |
| Plantillas de hito (lead times por vía) | `content/milestones.json` | tú |
| Prompts de ensayo | `content/essays.json` | tú |
| Estado tuyo: aplicaciones, tareas, documentos, hitos marcados, horas, gate | `data/ruta.db` (SQLite) | la app |
| Evidencia de estudio | `../16.-GMAT-Tutor/data/gmat.db`, **solo lectura** | GMAT-Tutor |
| Evidencia de las otras apps | la empujan ellas con `tools/hub-sync.js` a `POST /api/ingest/<app>` | TOEFL Lab, Sentence Lab, Chunk Trainer, Primer draft, Pimsleur |
| Patrocinio y finanzas | `content/sponsorship.json`, `content/financing.json` + tablas `contact`, `finance_item` | tú |
| Historias, ensayos, entrevistas | tablas `story`, `essay_draft`, `interview_session` | tú (+ IA) |
| Segundo cerebro | lee `../19.Second-brain/wiki/` (solo lectura); escribe estado en `raw/inbox/` | — |
| Clave de IA | `app/web/anthropic-key.txt` (gitignored) o la de `14.-TOEFL` / `17.-Writting-practice` | tú |

`content/*.json` es la fuente de verdad; `app/seed.py` lo carga a SQLite al arrancar sin pisar lo
que capturaste. Toda fecha lleva `date_source: oficial | estimado` con su `source_url` o `date_basis`.

## Comandos

```bash
python tools/validate.py --selftest   # gate duro del contenido; sale ≠0 si algo está mal
python -m app.seed                    # recarga content/*.json (idempotente)
python app/engine.py                  # imprime la cadena de hitos de la vía activa
python app/adapters/gmat.py           # qué ve el adaptador de GMAT-Tutor
```

## Vistas

Hoy · Calendario · Escuelas · **Por dentro** (micrositio largo por escuela: `#escuela/<id>`) · Aplicaciones ·
Patrocinio · Finanzas · Historias · Ensayos · Entrevista. Capturas en `exports/ui/`.

## Micrositios por escuela

`content/schools/<id>.json` (esquema en `content/schools/_SCHEMA.md`): fama, programa, IA, vida, estudiantes,
clubs, carreras, "tú ahí", enlaces con guía, vídeos, galería. Las imágenes son **huecos descritos**
(`placeholder` + `query`): cuando tengas la imagen, pon su URL o ruta (p. ej. `/static/img/wharton/hero.jpg`,
carpeta `app/web/static/img/`) en el campo `url` y aparece sola.

## IA

Modelo por defecto `claude-opus-5`, presupuesto 5 USD/mes (`setting ai_budget_usd_month`), cada llamada
registrada en `ai_call`. Sin clave, todo lo demás funciona y la UI lo dice.

Contrato del agente: `CLAUDE.md` (= `AGENTS.md`). Plan: `PLAN.md`. Estado del build: `PROGRESS.md`.
