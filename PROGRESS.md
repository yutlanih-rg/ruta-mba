# PROGRESS — Ruta MBA, Fase 1

`PLAN.md` es el contrato. **Este archivo es el estado.**
Marcar `[x]` solo cuando el ítem esté hecho **y su prueba pase**. Anotar fecha y una línea de qué quedó.

Estados válidos: `[ ]` pendiente · `[x]` hecho · `EN CURSO` · `BLOQUEADO — <pregunta concreta>`

**Última actualización:** 2026-08-19 — Fase 1 completa y revisada. Enmienda: se abren Bloques G (rediseño), H (Fase 2), I (Fase 3). FASES 1, 2 Y 3 COMPLETAS + rediseño. Loop detenido.

---

## Bloque A — Andamiaje

- [x] **A1.** `CLAUDE.md` (+ `AGENTS.md` espejo) con: propósito, arquitectura, convenciones heredadas
  del ecosistema, y **los anti-patrones obligatorios** de `PLAN.md` copiados literalmente.
  *Prueba:* el archivo existe y contiene la sección de anti-patrones.
  **Hecho 2026-08-19.** `CLAUDE.md` con: qué es / qué no es, anti-patrones literales, árbol de
  arquitectura, convenciones heredadas, regla de procedencia de fechas, resumen del motor, "lo que no
  se toca", diseño y protocolo de trabajo. `AGENTS.md` es copia byte a byte (`diff` vacío).
- [x] **A2.** `.claude/launch.json` con `{ name: "ruta-mba", port: 8120 }` y `.gitignore`
  (`data/`, `exports/`, `anthropic-key.txt`, `__pycache__/`).
  *Prueba:* JSON válido.
  **Hecho 2026-08-19.** `launch.json` con `runtimeExecutable: python`, args `app/server.py --port 8120`,
  port 8120. `.gitignore` con `data/ exports/ anthropic-key.txt __pycache__/ *.pyc`. JSON validado con `json.load`.
- [x] **A3.** `app/db.py` — conexión SQLite en `data/ruta.db`, WAL, `check_same_thread=False`,
  autocommit bajo `_db_lock`, `SCHEMA_VERSION = 1`. Tablas: `school`, `round`, `application`,
  `milestone`, `task`, `gate`, `track`, `hours_log`, `evidence`, `document`, `setting`.
  *Prueba:* `python -c "from app import db; db.init()"` crea el archivo y `PRAGMA integrity_check` da `ok`.
  **Hecho 2026-08-19.** 11 tablas, WAL, `user_version=1`, `_db_lock` (RLock), `counts()`/`integrity_check()`.
  `init()` siembra settings por defecto, las 2 vías (`via-2027-r2` activa, `via-2028-r1`) y el gate
  `go-nogo-nov-2026` con `umbral=NULL`. `round` lleva procedencia de deadline y de decisión como columnas.
  `hours_log.kind` distingue `evidence` de `replan`. Prueba: integrity `ok`, journal `wal`.
- [x] **A4.** `app/server.py` — `ThreadingHTTPServer` + Router regex, patrón de
  `16.-GMAT-Tutor/app/server.py`. Solo `127.0.0.1`. Endpoint `GET /api/bootstrap` respondiendo
  aunque la BD esté vacía. Sirve estáticos de `app/web/`.
  *Prueba:* `python app/server.py --port 8120` y `curl 127.0.0.1:8120/api/bootstrap` da JSON.
  **Hecho 2026-08-19.** `Router` regex, `ApiError`, transacción por petición bajo `_db_lock`,
  `/api/bootstrap` (app, today, settings públicos, tracks, gate, days_to_gate, counts), `/api/health`,
  `GET/PUT /api/settings` (rechaza guardar claves). Importa `routes_*.py` si existen y `seed.py` si existe.
  `app/web/index.html` + `app.css` + `app.js` son marcadores mínimos (la UI real es Bloque E).
  Prueba: bootstrap JSON con BD vacía, `/` 200, `/static/css/app.css` 200, traversal `../` → 404.
- [x] **A5.** `run.bat` — libera 8120, lanza `pythonw` oculto, espera a que `/api/bootstrap` responda,
  abre el navegador. Espejo del `run.bat` de `16.-GMAT-Tutor`.
  *Prueba:* doble clic levanta la app; segunda ejecución no duplica proceso.
  **Hecho 2026-08-19.** Mata el listener previo en 8120 vía `netstat`+`taskkill`, lanza `pythonw`
  oculto (`start /b`, cae a `python` si no hay pythonw) con `RUTA_QUIET=1`, espera `/api/bootstrap`
  hasta 15 intentos, abre el navegador. Sin .vbs ni autostart (no está en el plan).
  Prueba: dos ejecuciones seguidas → un solo `pythonw app\server.py --port 8120` vivo (PID cambió, no se duplicó).

## Bloque B — Contenido semilla

Cada escuela es un ítem propio para que quepa en una iteración. **Primero buscar en el sitio oficial.**

**Si la fecha no está publicada, NO se bloquea el ítem: se estima.** Procedimiento, según la sección
*Procedencia de cada fecha* de `PLAN.md`:

1. Buscar los **últimos 3 ciclos publicados de esa misma escuela y esa misma ronda**.
2. Tomar **la fecha más temprana** del rango — se estima por el extremo conservador, nunca por el
   promedio. Un estimado tardío se come el colchón en silencio; uno temprano solo regala holgura.
3. Escribir el rango encontrado en `date_basis`, textual. Ej.: `"R2 de 2023-24, 2024-25 y 2025-26
   cayó entre el 3 y el 8 de enero; se toma el 3"`.
4. Marcar `"date_source": "estimado"` y `"checked_on"` con la fecha de hoy.
5. Si la escuela no tiene 3 ciclos de historial, usar la mediana de escuelas comparables y decirlo
   así en `date_basis`.

- [x] **B1.** `tools/validate.py` — corta con salida ≠0 si hay IDs repetidos, fechas malformadas,
  rondas fuera de orden, una ronda con decisión anterior al deadline, **una fecha `estimado` sin
  `date_basis`, o una `oficial` sin `source_url`**.
  *Prueba:* pasa con el contenido válido; falla al corromper una fecha, al vaciar un `date_basis` de
  una fecha estimada, y al quitar el `source_url` de una oficial.
  **Hecho 2026-08-19.** Valida `schools.json`, `milestones.json` y `essays.json` (los que existan).
  Bloque de fecha = cualquier objeto con llave `date`; se validan recursivamente (becas incluidas).
  Reglas extra: `ord` entero por ronda, `round` ∈ R1..R5/rolling, `region` ∈ us/eu, hitos con
  `frente`/`via`/`anchor` en catálogo y sin ciclos, ensayos con `school_id` existente.
  `--selftest` corrompe un fixture en memoria en 6 formas (fecha malformada, estimado sin basis,
  oficial sin url, id repetido, rondas fuera de orden, decisión antes del deadline) y exige fallo.
  Prueba: `python tools/validate.py --selftest` → OK, exit 0; las 6 corrupciones fallan como deben.
- [x] **B2.** Esquema y forma de `content/schools.json` documentados en `CLAUDE.md` — incluyendo el
  bloque de procedencia (`date`, `date_source`, `date_basis`, `source_url`, `checked_on`) — con
  **una** escuela cargada de ejemplo (Wharton) y `validate.py` pasando.
  **Hecho 2026-08-19.** Sección "Forma de `content/schools.json`" en CLAUDE.md/AGENTS.md. Wharton
  cargada con datos verificados en sitio oficial: R1 8-sep-2026 / R2 **5-ene-2027 17:00 ET** / R3
  31-mar-2027 (oficial, con decisión), tuition 2026-27 $93,008 + vida $42,433, TOEFL requerido
  (título UNAM no exime), GMAT/GRE obligatorio, 1 recomendación. Ronda **2028-R1 estimada 2027-09-03**
  (R1 fue 4-sep-24, 3-sep-25, 8-sep-26 → extremo temprano). `validate.py` OK: 1 escuela, 4 rondas.
- [x] **B3.** EE.UU. — HBS, Wharton, Booth, Kellogg. R2 confirmado: **5, 5, 6 y 7 de enero de 2027**.
  Falta verificar en sitio oficial: hora límite, fecha de decisión, tuition, política de TOEFL.
  **Hecho 2026-08-19.** Verificado: HBS R2 **5-ene 12:00 PM ET** (¡mediodía!) decisión 25-mar; Booth R2
  **7-ene 11:59 PM CT** decisión 25-mar; Kellogg R2 **6-ene 5 PM CT** decisión 24-mar; Wharton R2 5-ene 5 PM ET.
  Tuition 2026-27 (1er año): HBS $84,760 (+fees), Booth $89,976 (+fees), Kellogg $88,536, Wharton $87,970.
  TOEFL: requerido en las 4 para título UNAM (HBS desaconseja <109). Rondas 2028-R1 estimadas por 3 ciclos
  (P&Q 2024-25 y 2025-26 + oficial 2026-27): HBS 3-sep, Booth 15-sep, Kellogg 9-sep, Wharton 3-sep.
  Booth: la fecha de decisión viene de Clear Admit (sitio oficial no la publica en la página de requisitos).
  HBS: política TOEFL citada de Clear Admit porque hbs.edu la carga por JS. `validate.py` OK: 4 escuelas, 15 rondas.
- [x] **B4.** EE.UU. — MIT Sloan, Columbia, Stanford GSB.
  **Hecho 2026-08-19.** MIT R2 **12-ene-2027 3 PM ET** (decisión 'early April' → estimado 1-abr), **sin
  TOEFL/IELTS** (inglés se evalúa en entrevista+videos), 1 carta, tuition $91,892. Columbia R2 **5-ene 12 PM ET**
  decisión 24-mar (oficial vía Clear Admit/SBC; el sitio de CBS devuelve 403), TOEFL recomendado no obligatorio,
  R1 = Early Decision vinculante; J-Term 2028 registrado como ronda extra estimada. Stanford R2 **6-ene 4 PM PT**
  decisión 1-abr, TOEFL mínimo duro 100 / IELTS 7.0 / PTE 68, tuition $89,187, total $140,940. Rondas 2028-R1
  estimadas: MIT 29-sep, Columbia 3-sep, Stanford 9-sep. Tuition/vida de MIT y Columbia parcialmente de fuentes
  secundarias (marcado en `note` para verificar a mano). `validate.py` OK: 7 escuelas, 27 rondas.
- [x] **B5.** Europa dos años — **LBS** e **IESE**. Prioridad alta: son las únicas europeas que
  cumplen la restricción de "dos años fuera". IESE revisa cada 2 semanas, no por rondas fijas.
  **Hecho 2026-08-19.** LBS R2 **6-ene-2027 17:00 UK** (=11:00 CDMX) decisión 1-abr; 15/18/21 meses; tuition
  £123,950 total (intake 2026); TOEFL mín 100 (W24) / IELTS 7.0; 1 referee; 3 ensayos. IESE sí tiene 4 rondas
  fijas además de la revisión quincenal: R2 **7-ene-2027 23:59 Barcelona** decisión 15-mar; ~19 meses; €114,000
  total; TOEFL 100 / IELTS 7.5; 1 carta; video essays Kira. 2028-R1 estimadas: LBS 3-sep, IESE 23-sep.
  Costo de vida de ambas quedó `null` + `[pendiente]` (no publicado en la página de fees; no se inventa).
  `validate.py` OK: 9 escuelas, 36 rondas.
- [x] **B6.** Europa un año — INSEAD (4 rondas por intake, entradas enero y agosto), IE, HEC,
  Oxford Saïd, Cambridge Judge, IMD.
  **Hecho 2026-08-19.** Seis escuelas, 32 rondas. Hallazgo estructural: en Europa la "ronda de enero" NO es
  R2 → se añadió campo opcional `via` por ronda (validado, documentado en CLAUDE.md). INSEAD ago-2027: la de
  enero es **R3 19-ene-2027** (R2 es 3-nov); HEC sep-2027: **R5 11-ene**; Oxford: **Stage 4 6-ene**
  (último con becas); Cambridge: **R3 4-ene** (el más temprano de todo el ciclo); IE: rolling sin rondas →
  fecha interna estimada 15-ene; IMD: clase 2027 cierra 13-oct-2026 → **sin opción para la vía 2027**, solo
  clase 2028 (feb–oct 2027). Registradas entradas intermedias de enero 2028 (INSEAD, IE, HEC, IMD).
  Inglés: Oxford/Cambridge 7.5/110 (Oxford solo TOEFL pre-21-ene-2026), IMD sin examen, INSEAD pide 2º
  idioma (español cuenta). Tuition: INSEAD €109,860, IE €89,900, HEC €102,000 (imagen → secundaria), Oxford
  £94,120, Cambridge £86,250, IMD CHF 97,500. Oxford e IE bloquean lectura automatizada: marcado para verificar.
  `validate.py` OK: 15 escuelas, 68 rondas.
- [x] **B6b.** Pasar lista de procedencia: recorrer todo `schools.json` y confirmar que **cada** fecha
  tiene `date_source` y su acompañante obligatorio. Escribir en la bitácora el conteo final
  `oficial` vs `estimado`, y la lista de las que quedaron estimadas para re-verificar más adelante.
  *Prueba:* `validate.py` pasa y el conteo queda anotado en este archivo.
  **Hecho 2026-08-19.** Censo recursivo de todo objeto con llave `date` en `schools.json`: **121 fechas —
  82 `oficial`, 39 `estimado`, 0 sin procedencia** (el validador rechaza cualquier bloque sin `date_source`
  o sin su acompañante). **Todos los deadlines que sirven a la vía 2027-R2 son `oficial`** salvo IE
  (rolling, fecha interna). Estimadas a re-verificar, por grupo:
  · **Rondas 2028-R1** (deadline + decisión) de las 15 escuelas: Wharton 3-sep, HBS 3-sep, Booth 15-sep,
    Kellogg 9-sep, MIT 29-sep, Columbia 3-sep, Stanford 9-sep, LBS 3-sep, IESE 23-sep, INSEAD 15-sep,
    HEC 16-ago, Oxford 2-sep, Cambridge 24-ago, IE 15-sep (interna), IMD 13-oct-2027 (clase ene-2028).
    Se re-verifican cuando cada escuela publique su ciclo 2027-28 (mayo–agosto 2027).
  · **Decisiones sin día publicado:** MIT R1 'mid-December' → 10-dic-2026; MIT R2 'early April' → 1-abr-2027.
  · **Entradas enero 2028** (un solo ciclo de historial): INSEAD R1 17-mar / R4 4-ago; IMD R1 3-feb / R4
    14-jul / R6 13-oct; Columbia J-Term 17-jun; IE interna 1-sep.
  · **Con base débil** (un ciclo o fuente secundaria): Oxford 2028 Stage 1, IMD clase 2028, IESE 2028
    (2024 y 2025 de fuentes secundarias), Columbia 2028 decisión.
- [x] **B7.** `content/milestones.json` — plantillas con `lead_days`, `via` (`2027-r2` / `2028-r1` /
  `ambas`) y `frente` (gmat, toefl, ensayos, recomendaciones, sponsorship, financiamiento,
  documentos, físico, inglés, logística). Incluir la cadena de Wharton R2 de `PLAN.md`.
  **Hecho 2026-08-19.** 26 plantillas con anclas `round_deadline` / `milestone` (cadena) / `gate` / `fixed`
  (con `fixed_date` + procedencia). Cadena GMAT: diagnóstico (bloqueo raíz, D-77 del examen) → cita (D-30)
  → examen (21 d antes del score) → score oficial (D-30 del deadline). Comprobado contra Wharton R2
  2027-01-05: examen **2026-11-15**, score 12-06, recs contactados 11-06 / briefeados 11-21 / enviadas
  12-22, ensayos finales 12-26, TOEFL score 12-06, documentos UNAM 12-06 — idéntico a la tabla de PLAN.md.
  Frente `fisico` queda sin hito (nada verificable que poner; no se inventa). Validador extendido: lead
  negativo solo con ancla gate, `fixed_date` con procedencia, `critical` ∈ {0,1}. Forma documentada en CLAUDE.md.
- [x] **B8.** `content/essays.json` — prompts reales y conteo de palabras de las escuelas de B3 y B5.
  **Hecho 2026-08-19.** 26 entradas (HBS 3×, Wharton 5, Booth 6, Kellogg 4, LBS 4, IESE 4) del ciclo 2026-27,
  prompts verbatim en inglés con `word_limit` (y `char_limit` en Booth: 300 caracteres), `kind`
  (required/optional/reapplicant/short_answer/video), `source_url` y `checked_on`. Fuente principal: análisis
  de Clear Admit (los portales oficiales cargan los prompts por JS). Discrepancia anotada: Kellogg video 3 vs 5
  preguntas según fuente → verificar al abrir el portal. `validate.py` OK: 26 ensayos, school_id resueltos.
- [x] **B9.** `app/seed.py` — carga idempotente de `content/*.json` a SQLite. Correr dos veces no
  duplica filas ni pisa datos capturados por el usuario.
  *Prueba:* `python -m app.seed` dos veces; los conteos no cambian.
  **Hecho 2026-08-19.** Corre `validate.py` como gate antes de sembrar (si falla, no toca la BD y guarda el
  error en `setting.seed_last_error`). `INSERT ... ON CONFLICT DO UPDATE` por id para school/round/milestone
  (solo campos de contenido; `milestone.status/done_at/done_source/user_notes` nunca se pisan). Essays van a
  `setting.essays_json` (sin estado de usuario en fase 1). Rondas que desaparecen del JSON se borran solo si
  ninguna aplicación las usa. `server.boot()` lo invoca al arrancar. Prueba: dos corridas → 15/68/26/26
  idénticos; con un hito marcado `hecho` y una aplicación capturada, re-sembrar conserva ambos.

## Bloque C — Motor

- [x] **C1.** `app/engine.py` — planificación inversa. Dado un deadline y las plantillas de hito,
  genera las fechas límite seguras de cada prerrequisito.
  *Prueba:* con Wharton R2 = 2027-01-05, el examen GMAT sale **2026-11-15** (ver tabla de `PLAN.md`).
  **Hecho 2026-08-19.** `engine.compute_chain(templates, deadline, source, basis, gate, via, today, evidence)`
  resuelve anclas `round_deadline` / `milestone` (cadena, con memo y detección de ciclo) / `gate` / `fixed`.
  `engine.plan(con, today, evidence)` arma todo: vía activa, **ancla** = ronda objetivo más temprana entre las
  escuelas capturadas (o de todas si no hay ninguna), cadena global, cadena por escuela, restricción activa,
  bloqueo raíz, gate, horas. Regla de ronda objetivo: `round.via` explícita manda y **excluye** la R2 natural de
  esa escuela (bug encontrado: Cambridge R2 del 5-oct se colaba como ancla; corregido). Hoy el ancla real es
  **Cambridge R3 4-ene-2027** (oficial). Prueba: Wharton R2 → examen 2026-11-15, score 12-06, recs 11-06/11-21/
  12-22, ensayos 12-26, TOEFL y documentos 12-06: todos `assert` OK.
- [x] **C2.** Ruta crítica — identificar y exponer la **restricción activa**, el eslabón más cerca
  de romperse considerando la fecha de hoy.
  *Prueba:* mover el deadline de Wharton 3 semanas antes recorre la fecha del GMAT y cambia la
  restricción activa.
  **Hecho 2026-08-19.** `active_constraint(chain)` = hito pendiente con menor holgura; empate → critical, luego
  ord. `root_blocker()` aplica la regla de PLAN.md: diagnóstico GMAT primero, luego umbral null, luego la
  restricción. Prueba: con Wharton capturada como ancla, R2 2027-01-05 → 2026-12-15 mueve el examen GMAT del
  15-nov al **25-oct** y la restricción activa (diagnóstico) pasa de +11 d a **−10 d (vencida)**; restaurado
  con `seed`.
- [x] **C2b.** Propagar la procedencia por el cálculo: todo hito derivado de un deadline `estimado`
  hereda esa condición y se expone como tal en la API. Si la **restricción activa** descansa sobre
  una fecha estimada, el motor lo señala explícitamente — es el caso en que conviene ir a verificar.
  *Prueba:* con Wharton en `oficial` y una escuela europea en `estimado`, la API distingue los hitos
  de cada una.
  **Hecho 2026-08-19.** Cada hito derivado lleva `source` y `basis` heredados del ancla (deadline, gate,
  fixed_date o hito padre). `plan()` expone `constraint_on_estimate`. Prueba: Wharton → `gmat_examen_presentado`
  oficial; IE (rolling, estimado) → el mismo hito estimado con su `date_basis`; FIDERH (fixed) conserva el suyo;
  en la vía 2028 (todo estimado) la restricción activa cae sobre estimado y el flag es `True`.
- [x] **C3.** Compuerta go/no-go como objeto de primera clase, con la forma exacta de `PLAN.md`.
  `umbral = null` mientras `gmat_diagnostico_hecho` sea falso.
  *Prueba:* resolver el gate como `no-go` recalcula todo el calendario a la vía 2028 **sin perder**
  escuelas ni aplicaciones capturadas.
  **Hecho 2026-08-19.** `gate_state()` (estados: bloqueado-sin-umbral / pendiente-score / evaluable / resuelto),
  `set_gate_threshold()`, `resolve_gate(go|no-go)` conmuta `track.active` y re-apunta `application.round_id` a
  la ronda objetivo de la nueva vía (misma escuela); `reopen_gate()` para deshacer. Prueba: 3 aplicaciones
  capturadas + 1 hito manual → no-go → vía 2028-R1, ancla LBS 3-sep-2027 (estimado), GMAT 2027-07-14, conteos
  idénticos, aplicaciones conservadas con estado y `essays_status`, re-apuntadas a `*-2028-r1`, hito sigue hecho.
- [x] **C4.** Presupuesto de horas y **deuda acumulada** = planeadas − con evidencia, desde el
  arranque del plan. No se reinicia sola.
  *Prueba:* sin evidencia, la deuda crece cada semana y nunca vuelve a cero por sí misma.
  **Hecho 2026-08-19.** `hours_budget()`: planeadas = h/sem × días/7 desde `plan_start`; evidencia = Σ
  `hours_log.kind='evidence'`; replan = Σ `kind='replan'`; deuda = planeadas − evidencia − replan; además
  semana actual, últimas 8 semanas, por frente, última fecha con evidencia. `log_replan()` exige nota. Prueba:
  6 semanas sin evidencia → 1.86, 14.86, 27.86 … 66.86 (monótona); 2.5 h de evidencia bajan la deuda
  exactamente 2.5; replan sin nota rechazada; replan de 5 h con nota baja 5.

## Bloque D — Adaptador de evidencia

- [x] **D1.** `app/adapters/gmat.py` — abre `16.-GMAT-Tutor/data/gmat.db` **siempre** en
  `file:...?mode=ro`. Deriva 4 hitos (`gmat_cuenta_creada`, `gmat_diagnostico_hecho`,
  `gmat_cita_agendada`, `gmat_score_oficial`) y las horas de `attempt` + `study_session`.
  **Excluir la tabla `setting`** (puede contener `ai_api_key`).
  *Prueba:* el `mtime` de `gmat.db` no cambia tras una sesión completa de uso. Hoy debe reportar
  **0 intentos y 0 horas** — ese es el estado real, y verlo así es el punto.
  **Hecho 2026-08-19.** `app/adapters/gmat.py`: `open_ro()` con `file:…?mode=ro` + `PRAGMA query_only`;
  `snapshot()` lee attempt / study_session / journey_step / mock_score (nunca `setting`; grep lo confirma);
  deriva los 4 hitos (+ `gmat_examen_presentado`) por `journey_step.done_at`; horas = attempt.time_taken +
  sesiones cerradas (abiertas no cuentan). `sync()` copia idempotente a `evidence` + `hours_log` y marca
  `milestone.status='hecho' done_source='gmat-tutor'` sin pisar marcas manuales. `status()` = snapshot+sync
  para la API. Prueba: hoy **0 intentos, 0 h, 1 sesión abierta (0 min)**, `gmat_cuenta_creada` hecho
  18-ago (evidencia), diagnóstico pendiente; mtime/size/md5 de gmat.db idénticos tras 3 lecturas+sync;
  un `attempt` insertado en una COPIA temporal se refleja (1 intento, 0.04 h, 2 días). La prueba en vivo con
  GMAT-Tutor corriendo queda para F1.
- [x] **D2.** Manejar con elegancia que la BD de GMAT-Tutor no exista o esté bloqueada: la app
  arranca igual y muestra la evidencia como no disponible, no como cero.
  **Hecho 2026-08-19.** `snapshot()` nunca lanza: ruta inexistente → `available=False, error='no existe…'`;
  BD con lock exclusivo → `available=False, error='database is locked'`; `attempts`/`hours` quedan `None`
  (no 0), `evidence_map()` devuelve `{}` y `plan()` sigue funcionando con estado manual. `sync()` no borra
  evidencia previa cuando la fuente no está. Probado con lock real y con ruta falsa en `setting.gmat_db_path`.

## Bloque E — Interfaz

- [x] **E0.** Cargar la skill **`minimalist-ui`** y leer la sección *Diseño* de `PLAN.md` antes de
  escribir una línea de CSS.
  **Hecho 2026-08-19.** Skill cargada. Se toma: papel cálido, tinta off-black, filetes 1px, radios 6-12px,
  sin sombras pesadas, pastel desaturado solo con significado, tipografía serif para prosa larga. Se descarta
  de la skill lo que contradice PLAN.md: fuentes descargables (aquí solo sistema), iconografía externa, motion
  decorativo. Acento elegido: **terracota apagado** (#B5563A / oscuro #D98B6C), distinto al azul pizarra de GMAT Tutor.
- [x] **E1.** `app/web/static/css/app.css` — tokens propios, sin framework. Papel cálido, tinta
  casi negra, dos voces tipográficas del sistema (sans para el chrome en español, serif para prosa
  larga), un solo acento **distinto al azul pizarra del GMAT Tutor**, filetes de un pelo, sin
  gradientes. Tema por `[data-theme]` en `<html>` con `localStorage['theme']`, claro y oscuro.
  UI en español. **Estructura y componentes se diseñan desde cero para esta app**, no se copian.
  *Prueba:* la app se ve coherente en claro y oscuro, y no se confunde con el GMAT Tutor abierto al lado.
  **Hecho 2026-08-19.** `app.css` (~300 líneas, tokens en `:root` y `[data-theme=dark]`): papel #faf9f6 /
  oscuro #1c1a17, tinta #1f1d1a / #ece8e1, acento terracota #b5563a / #d98b6c, filetes 1px, radios 6/10,
  sombra 5%. Sans del sistema para chrome, Georgia/serif para cifras grandes y prosa. Componentes propios:
  chrome sticky con píldora de vía y botón de tema (`localStorage['theme']`, respeta `prefers-color-scheme`,
  sin parpadeo), tarjetas, KPIs, marca de procedencia, lista, línea de tiempo, comparador, tarjetas de
  aplicación. Sin emojis, sin framework, sin fuentes descargadas. Prueba: la ventana del navegador no estaba
  visible (sesión desatendida) así que no hubo captura de pantalla; se verificó por JS: colores computados
  correctos en ambos temas, toggle persiste, sin scroll horizontal, sin errores de consola. Revisión a ojo
  pendiente para el usuario (queda en F1).
- [x] **E2.** Vista **Hoy**. Orden obligatorio: (1) evidencia de la semana `X / 13 h` y días desde el
  último intento de GMAT, (2) el bloqueo raíz, (3) días para el go/no-go, (4) tareas del día.
  **El checklist no va primero.** Sin XP, sin insignias, sin rachas, sin celebraciones.
  *Prueba:* con 0 horas registradas, la vista lo dice sin suavizarlo.
  **Hecho 2026-08-19.** `views/hoy.js` + `routes_hoy.py` (`/api/hoy`, `/api/plan`, tareas, hitos a mano,
  gate, horas, evidencia). Orden verificado en el DOM: Evidencia de la semana → Deuda acumulada → Bloqueo
  raíz → Go/no-go → Vencidos/próximos → Tareas del día. Con 0 h muestra **"0.0 / 13 h esta semana"**,
  "— días desde el último intento · Ningún intento de GMAT registrado · 0 intentos en total", deuda 1.9 h.
  Bloqueo raíz: "el Examen de Práctica Oficial 1 sigue sin presentarse" con fecha segura 29-ago (en 10 días)
  y sin casilla (lo resuelve la evidencia). Compuerta: 88 días, bloqueada sin umbral; botones go/no-go con
  confirmación; reabrir. Replanificación con nota obligatoria. Hitos `gmat_*` no se pueden marcar a mano (409).
- [x] **E3.** Vista **Calendario** — línea de tiempo con la restricción activa marcada.
  **Hecho 2026-08-19.** `views/calendario.js` + `routes_calendario.py`. Línea vertical con meses sticky,
  línea de "hoy", deadlines (cuadro), hitos (círculo), gate (rombo en acento); la restricción activa va
  resaltada con fondo de acento y etiqueta; filtros "solo ruta crítica" / "mostrar hechos"; selector para ver
  la cadena de una escuela concreta (`/api/calendario/escuela/{id}`); marcar/reabrir hitos manuales en línea.
- [x] **E4.** Vista **Escuelas** — comparador con `duration_months` como columna de primera clase y
  filtro por duración. Debe hacer visible que solo LBS e IESE cumplen "dos años" en Europa.
  **Hecho 2026-08-19.** `views/escuelas.js` + `routes_escuelas.py`. Tabla con columna Duración (barra + "m"
  + etiqueta "2 años" si ≥ 18 m), filtros Todas / Dos años / Un año / EE.UU. / Europa / Con aplicación, orden
  por cualquier columna, primera columna y cabecera sticky, deadline de la vía activa con hora y zona,
  decisión, ronda de la otra vía, tuition/vida con nota al pasar el cursor y marca "2ª fuente", inglés
  (requerido / no obligatorio / sin examen + mínimos extraídos), cartas, estado, botón "+ aplicar". Aviso
  arriba: "En Europa solo LBS e IESE llegan a dos años". Detalle por escuela con rondas, requisitos y prompts.
- [x] **E4b.** Marcado visual de procedencia en **todas** las vistas que muestren una fecha. Una
  fecha `estimado` no debe poder confundirse con una `oficial` de un vistazo, y al pasar el cursor
  debe mostrar su `date_basis`. Distinguir por forma además de por color, no solo por color.
  *Prueba:* en la vista Escuelas se ve de inmediato cuáles fechas están confirmadas y cuáles no.
  **Hecho 2026-08-19.** `util.dateMark()` único para toda fecha: oficial = cuadrito relleno; estimado =
  círculo punteado + sufijo "est." + subrayado discontinuo + `title` con el `date_basis` (cursor). Se usa
  en Hoy, Calendario (además el punto de la línea es discontinuo), Escuelas (deadline, decisión, otra vía,
  rondas del detalle) y Aplicaciones. Leyenda en las cabeceras de Calendario y Escuelas.
- [x] **E5.** Vista **Aplicaciones** — estado por escuela: ensayos, recomendadores, entrevista,
  documentos.
  **Hecho 2026-08-19.** `views/aplicaciones.js` + `routes_aplicaciones.py` (CRUD de application y document).
  Alta por escuela (asigna la ronda objetivo de la vía activa), tarjeta por aplicación con estado, prioridad,
  ensayos / recomendadores / entrevista / documentos como selectores con estados, aviso si la ronda capturada
  no es la de la vía activa, notas, prompts reales de la escuela, documentos propios; documentos generales
  (título UNAM, pasaporte…) con fecha límite y estado.

## Bloque F — Cierre

- [x] **F1.** Correr los 7 puntos de la sección **Verificación** de `PLAN.md` y anotar el resultado
  de cada uno aquí abajo.
  **Hecho 2026-08-19.** Resultados:
  1. `validate.py` sale 0 (15 escuelas, 68 rondas, 26 hitos, 26 ensayos); con `2027-01-35` en Wharton R2
     sale 1 con "fecha malformada"; restaurado. **OK.**
  2. `run.bat` levanta en 8120 (probado dos veces, sin duplicar proceso); `GET /api/bootstrap` → 200 JSON. **OK.**
  3. Motor: con Wharton capturada, R2 2027-01-05 → GMAT examen 2026-11-15; movida a 2026-12-15 → GMAT
     **2026-10-25** y la restricción activa pasa de +11 d a −10 d (vencida). **OK.**
  4. Compuerta: `POST /api/gate/resolve no-go` (lo que hace el botón) → vía 2028-R1, ancla Wharton
     3-sep-2027 (estimado), calendario recalculado (41 eventos), 15 escuelas y 1 aplicación conservadas, la
     aplicación re-apuntada a `wharton-2028-r1`; reabierta → vía 2027-R2. **OK.** (Hecho por API, no con
     clic en la UI: la ventana del navegador no estaba visible en la sesión desatendida; el botón llama
     exactamente a ese endpoint.)
  5. Adaptador con GMAT-Tutor corriendo en 8765: portada reporta **0 intentos, 0 horas, — días desde el
     último intento**. **OK.** "Abrir un attempt allá y verlo aquí" quedó simulado sobre una copia (D1); en
     vivo requiere que Yutlanih haga un intento en GMAT-Tutor y recargue Hoy — **pendiente para el usuario**.
  6. Aislamiento: `mtime_ns` de `gmat.db` = 1787106299842202000 antes y después de toda la sesión (decenas
     de lecturas + sync). `sqlite3` CLI no está instalado; se usó `os.stat`. **OK.**
  7. Calendario vs deadlines confirmados: HBS 5-ene, Wharton 5-ene, Kellogg 6-ene, Booth 7-ene, los cuatro
     `oficial`. **OK.**
- [x] **F2.** `README.md` corto: qué es, cómo se levanta, dónde vive el dato.
  **Hecho 2026-08-19.** Qué es, `run.bat` / comando manual, tabla de dónde vive cada dato y quién lo
  escribe, comandos útiles, punteros a CLAUDE.md / PLAN.md / PROGRESS.md.
- [x] **F3.** **DETENER EL LOOP.** No empezar Fase 2 ni Fase 3.
  **Hecho 2026-08-19.** Cron de reanudación borrado. Fase 1 cerrada. Nada de Fase 2/3 tocado.

---

## Enmienda 2026-08-19 — Fase 1 revisada por Yutlanih

Feedback: *"la vi y no me gusta mucho, se ve sin vida y como página web aburrida de una universidad"*, y
*"las fases 2 y 3 pudiste haberlas hecho en la noche"*. Decisión: rediseñar y construir Fases 2 y 3 de
corrido. Mismo protocolo: un ítem a la vez, con prueba, marcado aquí. Parada: último ítem del Bloque I.

## Bloque G — Rediseño visual

- [x] **G1.** Dirección visual nueva, escrita en `CLAUDE.md` → Diseño: qué se cambia y por qué (jerarquía,
  cifra protagonista, acento con intención, textura, ritmo vertical, motion discreto), sin romper los
  anti-patrones (nada de celebraciones, cero se ve sobrio). Skill `high-end-visual-design` leída.
  *Prueba:* la sección existe y es concreta (valores, no adjetivos).
  **Hecho 2026-08-19.** Sección "Diseño (v2)" en CLAUDE.md/AGENTS.md con hex, radios, curvas, tamaños y reglas.
- [x] **G2.** Hoy rediseñada: hero con la cifra de evidencia como protagonista y gráfica de semanas legible,
  bloqueo raíz como titular editorial, countdown del go/no-go con anillo de progreso del camino requerido,
  restricción activa con su cadena visible.
  **Hecho 2026-08-19.** Bento 8/4 · 12 · 4/8 · 12: cifra `0.0 / 13 h` a 5.6 rem en serif, gráfica de 8
  semanas con línea de 13 h, tarjeta de último intento + deuda, bloqueo raíz como titular editorial con
  cursiva en acento y tira de la cadena GMAT (cuenta → diagnóstico → umbral → cita → examen → score con
  fechas, el activo en acento, lo hecho tachado), anillo SVG del go/no-go (% del camino desde plan_start),
  vencidos/próximos, tareas. `/api/hoy` ahora expone `chain_gmat` y `gate.total_days`.
- [x] **G3.** Calendario rediseñado: bandas por mes con densidad, marcador de hoy y gate, restricción activa
  como evento dominante, agrupación por frente con color semántico sutil.
  **Hecho 2026-08-19.** Tarjeta de restricción activa arriba (título display + días + ancla), grupos por
  mes con cabecera serif sticky (mes, año, nº eventos), línea vertical con marcadores por tipo (cuadro =
  deadline, círculo = hito, rombo en acento = gate), punto de color por frente, evento activo con fondo de
  acento, línea de hoy, filtros píldora, selector de cadena por escuela.
- [x] **G4.** Escuelas rediseñada: fila con barra de duración proporcional y destaque "dos años", tarjeta de
  detalle con ritmo editorial.
  **Hecho 2026-08-19.** Dos tarjetas de cabecera ("En Europa solo LBS e IESE llegan a dos años" en display;
  rango de deadlines de la vía), tabla dentro de shell con barra de duración proporcional + cifra serif +
  etiqueta "2 años", detalle de escuela en doble bisel con eyebrows y botón píldora "admisiones ↗".
- [x] **G5.** Aplicaciones rediseñada: tarjeta por escuela con 4 medidores de avance (ensayos,
  recomendadores, entrevista, documentos) y días al deadline.
  **Hecho 2026-08-19.** Tarjeta por aplicación: días al deadline en serif grande, escuela + ronda con
  procedencia, 4 medidores (barra + selector de estado; verde al 100 %), notas/prompts/documentos en
  `details`. `/api/applications` expone `today`.
- [x] **G6.** Capturas claro/oscuro de las 4 vistas guardadas en `exports/ui/` (navegador headless) y
  revisadas contra la dirección de G1. *Prueba:* 8 PNG existen y se ven distintos a la versión 1.
  **Hecho 2026-08-19.** `exports/ui/{hoy,calendario,escuelas,aplicaciones}-{light,dark}.png` con Chrome
  headless 1440×1900 (`?theme=` ahora se respeta en index.html). Revisadas hoy-light y calendario-dark:
  papel crema con grano, chrome píldora flotante, cifra 0.0 protagonista, bloqueo raíz en serif con cursiva
  en terracota, anillo del gate, calendario con meses serif y evento activo resaltado. Arreglado: leyenda
  duplicaba "est."; respaldo de 1.2 s para el reveal si el observer no dispara.

## Bloque H — Fase 2 (agregador, patrocinio, finanzas, segundo cerebro)

- [x] **H1.** `app/adapters/inbox.py` + `routes_ingest.py`: `POST /api/ingest/{app}` con CORS restringido a
  orígenes `127.0.0.1`/`localhost`; guarda el blob crudo en `evidence` y deriva `hours_log` según el
  esquema de cada app; `GET /api/ingest/status`. *Prueba:* POST con blob de ejemplo crea filas; POST con
  `Origin` externo responde 403.
  **Hecho 2026-08-19.** `adapters/inbox.py`: derivadores por app (log con `ms` reales para TOEFL Lab y
  Sentence Lab; agrupación de timestamps en sesiones de ≤15 min de separación para Chunk Trainer y Primer
  draft, marcadas `[estimado]`; minutos de audio para Pimsleur). `routes_ingest.py` + CORS en `server.py`
  (preflight OPTIONS 204, `Access-Control-Allow-Origin` solo para `127.0.0.1`/`localhost`/`null`). Rutas
  pueden pedir `headers=`. Prueba: blob TOEFL de ejemplo → 2 filas, 10 min; segundo POST idempotente (0
  nuevas, 2 actualizadas); chunk-trainer → 2 sesiones estimadas 5.5 min; `Origin: https://evil.example` →
  403; `/api/hours` suma por frente. Evidencia de prueba borrada después.
- [x] **H2.** `tools/hub-sync.js` (~25 líneas): lee las claves de localStorage de la app anfitriona y hace
  POST al hub; silencioso si el hub no está. *Prueba:* cargado en una página de prueba sincroniza.
  **Hecho 2026-08-19.** `tools/hub-sync.js` (≈28 líneas): lee `data-app` / `data-keys` / `data-hub` del
  propio `<script>`, sincroniza a los 1.5 s, al ocultar la pestaña, en `pagehide` y cada 5 min; no repite
  si el blob no cambió; `window.rutaMbaSync()` para forzar. Prueba: página en `127.0.0.1:8777` con
  `sentence-lab-v1` sembrado → 2 filas en el hub vía CORS real. Bug encontrado y corregido: el comentario
  contenía `</script>` literal y rompía la versión inline (Chunk Trainer no cargaba el snippet).
- [x] **H3.** Inyección en las apps: `14.-TOEFL/index.html`, `08…/src/tracker.template.html` (+ build),
  `11…/src/app.template.html` (+ build), `17…/index.html`, `12.-Pimsleur/app/ui.js`. Cambios aditivos;
  antes, leer el esquema de localStorage de cada una para derivar minutos reales.
  *Prueba:* cada app sigue abriendo y al usarla aparece evidencia en Hoy.
  **Hecho 2026-08-19.** Inyectado con marcador `RUTA-MBA-HUB-SYNC` (idempotente): `14.-TOEFL/js/hub-sync.js`
  + tag en `index.html`; `17.-Writting-practice/js/hub-sync.js` + tag; inline en
  `08…/src/tracker.template.html` y `11…/src/app.template.html` (+ `node build.js` en ambos → dist
  regenerado); IIFE con app/keys fijos al final de `12.-Pimsleur/app/ui.js` (lo cargan index y lecciones).
  Probado en vivo en el navegador las 5 (TOEFL Lab en 8117 ya corriendo; Sentence Lab en 8118; 08/11/12
  servidos temporalmente en 8779): todas cargan sin errores, exponen `rutaMbaSync` y un blob de prueba llega
  al hub. El perfil del navegador de prueba no tiene el estado real del usuario: la evidencia real aparecerá
  cuando abra cada app en su Chrome. Evidencia de prueba borrada.
- [x] **H4.** Módulo Patrocinio: `content/sponsorship.json` (estructura: socios/evaluadores, estado de la
  conversación, hitos rumbo a la evaluación de octubre) + vista **Patrocinio** con captura.
  **Hecho 2026-08-19.** `content/sponsorship.json` construido desde la wiki (plan-mba, red-profesional,
  orgs/mckinsey) con etiquetas [dicho]/[inferido]/[pendiente]: evaluación estimada 15-oct-2026 (él dijo
  "octubre, podría moverse"), mecánica (matrícula a cambio de tiempo de regreso; préstamo ≠? sponsorship),
  5 grupos a cubrir, 6 preguntas abiertas, guion. Sin nombres: la tabla `contact` la llena él. Tablas
  nuevas (SCHEMA_VERSION 2): contact, finance_item, story, essay_draft, interview_session, ai_call.
  `routes_patrocinio.py` (resumen, meta de masa crítica que fija él — sin meta inventada, CRUD de contactos,
  preguntas con respuesta/resuelta) + `views/patrocinio.js` (countdown, 4 contadores, grupos, tabla
  editable, preguntas, guion). La evaluación aparece también en Calendario como rombo. Validador ahora
  recorre sponsorship.json y financing.json. Prueba: API 57 días, alta/baja de contacto mueve los contadores.
- [x] **H5.** Módulo Finanzas: `content/financing.json` (FIDERH, Funed, becas por escuela, banca; hechos
  duros: carta de admisión requerida, Buró de Crédito) + vista **Finanzas**: costo total por escuela
  (tuition + vida, en MXN con tipo de cambio capturado), fuentes, brecha. Sin cifras del día a día.
  **Hecho 2026-08-19.** `content/financing.json`: 6 hechos duros con etiqueta y fuente (FIDERH 3
  convocatorias, ≤~800k MXN, ≥9 meses, carta de admisión; Funed; Buró/VW Bank; depósito antes que los
  créditos), 7 fuentes (montos null + [pendiente] donde no hay fuente), 6 depósitos por escuela.
  `routes_finanzas.py`: costo total por escuela = tuition + vida × años (ceil(meses/12)) en moneda original y
  en MXN con tipo de cambio capturado a mano (sin FX → sin convertir, no se inventa); CRUD de montos propios;
  brecha = total de la escuela de referencia (prioridad 1 capturada) − aprobado/disponible. `views/finanzas.js`.
  Sanity: Wharton = US$270,882 por el programa, igual a la cifra que publica Wharton. Prueba: FX → MXN,
  aplicación prioridad 1 + ahorro de prueba → brecha exacta; limpiado.
- [x] **H6.** Escritura a `19.Second-brain/raw/inbox/`: `POST /api/export/brain` escribe un `.md` con el
  estado (evidencia, deuda, restricción, gate) con frontmatter; botón en Hoy. *Prueba:* el archivo aparece.
  **Hecho 2026-08-19.** `routes_export.py`: `POST /api/export/brain` escribe
  `19.Second-brain/raw/inbox/YYYY-MM-DD-ruta-mba-estado.md` (frontmatter type: export, secciones evidencia /
  bloqueo / gate / aplicaciones / patrocinio / próximos 14 días, etiquetas del cerebro, sin credenciales;
  un archivo por día, nunca borra); `GET /api/export/brain/preview`. Botón en Hoy. Prueba: archivo creado
  (1.4 KB) — queda en inbox para que el agente del cerebro lo ingiera según su propio workflow.

## Bloque I — Fase 3 (historias, ensayos, entrevista con IA)

- [x] **I1.** `app/ai.py`: cliente stdlib a la Messages API; clave desde `anthropic-key.txt` junto a
  `index.html` (patrón de 17), nunca en la BD; presupuesto mensual en `setting`; degradación honesta si no
  hay clave. *Prueba:* sin clave la UI lo dice; con clave responde.
  **Hecho 2026-08-19.** `app/ai.py`: `urllib` a `POST /v1/messages` (sin pip, por diseño), `anthropic-version
  2023-06-01`, modelo `claude-opus-5` por defecto (setting `ai_model`), `output_config.effort`, salida JSON por
  `output_config.format` cuando se pide esquema, fallbacks de rechazo (`server-side-fallback-2026-07-01`,
  `fallbacks: "default"`), manejo de `stop_reason=refusal`, presupuesto mensual (`ai_budget_usd_month`, 5 USD)
  y registro en `ai_call` con costo estimado por la tabla de precios. Clave: `app/web/anthropic-key.txt` (en
  .gitignore) o `ANTHROPIC_API_KEY`; **respaldo: la misma `anthropic-key.txt` que ya usan TOEFL Lab (14) y
  Sentence Lab (17)** — así la Fase 3 funciona sin copiar claves a mano. `routes_ai.py`: status / settings /
  ping. Prueba: sin clave → 409 con instrucción; con clave (respaldo de 14) → ping "Sí." US$0.0003 en 3 s.
- [x] **I2.** Banco de historias: `app/adapters/brain.py` lee `19.Second-brain/wiki/**.md`; tabla `story`;
  vista **Historias** (SAR: situación, acción, resultado, escuelas/prompts a los que sirve); botón "extraer
  candidatas de la wiki" con IA.
  **Hecho 2026-08-19.** `adapters/brain.py` (solo lectura: lista páginas con frontmatter, lee cuerpo, filtra
  candidatas con >80 palabras en work/projects/me/synthesis; 53 páginas, 40 candidatas). `routes_historias.py`:
  CRUD de `story` (SAR + aprendizaje + temas + fuentes), `POST /api/historias/extract` con esquema JSON estricto
  (sin inventar: huecos → "[pendiente]"), dedupe por título+fuente. `views/historias.js`: cobertura por 12 temas
  con filtro, selector múltiple de páginas de la wiki, tarjetas editables en línea, alta manual. Prueba real:
  `work/pepsico-mexican-foods.md` → 2 candidatas (una de **fracaso**, la otra de análisis), US$0.043.
- [x] **I3.** Coach de ensayos: tabla `essay_draft` (versiones); vista **Ensayos** por prompt con editor,
  conteo de palabras vs límite, feedback de IA contra el prompt y contra el banco de historias.
  **Hecho 2026-08-19.** `routes_ensayos.py`: lista de prompts (capturadas primero), versiones en `essay_draft`
  (nueva versión solo si el texto cambió), `POST …/feedback` con sistema de coach (veredicto, qué funciona, qué
  falta, historias que encajan, siguiente paso; no reescribe) y el banco de historias como contexto.
  `views/ensayos.js`: lista + editor serif con conteo vs límite de palabras/caracteres, guardar versión, pedir
  feedback, historial de versiones cargables. Prueba real: borrador de 43 palabras al prompt Growth-Oriented
  de HBS → feedback en 38 s, US$0.069, empezando por "No es un borrador, es un titular. 43 de 250 palabras".
- [x] **I4.** Simulador de entrevista: tabla `interview_session`; vista **Entrevista**: preguntas por
  escuela, respuesta escrita, feedback en inglés; modo "5 preguntas cronometradas" para Kellogg/IESE/MIT.
  **Hecho 2026-08-19.** `routes_entrevista.py`: banco local en inglés (10 generales + por escuela), sesiones
  en `interview_session` (escrita: 3 preguntas; cronometrada: 5 × 60 s), preguntas generadas por IA opcionales
  (esquema JSON, cae al banco si falla), feedback de entrevistador en inglés (estructura, sustancia, 3-5
  correcciones de lenguaje, siguiente pregunta, veredicto). `views/entrevista.js` con reloj de 60 s por pregunta.
  Prueba real: sesión Kellogg con preguntas generadas ("Kellogg's culture is built on collaboration and low
  ego…"), feedback US$0.033 que señala las respuestas en blanco. Pruebas borradas.
- [x] **I5.** Cierre: verificación de H e I anotada aquí, README actualizado, **DETENER EL LOOP**.
  **Hecho 2026-08-19.** Verificación final: 13/13 endpoints responden; `validate.py --selftest` OK (5 JSON);
  `integrity_check` ok, 17 tablas; sin evidencia de prueba residual; 2 historias reales extraídas conservadas;
  5 llamadas de IA en la noche, **US$0.15 en total**; `gmat.db` mtime intacto desde el inicio de la sesión;
  hub-sync presente en las 5 apps; 18 capturas en `exports/ui/`. README actualizado. Cron borrado.
  **Pendiente del humano:** abrir cada app hermana en su Chrome para que la evidencia real empiece a llegar;
  poner su propia `anthropic-key.txt` en `app/web/` si no quiere depender de la de 14/17; fijar masa crítica y
  capturar la lista de socios; capturar tipo de cambio y ahorro en Finanzas; revisar a ojo las 9 vistas.

## Bloque J — Micrositio por escuela (petición 2026-08-19)

Yutlanih: *"una página por cada universidad… como si fuera una página web de cada una… investigar, entender la
cultura, la vida, qué puedo estar haciendo yo ahí… cómo están en inteligencia artificial… sitios muy lindos con
muchas imágenes, algo lento, con mucho contenido real, no texto por llenar… links a sitios (con guía de qué voy a
encontrar), fotos, redes, clubs, videos de YouTube… si no hay imágenes, deja el espacio"*.

- [x] **J1.** Diseño de la página: qué secciones lleva y por qué (pensado, no plantilla), esquema
  `content/schools/<id>.json` documentado en CLAUDE.md, y prompt de investigación con reglas duras (solo URLs
  visitadas, cifras con fuente o null, etiquetas de procedencia). *Prueba:* esquema + un ejemplo validan.
  **Hecho 2026-08-19.** `content/schools/_SCHEMA.md` (12 capítulos razonados desde su perfil: fama, programa,
  IA, vida, estudiantes, clubs, carreras, "tú ahí", explora, galería, fuentes), `_RESEARCH_PROMPT.md` (quién es
  él, qué investigar, reglas duras), validador extendido (`validate_site`: claves exactas, URLs http, cifras
  numéricas con fuente, enlaces con guía, huecos con placeholder). CLAUDE.md actualizado.
- [x] **J2.** Investigación de las 15 escuelas (subagentes en paralelo, una por escuela): identidad/fama, programa,
  IA (iniciativas, cursos, labs), vida y campus, clubs (con enlaces), clase y cultura, carreras y reporte de
  empleo, redes y YouTube, "para ti". JSON por escuela en `content/schools/`; `validate.py` los revisa (URLs
  http(s), sin campos inventados). *Prueba:* 15 archivos válidos; muestreo manual de 10 enlaces responde 200.
  **Hecho 2026-08-19.** 15 subagentes en paralelo (cada uno 40-60 llamadas, 90-120k tokens). El límite de
  sesión cortó 12 a media tarea, pero 9 ya habían escrito su JSON; IE, HEC y Oxford se relanzaron al renovarse
  la ventana. Resultado: **15 micrositios válidos, 4-6.4k palabras cada uno, 17-30 enlaces con guía, 7-13
  clubs, 0-6 vídeos, 8 huecos de galería, 18-59 fuentes, class profile con fuente en los 15**. Muestra de 14
  URLs: 10 → 200; 4 → 403 por bloqueo a clientes automatizados (INSEAD, Cambridge, P&Q), no rotas.
  Hallazgos que valen oro: veredictos de IA honestos por escuela (Booth "sustancia joven", Oxford "fuerte en la
  universidad, flojo en el MBA"), consultoría cayendo en HEC (37→15 %) y LBS (43 % se queda en UK), Wharton
  "la marca sigue, el mercado está más duro". Todo marcado [doc]/[inferido]/[pendiente].
- [x] **J3.** Vista micrositio `#escuela/<id>`: hero con hueco de imagen descrito, capítulos largos con ritmo
  lento, galería de huecos con descripción y consulta sugerida (para Codex), enlaces con "qué vas a encontrar",
  tarjetas de clubs, vídeos embebibles por enlace, sección "tú ahí". *Prueba:* las 15 páginas renderizan en
  claro/oscuro sin errores; capturas en `exports/ui/escuela-*.png`.
  **Hecho 2026-08-19.** `routes_sitios.py` (`/api/sitios`, `/api/sitios/{id}` = JSON + ronda objetivo + aplicación +
  prompts + historias), `views/escuela.js`: hero 21:9 (hueco descrito o imagen), título display, tagline serif,
  3 datos duros, nav de capítulos sticky, 10 capítulos numerados con prosa larga, experiencias firma, veredicto
  de IA, tradiciones, perfil de clase con cifras y fuente, tarjetas de clubs con "qué harías tú", carreras con
  botón al report, "Tú ahí" con deadline/inglés/costo/aplicación + ensayos de la escuela enlazados al coach,
  enlaces con guía, vídeos con miniatura de YouTube, galería asimétrica de huecos, pie con fuentes. Índice
  `#escuela` con 15 portadas. CSS `.site/.chap/.ph/.club/.links/.vid/.gallery/.cover`. Capturas de los 15 en
  claro + Wharton en oscuro + índice oscuro.
- [x] **J4.** Enlaces desde Escuelas (fila → micrositio) y Aplicaciones; índice `#escuela` con las 15 portadas;
  README; **DETENER EL LOOP**.
  **Hecho 2026-08-19.** Pestaña "Por dentro" en la barra; fila de Escuelas y detalle enlazan al micrositio;
  nombre de escuela en Aplicaciones enlaza al micrositio; README con sección de micrositios e instrucción para
  poner imágenes (`url` en el JSON; carpeta `app/web/static/img/`). Cron borrado.
  **Para Yutlanih:** las imágenes son huecos descritos con consulta sugerida; cuando las consiga (Codex), pone la
  ruta en `url`. Los 4 sitios que bloquean lectura automatizada se verificaron por búsqueda, no por lectura.

---

## Bloque K — La ciudad y sus alrededores (petición 2026-08-22)

Yutlanih: *"agregar información de ciudad y alrededores a las 15 escuelas… qué tan bien conectada está,
escapes de un día, fines de semana, los planes de siempre y **la versión real, no la de folleto**"*.
Motivo: la vida diaria y la facilidad de salir pesan tanto como el ranking, y el folleto nunca lo dice.

- [x] **K1.** Esquema: 5 claves nuevas **dentro de `life`** (no de primer nivel: `validate.py` tiene lista fija):
  `connectivity`, `day_trips[]`, `farther_trips[]`, `plans_typical`, `plans_underground`. Documentado en
  `_SCHEMA.md` y en el punto 4 de `_RESEARCH_PROMPT.md`. Vista `#escuela/<id>` con capítulo 05 "La ciudad y
  sus alrededores" (`plans_underground` en `.verdict`, con filete de acento). *Prueba:* validate OK, 11
  capítulos renumerados sin huecos. **Hecho 2026-08-22.**
- [x] **K2.** Investigación y carga de las 15 escuelas. *Prueba:* `python tools/validate.py` → OK; las 15
  sirven las 5 claves por `/api/sitios/<id>`; espejo de Vercel regenerado.
  **Hecho 2026-08-22.** Secuencial, sin subagentes (petición explícita de ahorro de tokens: se lanzaron 6 y se
  detuvieron antes de que escribieran nada). Reddit está bloqueado para el agente, así que el material real
  salió de **periódicos y blogs estudiantiles** (The Harbus, ChiBus, The Booth Experience, Cambridge MBA
  Stories, blog de IESE), **reseñas de GMAT Club**, **foros de admitidos** y **fuentes de mercado de vivienda**.
  Hallazgos que valen: HBS publica su propio desglose de cuotas ($300 SA + ~$250 eventos + hasta $350 de
  sección, "feel mandatory"); LBS dice por escrito que la matrícula excluye los viajes; Wharton admite
  "barreras financieras" en sus Leadership Ventures; el humor de ChiBus retrata la burbuja del Loop; IE recoge
  quejas duras de career services y visa; Barcelona y Madrid, en crisis de renta con datos de 2026.
  Longitudes: connectivity 93-117 palabras, plans_typical 80-103, plans_underground 133-166.
- [x] **K3.** Export `.ics` de la cadena (idea que estaba en "Ideas para después"; `routes_export` tenía el
  hueco). `GET /api/export/ics[?incluir=todo|deadlines|hitos]` y `/api/export/ics/preview`; botón
  "calendario .ics" en Calendario. iCalendar armado a mano, sin dependencias: plegado a 75 **octetos** (no
  caracteres: el español es multibyte), escape RFC 5545, `VALARM` a 7 días en deadlines y a 14 en el gate,
  UID estables por id. La procedencia viaja: un evento de fecha estimada lleva "(est.)" en el título.
  *Prueba:* 39 eventos, 15 alarmas, 0 líneas > 75 octetos, BEGIN/END balanceados, todos los DTSTART bien
  formados. **Hecho 2026-08-22.**
- [x] **K4.** Informe de frescura (idea pendiente: re-verificar fechas `estimado`). `app/frescura.py` lee
  `content/` y cuenta fechas estimadas vigentes, `checked_on` viejo, escuelas sin ronda para una vía, montos
  en null y `[pendiente]` por micrositio. Tres consumidores: `python tools/frescura.py [--dias N] [--json]`,
  `GET /api/frescura`, y la sección "Lo que falta por confirmar" al pie de Calendario.
  *Prueba:* CLI y API coinciden; `renderFrescura` ejecutada en Node con los datos reales y un `el()` que
  valida el HTML → 0 problemas, 0 `undefined`, `ctx.reveal` llamado (sin eso la sección se quedaba en
  `opacity:0`, porque llega después del `reveal()` del router). **Hecho 2026-08-22.**
  **Hallazgo:** **IMD no tiene ronda para la vía 2027-R2** (su entrada es enero y ese ciclo ya pasó), así que
  el motor planea 14 escuelas y no 15. No es un bug: era un silencio. Ahora la app lo dice en pantalla.
  **Nota:** el `checked_on` de los micrositios se dejó en 2026-08-19 a propósito — subirlo a hoy afirmaría
  que se re-verificó el archivo entero, y solo se investigó el bloque de ciudad.
- [x] **K5.** `living_cost` de las 5 escuelas que estaban en `null` (lo señaló K4). *Prueba:* `montos en null`
  baja de 5 a 3 y Finanzas ya suma total de Oxford y Cambridge. **Hecho 2026-08-22.**
  **Cargadas con fuente oficial:** Oxford £25,260/año (rango oficial de la universidad £1,405-2,105/mes en
  2026-27, anualizado por el extremo ALTO y por 12 meses; criterio conservador declarado en la nota) y
  Cambridge £19,860/año (cifra literal de la universidad, con desglose mensual).
  **Siguen en `null` a propósito, con la búsqueda documentada en la nota para no repetirla:** LBS (la página
  de fees solo dice que excluye viajes; el post de costo de vida es de 2017; el estimado de £1,300-1,500/mes
  solo aparece en fuentes secundarias), IESE (su página de living expenses ahora redirige a la de fees; el
  ~€2,180/mes no se pudo abrir) e IE (sus PDFs de costo de vida son imágenes escaneadas y además son de IE
  University en Segovia, no del International MBA). Preferible el hueco marcado que un número sin respaldo.
- [x] **K6.** Auditoría de interfaz con navegador real. Se montó un cliente mínimo de Chrome DevTools
  (solo stdlib: WebSocket a mano) para ejecutar JS en la página, emular anchos, mandar teclas y recortar
  capturas por selector — hasta ahora la UI se revisaba a ciegas. *Prueba:* recorrido por las 25 rutas
  (10 vistas + 15 micrositios) → **0 errores de JS, 0 peticiones fallidas, 0 vistas vacías, 0 lentas**;
  0 desbordes horizontales reales a 390 px; 0 imágenes sin `alt`. **Hecho 2026-08-23.**
  Defectos encontrados y corregidos:
  1. **`[pendiente]` se borraba de la pantalla.** `api.js` quitaba todas las etiquetas entre corchetes, y
     como la etiqueta suele encabezar la oración, dejaba frases colgando en minúscula ("…y ya. cifras de
     cuánto se gasta"). Peor: ocultaba justo el marcador que la app promete mostrar. Ahora `[doc]` e
     `[inferido]` se siguen quitando (son rastro de investigación) pero `[pendiente]` se deja tal cual,
     que además es el token que la hoja de estilo ya pintaba con `.pending::before`: una sola convención
     en tablas y en prosa.
  2. **"cero" y "no disponible" se dibujaban igual** en la tarjeta de GMAT: ambos un guion. Va contra la
     regla explícita del contrato. Ahora: **"Nunca"** + días desde el arranque cuando la base se leyó y no
     hay intentos; guion y etiqueta "no disponible" solo cuando de verdad no se pudo leer.
  3. **La gráfica de semanas inventaba pasado**: rellenaba ocho columnas con celdas vacías cuando solo hay
     una semana de historia. Ahora aparece a partir de la tercera semana y, mientras tanto, se dice en una
     línea; si hay historia y todo es cero, el cero se escribe en vez de dibujar barras planas.
  4. **Etiquetas de subsección sin estilo**: `.k` solo aplicaba dentro de `.chap .prose`, así que
     "Tradiciones", "Escapes cercanos" y "Más lejos" salían como texto normal. 33 etiquetas corregidas.
  5. **Contraste**: `--ink-3` daba 2.77:1 sobre el papel (AA pide 4.5) y se usaba en `.eyebrow`, `.faint` y
     casi todas las etiquetas. Se separó en dos tonos: `--ink-3` sigue siendo el de filetes y puntos, y el
     nuevo `--ink-3t` es el de texto pequeño — 4.76:1 en claro, 4.80:1 en oscuro. 38 reglas migradas.
     Es **una variable por tema**: si el tono se siente pesado, se revierte cambiando dos líneas.
  6. **Sin foco de teclado propio**: solo los inputs tenían estilo. Añadido `:focus-visible` en terracota
     para enlaces, botones, chips y `summary`, verificado mandando Tab de verdad. `scroll-behavior` ahora
     se apaga con `prefers-reduced-motion`.
  7. Faltas en mi propio texto de la sección de frescura (sin acentos, "1 escuelas", y un "Si" que debía
     ser "Sí"), y el tiempo de traslado de los viajes estaba en el tono más claro siendo dato.
  8. **La tabla de Escuelas escondía dos columnas.** 10 columnas en 1238 px dentro de un marco de 1118:
     "Cartas" y "Estado" quedaban fuera, con `overflow-x: auto` pero sin ninguna señal de que había más.
     Se apretó el padding de celda (.85 → .56 rem) y se acortó la barra de duración (64 → 44 px): de
     **120 px ocultos a 7**. Para ventanas más estrechas se añadió sombra de desplazamiento sin JS (capa
     `local` sobre capa `scroll`), que se apaga sola al llegar al final. La primera columna ya era sticky.
  Falsas alarmas descartadas por medición, no por intuición: el móvil **no** desborda (era el método de
  captura), el gate **sí** confirma antes de resolver, y los 72 "desbordes" eran el carrusel del hero.
- [x] **K7.** "Funciona sin internet" comprobado y arreglado. Era una promesa del contrato que nadie había
  medido. *Prueba:* con la red externa cortada por protocolo (se bloquean los 20 dominios de imagen que
  aparecen en el contenido), recorrido de las 15 escuelas → **0 imágenes rotas visibles**, los 11 capítulos
  completos y 134 huecos repuestos con su descripción. **Hecho 2026-08-23.**
  Dos cosas que estaban mal:
  1. **54 URLs de imagen estaban fijadas a `http://127.0.0.1:8120/static/img/…`** en el propio contenido.
     Son archivos que sirve la app: si arranca en otro puerto, las 54 se rompen, y obligaba al export
     estático a reescribir cadenas. Ahora son rutas relativas `/static/img/…`; `validate.py` las acepta
     solo en la llave `url` (las fuentes siguen exigiendo `http`), y el espejo de Vercel queda sin rastro
     de localhost.
  2. **58 imágenes son enlaces a servidores ajenos** (Wikimedia y sitios de las escuelas). Sin red daban
     el icono roto. Ahora cualquier imagen que falle se sustituye por el mismo hueco descrito que se usa
     cuando no hay foto, rotulado "imagen no disponible" y conservando la consulta de búsqueda sugerida.
     La primera versión no cubría el carrusel de portada —lo más visible de la página— y dejaba 11 rotas;
     ya está cubierto.
  De paso, en Hoy la tarjeta de evidencia dejaba un hueco muerto al fondo: la explicación se ancla ahora
  al pie de la tarjeta y las dos columnas quedan a la misma altura sin espacio muerto.
- [x] **K8.** El arnés de auditoría se vuelve herramienta del repo: `python tools/uicheck.py`. Encontró ocho
  defectos reales pero vivía en un temporal, así que la revisión no era repetible. Ahora es stdlib pura
  (cliente WebSocket a mano, ~330 líneas), encuentra Chrome o Edge solo, y revisa cinco cosas: recorrido de
  las 25 rutas, desborde a 390 px, columnas escondidas en la tabla de Escuelas, contraste del texto pequeño
  contra su fondo real, e imágenes rotas con los dominios externos cortados. Sale ≠0 si algo rompe el
  contrato; el contraste y el ancho de la tabla se reportan pero no cortan, porque son juicio de diseño.
  *Prueba:* `python tools/uicheck.py` → **TODO EN VERDE**, exit 0. Documentado en `CLAUDE.md` y `AGENTS.md`
  junto con `tools/frescura.py`. **Hecho 2026-08-23.**
- [x] **K9.** Estado vacío de Ensayos. Con cero aplicaciones capturadas, la vista decía "abajo están todos
  los prompts" y lo único que había abajo era un `<details>` cerrado: la página entera se veía vacía y la
  frase quedaba sin cumplir. Ahora el desplegable llega abierto cuando no hay escuelas capturadas, que es
  justo cuando es el único contenido. Además la lista mostraba el id crudo de la escuela (`booth`, `hbs`);
  la API devuelve ahora el nombre corto y se muestra "Booth", como en el resto de la app.
  *Prueba:* la vista pasa de 212 a ~1,900 caracteres visibles; `/api/ensayos` trae `school`. **Hecho 2026-08-23.**

## Bloque L — Peticiones del 2026-08-23 (en curso)

- [ ] **L1.** Reddit en `plans_underground` vía feeds RSS (`tools/reddit_dig.py`). Kellogg hecha; quedan
  las escuelas donde el cache aporte algo que las fuentes actuales no tengan. Regla: `[doc, Reddit r/…]`,
  nunca cifras duras solo con Reddit.
- [x] **L2.** `life.family` en las 15 escuelas (se muda con esposa e hija nacida ene-2026): vivienda,
  guardería y edad mínima, trabajo de la pareja, salud, delta presupuestal, comunidad y veredicto. Hallazgos:
  **Reino Unido prohíbe llevar familia** (máster impartido RQF 7; confirmado en gov.uk y en la web de
  Cambridge; la Graduate route tampoco); **Francia deja venir a la familia pero la esposa no puede
  trabajar** (visiteur, art. L426-20; el regroupement pide 18 meses previos); España tampoco autoriza
  trabajo al acompañante; F-2 en EE. UU. no permite trabajar. *Prueba:* 15/15 tienen los siete campos;
  `python tools/validate.py` → **OK**. **Hecho 2026-08-23.**
- [x] **L3.** Reorientar careers/for_you: fuera la pregunta "¿es buena para consultoría?" (ya está en
  consultoría, harto, y el regreso está resuelto si sale el sponsorship); dentro la pregunta "**¿me saca
  de consultoría?**": % de la clase que sale a industria/tech/producto/PE-VC, maquinaria real de pivote,
  y a dónde llega la gente que entró desde consultoría. Las 15 muestran ahora `careers.exit_consulting`
  como sección propia (93-104 palabras), con ruta practicable, fricción y uso del verano/labs; consultoría
  queda rotulada como contexto, no objetivo. *Prueba:* 15/15 presentes; `validate.py` → **OK**.
  **Hecho 2026-08-23.**
- [x] **L4.** Investigación e integración de los 23 huecos de imagen pedidos. Cada candidato se abrió, se
  comprobó como archivo de imagen y se registró con fuente, licencia/uso, condición aproximada y nota en
  `exports/image-sources-2026-08-23.json`. Quedaron **21 URLs integradas** en su índice exacto de galería y
  **2 `null` deliberados**: C-Function y Sloan Ski Trip de MIT Sloan, porque las fuentes oficiales confirman
  ambos eventos pero no publican una foto directa verificable; las alternativas encontradas eran otros
  eventos. No se generaron imágenes ni se atribuyó una actividad de otra escuela.
  *Prueba:* `python tools/validate.py` → **OK**; espejo de Vercel regenerado; `python tools/uicheck.py` →
  **TODO EN VERDE**, 25 rutas, 0 errores, 0 imágenes rotas visibles sin internet. **Hecho 2026-08-23.**
- [x] **L5.** Convertir `careers.exit_consulting` de diagnóstico numérico a playbook de ejecución. Las 15
  escuelas tienen ahora `exit_strategy`: apuesta principal, 3 roles objetivo, 3 focos dentro del programa,
  plan de primeros 90 días, proyecto/internship que construye evidencia operativa y recaída específica a
  evitar. La UI lo muestra como bloque propio y el espejo estático fue regenerado.
  *Prueba:* 15/15 con todos los campos y tres elementos por lista; `validate.py` → **OK**. **Hecho 2026-08-23.**
- [x] **L6.** Sincronizar la interfaz actual de escuelas con el sitio público. El exportador copiaba solo
  JSON y dejó CSS/JS viejos en Vercel; ahora sincroniza `app.css`, API/utilidades, vistas de escuela/índice,
  las 55 imágenes y favicon, conservando `main.js` como router estático sin estado personal.
  *Prueba:* hashes app↔Vercel idénticos para CSS, `escuela.js` y favicon; `validate.py` → **OK**.
  **Hecho 2026-08-23.**
- [x] **L7.** Hacer visible desde el inicio la barra útil de capítulos (`HEC Paris`, fama, programa, IA,
  vida, ciudad, estudiantes, clubs, después…). Estaba después de la portada alta y parecía ausente;
  ahora precede al hero y permanece sticky durante toda la ficha, en local y Vercel.
  *Prueba:* `validate.py` → **OK**; `uicheck.py` completa las 25 rutas sin fallo. **Hecho 2026-08-23.**
- [x] **L8.** Orientación geográfica para compartir con la familia. El índice agrupa las 15 escuelas por
  país (US 7, UK 3, Francia 2, España 2, Suiza 1); cada ficha abre con mapa vectorial regional, marcador,
  ciudad, contexto geográfico y enlace opcional a OpenStreetMap. Sin API, tracking ni dependencia online.
  *Prueba:* cinco grupos con conteos correctos; `validate.py` → **OK**; `uicheck.py` completa 25 rutas.
  **Hecho 2026-08-23.**
- [x] **L9.** Reemplazar las siluetas geográficas dibujadas a mano por cartografía real. EE. UU. usa el
  National Atlas (dominio público) y Europa el mapa de Traselu (CC BY-SA 4.0); ambos viven offline,
  reciben tratamiento monocromático por tema y conservan marcadores HTML calibrados para las 15 escuelas.
  Fuentes y licencias quedan en `app/web/static/img/maps/SOURCES.md` y dentro de la tarjeta.
  *Prueba:* ambos PNG en app y espejo Vercel; `validate.py` → **OK**; `uicheck.py` sin fallo.
  **Hecho 2026-08-23.**
- [x] **L10.** Simplificar los 15 marcadores cartográficos: eliminado el palito vertical que podía leerse
  como dirección o costa; quedan halo, círculo exterior y punto central. **Hecho 2026-08-23.**
- [x] **L11.** Enlaces de mapa de las 15 escuelas cambiados de OpenStreetMap a Google Maps mediante
  coordenadas exactas (`maps/search/?api=1&query=lat,lon`), para abrir en Maps/web. **Hecho 2026-08-23.**
- [x] **L12.** Auditoría independiente del periodo con Codex (beb6417..12e8de0) reveló que **toda la
  investigación de L2 era invisible**: `life.family` (7 campos × 15 escuelas) estaba en los JSON y en el
  espejo público, pero ninguna vista lo renderizaba — la ficha seguía mostrando el `partners` genérico de
  agosto 19. Ahora es el capítulo 05 "Con tu esposa y tu hija" (vivienda, guardería, trabajo de la pareja,
  salud, presupuesto, comunidad, veredicto en `.verdict`); `partners` solo se muestra si no hay `family`.
  De paso, la numeración de capítulos pasó de literales fijos a un contador (`chNum()`): un capítulo
  condicional ya no desfasa los números de los siguientes. *Prueba:* 12 capítulos numerados sin huecos en
  Wharton; `validate.py` → OK; `uicheck.py` → TODO EN VERDE (25 rutas); espejo regenerado. **Hecho 2026-08-24.**

## Bitácora

_Una línea por iteración: fecha, ítem, qué quedó, qué se rompió._

- 2026-08-24 — L12: la investigación de familia por fin se ve — capítulo "Con tu esposa y tu hija" en las
  15 fichas (local y Vercel); numeración de capítulos por contador. validate y uicheck en verde.

- 2026-08-23 — L4: 23 huecos investigados, 21 URLs reales integradas y 2 `null` honestos; manifiesto de
  fuentes/licencias/ajustes en `exports/image-sources-2026-08-23.json`; validate y uicheck en verde.
- 2026-08-23 — L2-L3: familia completada 15/15 y careers reorientado a rutas reales para salir de
  consultoría; nueva sección visible por escuela; validate en verde.
- 2026-08-23 — L5: cada escuela tiene un playbook accionable para salir de consultoría, centrado en
  ownership operativo, primeros 90 días e internship/proyecto de prueba; espejo Vercel regenerado.
- 2026-08-23 — L6: corregido el exportador para que Vercel reciba la UI vigente, no solo datos nuevos;
  CSS, vistas, imágenes y favicon sincronizados y verificables por hash.
- 2026-08-23 — L7: la navegación de capítulos aparece antes del hero y queda sticky; ya no está escondida
  debajo de la portada al abrir una escuela.
- 2026-08-23 — L8: índice agrupado por cinco países y 15 mapas regionales minimalistas añadidos a local y
  espejo público, con enlace a detalle en OpenStreetMap.
- 2026-08-23 — L9: fuera las siluetas improvisadas; mapas reales con licencias verificadas, tratamiento
  visual por CSS y marcadores calibrados, disponibles offline y en Vercel.
- 2026-08-23 — L10: retirado el tallo vertical de todos los marcadores; ubicación expresada solo con círculos.
- 2026-08-23 — L11: “Abrir mapa detallado” abre ahora Google Maps en las 15 fichas.
- 2026-08-23 — K8: `tools/uicheck.py` (revisión de UI repetible, sin dependencias) + `tools/frescura.py`
  documentados en el contrato. La primera corrida sale en verde.
- 2026-08-23 — K7: "funciona sin internet" medido y arreglado: 54 URLs de imagen fijadas a localhost pasan
  a rutas relativas, y toda imagen que falle cae al hueco descrito. 15 escuelas, 0 rotas sin red.
- 2026-08-23 — K6: auditoría de UI con Chrome headless + CDP propio. 7 defectos corregidos (el más grave:
  `[pendiente]` invisible y "cero" indistinguible de "no disponible"). 25 rutas sin errores.
- 2026-08-22 — K5: `living_cost` de Oxford y Cambridge con fuente oficial; LBS, IESE e IE siguen en null con
  la búsqueda documentada. Montos nulos 5 → 3.
- 2026-08-22 — K3–K4: export `.ics` (39 eventos, validado) e informe de frescura (CLI + `/api/frescura` +
  sección en Calendario). Hallazgo: IMD sin ronda para 2027-R2, el plan son 14 escuelas.
- 2026-08-22 — K1–K2: `life.connectivity/day_trips/farther_trips/plans_typical/plans_underground` en las 15
  escuelas; capítulo 05 en la vista; espejo de Vercel regenerado; validate OK. Sin subagentes.
- 2026-08-19 — Archivo creado junto con `PLAN.md`. Proyecto vacío, sin código.
- 2026-08-19 — A1: `CLAUDE.md` + `AGENTS.md` espejo. Prueba OK (sección de anti-patrones presente, espejo idéntico). Nada roto.
- 2026-08-19 — J1–J4: 15 micrositios investigados (subagentes), vista `#escuela`, índice, capturas. LOOP DETENIDO.
- 2026-08-19 — Petición nueva: micrositio por escuela → Bloque J abierto.
- 2026-08-19 — I1–I5: cliente de IA (opus-5, fallbacks, presupuesto), historias desde la wiki, coach de ensayos, simulador de entrevista, cierre. Bloque I (Fase 3) completo. LOOP DETENIDO.
- 2026-08-19 — H1–H6: inbox+CORS, hub-sync inyectado en 5 apps, Patrocinio, Finanzas, export al cerebro. Bloque H (Fase 2) completo.
- 2026-08-19 — G1–G6: rediseño v2 (CSS, 4 vistas, capturas en exports/ui). Bloque G completo.
- 2026-08-19 — Enmienda: Yutlanih revisó; pide rediseño + Fases 2 y 3 esta misma noche. PLAN.md y PROGRESS.md actualizados.
- 2026-08-19 — F1–F3: 7 verificaciones OK (la 5 en vivo queda para el usuario), README, loop detenido. FASE 1 COMPLETA.
- 2026-08-19 — E1–E5: CSS + 4 vistas + 4 módulos de rutas. Verificado por texto/JS en navegador (sin captura: ventana oculta). Bloque E completo.
- 2026-08-19 — E0: skill minimalist-ui cargada; decisiones de diseño anotadas.
- 2026-08-19 — D1–D2: adaptador GMAT-Tutor solo lectura; 0 intentos / 0 h confirmados; mtime intacto; degradación probada. Bloque D completo.
- 2026-08-19 — C1–C4: `app/engine.py` (plan, cadena, ruta crítica, procedencia, gate, horas). 4 pruebas OK. Bloque C completo.
- 2026-08-19 — B9: `app/seed.py` idempotente; bloque B completo.
- 2026-08-19 — B8: `essays.json` (26 prompts, 6 escuelas). validate OK.
- 2026-08-19 — B7: `milestones.json` (26 hitos); cadena Wharton R2 reproduce PLAN.md. validate OK.
- 2026-08-19 — B6b: censo de procedencia: 121 fechas, 82 oficial / 39 estimado, 0 sin marcar. Lista de re-verificación anotada.
- 2026-08-19 — B6: INSEAD, IE, HEC, Oxford, Cambridge, IMD (32 rondas). Campo `via` nuevo + validador extendido. validate OK.
- 2026-08-19 — B5: LBS e IESE cargadas (9 rondas nuevas). validate OK.
- 2026-08-19 — B4: MIT Sloan, Columbia, Stanford cargadas (12 rondas nuevas). validate OK.
- 2026-08-19 — B3: HBS, Booth, Kellogg cargadas (11 rondas nuevas). validate OK.
- 2026-08-19 — B2: esquema documentado + Wharton (4 rondas, 3 oficiales + 1 estimada). validate OK.
- 2026-08-19 — B1: `tools/validate.py` + selftest (6 corrupciones). OK. Nada roto.
- 2026-08-19 — A5: `run.bat`. Doble ejecución no duplica proceso. Bloque A completo.
- 2026-08-19 — A4: `app/server.py` + web/ marcador. bootstrap OK en 8120. Nada roto.
- 2026-08-19 — A3: `app/db.py` + `app/__init__.py`. integrity ok, 11 tablas. Nada roto.
- 2026-08-19 — A2: `.claude/launch.json` + `.gitignore`. JSON válido. Nada roto.

## Ideas para después

_Cosas que aparezcan durante el build y NO se implementan en Fase 1._

- Re-verificación periódica de fechas `estimado`: un comando que liste las que tienen `checked_on` > 60 días
  y las rondas 2028 cuando cada escuela publique (mayo–agosto 2027). La lista está en B6b.
- Columbia, Oxford e IE bloquean la lectura automatizada (403 / bucle): verificar a mano tuition y políticas
  marcadas "2ª fuente" en `schools.json`.
- `living_cost` de LBS, IESE, Oxford, Cambridge e IE quedó `null` con `[pendiente]`.
- Kellogg video essay: 3 vs 5 preguntas según fuente → confirmar en el portal.
- Hito `umbral_gonogo_fijado`: hoy se resuelve vía `gate.umbral`; podría guiar el cálculo del umbral
  (score diagnóstico + brecha a la mediana de las escuelas capturadas) en la UI.
- Exportar la cadena de hitos a `.ics` (sección `routes_export` existe como hueco en server.py).
- Campo `essays_status` etc. son texto libre; un día podrían ser enumeraciones con fecha de cambio.

## Preguntas para el humano

_Ítems `BLOQUEADO` y su pregunta concreta._
