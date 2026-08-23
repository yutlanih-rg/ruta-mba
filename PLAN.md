# Ruta MBA — hub de preparación pre-MBA

## Contexto

Yutlanih quiere entrar a un MBA full-time en **otoño 2027**, con preferencia por Europa y aplicando
también a top de EE.UU. Hoy es **19 de agosto de 2026**. El diagnóstico del segundo cerebro
(`19.Second-brain/wiki/me/plan-mba.md`) es que casi ningún requisito está cumplido: sin GMAT, sin
TOEFL, sin escuelas elegidas, sin ensayos, sin sponsors asegurados, y con el proceso mismo
desconocido — *"no tengo muy claro en qué fechas, ni cuándo ni cómo es el proceso"*.

**El calendario verificado:** Ronda 1 del ciclo 2026-27 ya está fuera de alcance. Ronda 2 cierra
**5-ene-2027 (HBS, Wharton), 6-ene (Kellogg), 7-ene (Booth)** — a ~19 semanas. Es alcanzable a
12-15 h/semana, que es el compromiso declarado, pero el margen es cero.

**El riesgo real no es el calendario, es un patrón documentado:** construyó dos apps de GMAT y una de
TOEFL y tiene **0 intentos registrados** en las tablas de ambas bases de GMAT. Él mismo lo anticipó
por escrito antes de que ocurriera. Esta app es, por diseño, otro objeto construible — así que su
requisito #1 no es tener más funciones, es **medir el uso real y ser capaz de decir "vas mal"**.

**Resultado buscado:** un hub local que (a) sepa las fechas reales y calcule hacia atrás qué hay que
hacer hoy, (b) mida el avance con evidencia jalada de las apps existentes en vez de auto-reporte, y
(c) tenga un go/no-go duro en noviembre que conmute todo el plan a R1 2028 si el GMAT no llega.

---

## Decisiones ya tomadas

| Decisión | Valor |
|---|---|
| Ingreso objetivo | Otoño 2027, con **doble vía** y go/no-go en noviembre 2026 |
| Geografía | EE.UU. (M7/T15) + Europa |
| Modalidad | Full-time, dejando el trabajo |
| Alcance | Hub completo de vida pre-MBA |
| Horas/semana | **12-15 h** |
| Stack | **Python stdlib + SQLite**, patrón de `16.-GMAT-Tutor` |
| Integraciones | Lectura de BD de GMAT-Tutor · hub-sync en apps de localStorage · lectura del segundo cerebro · escritura a `raw/inbox/` |
| IA | Coach de ensayos · simulador de entrevista · constructor de banco de historias |
| Finanzas | Módulo propio enfocado a MBA, sin cifras del día a día |
| MVP (fase 1) | Motor de calendario + módulo de escuelas y aplicaciones |

**Nombre propuesto:** `Ruta MBA`. Clave interna `ruta-mba`, puerto **8120** (8117 = TOEFL Lab,
8765 = GMAT Tutor, ya ocupados).

---

## Corrección a un supuesto previo

Se inspeccionó `journey_step` en `16.-GMAT-Tutor/data/gmat.db` (solo lectura). Los 22 pasos son
logística **del examen GMAT** — crear cuenta en mba.com, activar el Starter Kit, elegir centro
presencial vs online, enviar los 5 score reports gratuitos, decidir si repetir. **No son pasos del
proceso de aplicación al MBA**, así que no hay duplicidad real y no hay nada que migrar.

Ruta MBA **no toca esa tabla**. Solo deriva de ella 4 hitos de alto nivel para su propio calendario:
`gmat_cuenta_creada`, `gmat_diagnostico_hecho`, `gmat_cita_agendada`, `gmat_score_oficial`.

Hallazgo relevante: los pasos 1 y 2 están marcados hechos el 2026-08-18. **El paso 3 — Examen de
Práctica Oficial 1 como diagnóstico de línea base — sigue pendiente.** Es el input que hace calculable
el umbral del go/no-go, así que el app debe tratarlo como el bloqueo raíz del día 1.

---

## Arquitectura

Se replica el patrón de `16.-GMAT-Tutor` porque ya está probado, es stdlib puro y él ya lo conoce.

```
18.MBA-application/
├── CLAUDE.md               contrato del agente (+ AGENTS.md espejo, como en 08/11/17)
├── README.md
├── run.bat                 libera 8120, lanza pythonw oculto, espera /api/bootstrap, abre navegador
├── .claude/launch.json     { name: "ruta-mba", port: 8120 }
├── app/
│   ├── server.py           ThreadingHTTPServer + Router regex  ← patrón de 16.-GMAT-Tutor/app/server.py
│   ├── db.py               esquema + SCHEMA_VERSION, WAL, autocommit bajo _db_lock
│   ├── seed.py             carga idempotente de content/*.json (mismo estilo que ingest.py de 16)
│   ├── engine.py           ⭐ planificación inversa, ruta crítica, go/no-go
│   ├── adapters/
│   │   ├── gmat.py         lee 16.-GMAT-Tutor/data/gmat.db en `file:...?mode=ro` (URI read-only)
│   │   ├── brain.py        lee 19.Second-brain/wiki/**.md (frontmatter YAML + cuerpo)
│   │   └── inbox.py        recibe POST de las apps de localStorage
│   ├── routes_{hoy,escuelas,calendario,aplicaciones,ingest,export}.py
│   └── web/
│       ├── index.html
│       └── static/{css/app.css, js/{app,api,util}.js, js/views/*.js}
├── content/                ⭐ FUENTE DE VERDAD versionable, en JSON
│   ├── schools.json        escuelas, rondas reales, duración, costo, requisitos
│   ├── milestones.json     plantillas de hito con lead-time por vía
│   ├── financing.json      FIDERH, Funed, McKinsey, becas, banca
│   └── essays.json         prompts reales por escuela
├── tools/
│   ├── validate.py         gate duro: sale ≠0 si hay fechas incoherentes o IDs repetidos
│   └── hub-sync.js         snippet de ~25 líneas a inyectar en las apps de localStorage
├── data/ruta.db
└── exports/
```

Convenciones heredadas del ecosistema, ya verificadas como consistentes: cero dependencias externas ·
contenido-como-JSON es la fuente de verdad y el HTML es artefacto regenerable · validador que corta ·
UI en español, contenido de examen/ensayo en inglés · tokens CSS propios sin Tailwind ni framework ·
tema por `[data-theme]` en `<html>` con `localStorage['theme']`.

---

## El motor: `engine.py`

Es lo que separa esto de una lista de pendientes. Tres piezas.

### 1. Planificación inversa

Cada `deadline` (ronda de escuela, convocatoria de beca, fecha de examen) tiene una cadena de
prerrequisitos con **lead time** declarado en `content/milestones.json`. El motor calcula la
*fecha límite segura* de cada prerrequisito y expone la **restricción activa** — el eslabón más
cerca de romperse.

Cadena real para Wharton R2 (2027-01-05), como ejemplo a codificar:

| Prerrequisito | Lead | Fecha límite | Nota |
|---|---|---|---|
| Ensayos finales | D-10 | 2026-12-26 | |
| Recomendaciones enviadas | D-14 | 2026-12-22 | |
| Recomendadores briefeados | D-45 | 2026-11-21 | requiere banco de historias |
| Recomendadores contactados | D-60 | 2026-11-06 | |
| Score GMAT **oficial** | D-30 | 2026-12-06 | el oficial tarda ~7-20 días |
| **Examen GMAT presentado** | — | **2026-11-15** | ⚠️ ruta crítica |
| Score TOEFL | D-30 | 2026-12-06 | reporte ~4-8 días |
| Certificado/título UNAM | D-30 | 2026-12-06 | ⚠️ emitido, **sin entrega física** |

El motor no codifica esta tabla a mano: la deriva de `milestones.json` × las rondas de
`schools.json`, de modo que agregar una escuela regenera todo su calendario.

### 2. Compuerta go/no-go

Objeto de primera clase, no un recordatorio.

```
gate {
  id: "go-nogo-nov-2026", fecha_resolucion: "2026-11-15",
  condicion: "gmat_score_oficial >= umbral",
  umbral: null,                        // se fija con el diagnóstico; hasta entonces bloquea
  rama_go:   "via-2027-r2",
  rama_nogo: "via-2028-r1",
  resuelto_en: null, resultado: null
}
```

Al resolverse, **el calendario entero se recalcula** sobre la otra vía sin perder trabajo hecho:
ensayos, banco de historias, escuelas y recomendadores son independientes de la vía; solo cambian
las fechas. En la portada siempre se ve "días para el go/no-go" y el % de camino requerido.

El umbral **no se puede fijar sin el diagnóstico**. Mientras `gmat_diagnostico_hecho` sea falso, la
portada muestra ese único pendiente como bloqueo raíz, por encima de todo lo demás.

### 3. Presupuesto de horas y deuda acumulada

13 h/semana como base. El motor reparte entre GMAT / TOEFL / inglés / ensayos según la fase, y
calcula **deuda acumulada** = horas planeadas − horas con evidencia, desde el arranque del plan.
La deuda **nunca se reinicia sola**; solo se salda con horas reales o con una replanificación
explícita y registrada.

---

## Anti-patrones obligatorios (van en `CLAUDE.md`)

Consistentes con lo ya declarado en `17.-Writting-practice/CLAUDE.md`, y aquí son el punto:

- **Sin XP, sin insignias, sin rachas, sin celebraciones.** La app debe poder decir "vas mal".
- **El progreso se mide con evidencia externa, no con casillas auto-reportadas.** Marcar "estudié"
  a mano no cuenta como horas; las horas vienen de `attempt` y `study_session` de GMAT-Tutor y de
  los blobs sincronizados de las otras apps.
- **El primer elemento de la portada no es un checklist**, es el contador de evidencia de la semana
  (`X / 13 h`) y los días desde el último intento de GMAT registrado.
- **Sin números inventados.** Si un dato no existe, se muestra vacío y marcado como pendiente —
  misma disciplina de `[pendiente]` del segundo cerebro.

---

## Diseño

Cargar la skill **`minimalist-ui`** al empezar el Bloque E. La dirección es editorial: papel cálido,
tinta casi negra, contraste tipográfico, sin gradientes ni sombras pesadas.

**Lo que se hereda de `16.-GMAT-Tutor` — solo la sensación:**

- **Papel cálido, no blanco puro.** El fondo tira a crema (`#faf9f6` como referencia, no como
  obligación) y la tinta es un casi-negro cálido, no `#000`.
- **Tipografía del sistema, dos voces.** Sans para el chrome en español, serif para el contenido
  largo — ensayos, prompts, prosa. Nada que se descargue: la app funciona sin internet.
- **Un solo acento** no semántico, y color con significado únicamente donde significa algo.
- **Filetes de un pelo** en vez de bordes gruesos; sombras teñidas del papel, nunca negro puro.
- Modo claro y oscuro por `[data-theme]`, con el oscuro como el mismo gris cálido bajado de luz.

**Lo que NO se hereda: la estructura.** Nada de layout, navegación, componentes ni vocabulario de UI
de esa app. Aquélla es un instrumento de estudio; ésta es un tablero de mando y tiene problemas de
diseño propios que hay que resolver desde cero:

- Una **línea de tiempo** de ~19 semanas donde la restricción activa tiene que saltar a la vista.
- Un **comparador de escuelas** de muchas columnas que debe seguir siendo legible.
- Un **marcado de procedencia** (`oficial` vs `estimado`) presente en toda vista con fechas,
  distinguible por forma además de por color.
- Un **contador de evidencia** que tiene que poder verse mal sin recurrir a alarmismo: cero horas
  se muestra con sobriedad, no con rojo ni con regaños.

El acento se elige distinto al azul pizarra del GMAT Tutor, para que las dos apps se distingan de
un vistazo cuando estén abiertas al mismo tiempo.

---

## Contenido semilla (`content/`)

Lo más laborioso de la fase 1 y lo que hace útil la app desde el minuto uno.

**`schools.json`** — para cada escuela: `id`, nombre, país, **`duration_months`** (columna de primera
clase, porque resuelve visualmente su tensión "dos años fuera" vs. programas europeos de 10-16 meses),
rondas con fecha y hora límite, fecha de decisión, tuition, costo de vida estimado, política de TOEFL
y posible waiver, becas propias con su fecha, y `fit_notes`.

### Procedencia de cada fecha — regla central del contenido

Toda fecha del contenido lleva su procedencia, con la misma disciplina `[doc]` / `[inferido]` /
`[pendiente]` del segundo cerebro. Ningún campo de fecha existe sin estos cuatro acompañantes:

```json
{
  "date": "2027-01-06",
  "date_source": "oficial",          // oficial | estimado
  "date_basis": null,                // obligatorio si es estimado: en qué se basa
  "source_url": "https://...",       // obligatorio si es oficial
  "checked_on": "2026-08-19"
}
```

**Cuando la escuela no ha publicado la fecha, no se bloquea: se estima.** El procedimiento es
investigar los **últimos 3 ciclos publicados de esa misma escuela y esa misma ronda**, y escribir en
`date_basis` el rango encontrado — por ejemplo `"R2 de los ciclos 2023-24, 2024-25 y 2025-26 cayó
entre el 3 y el 8 de enero"`. Si la escuela no tiene historial suficiente, se usa la mediana de
escuelas comparables y se dice así en `date_basis`.

**Se estima por el extremo conservador, no por el promedio.** Del rango histórico se toma **la fecha
más temprana**. Estimar el 8 de enero cuando el real resulta ser el 3 se come cinco días de colchón
en silencio; estimar el 3 cuando el real es el 8 solo regala holgura. El error tiene que caer del
lado seguro.

`validate.py` rechaza cualquier fecha `estimado` sin `date_basis`, y cualquier `oficial` sin
`source_url`. La UI las marca visualmente distinto en todas las vistas — una fecha estimada nunca
debe poder confundirse con una confirmada de un vistazo.

Confirmado por búsqueda: HBS y Wharton R2 **5-ene-2027**; Kellogg **6-ene-2027**; Booth **7-ene-2027**.
INSEAD opera 4 rondas por intake y tiene entrada en enero y en agosto. IESE revisa cada 2 semanas.
Semilla inicial sugerida, a verificar contra sitio oficial durante el build:

- Dos años reales: **LBS** (15-21 m), **IESE** (19 m) — las únicas europeas que cumplen su restricción
- Europa un año: INSEAD (10 m), IE, HEC, Oxford Saïd, Cambridge Judge, IMD
- EE.UU.: HBS, Wharton, Booth, Kellogg, MIT Sloan, Columbia, Stanford GSB

**`milestones.json`** — plantillas de hito con `lead_days`, `via` (`2027-r2` / `2028-r1` / `ambas`) y
`frente` (gmat, toefl, ensayos, recomendaciones, sponsorship, financiamiento, documentos, físico,
inglés, logística/visa).

**`financing.json`** — FIDERH corre **3 convocatorias al año** (la 3a de 2026 publicó resultados el
21-ago-2026); montos hasta ~800k MXN para el extranjero; exige programa ≥9 meses. **Dos hechos que
el módulo debe hacer explícitos:** (1) FIDERH y Funed piden **carta de admisión**, así que caen
*después* de admisiones y no sirven como plan A para el depósito; (2) hay **revisión de Buró de
Crédito**, y el crédito automotriz de Volkswagen Bank que está a su nombre pero es de su mamá pesa
ahí — sin estado de cuenta, saldo desconocido. Las convocatorias 2027 aún no se publican: el registro
queda como hito con fecha estimada y bandera de "verificar".

**`essays.json`** — prompts reales por escuela, con conteo de palabras.

---

## Fases

### Fase 1 — la que se construye en la siguiente sesión

1. Andamiaje: `server.py`, `db.py`, `run.bat`, `.claude/launch.json`, `tools/validate.py`, `CLAUDE.md`.
2. Esquema SQLite: `school`, `round`, `application`, `milestone`, `task`, `gate`, `track`,
   `hours_log`, `evidence`, `document`, `setting`.
3. `content/schools.json` + `milestones.json` + `essays.json` con datos **verificados en sitio oficial
   durante el build**, no de memoria.
4. `engine.py`: planificación inversa, ruta crítica, compuerta go/no-go, presupuesto de horas.
5. Vistas: **Hoy** (evidencia + bloqueo raíz + tareas del día), **Calendario** (línea de tiempo con la
   restricción activa marcada), **Escuelas** (comparador con filtro de duración), **Aplicaciones**
   (estado por escuela: ensayos, recomendadores, entrevista, documentos).
6. `adapters/gmat.py` en solo lectura, únicamente para los 4 hitos derivados y las horas de estudio.

**Tope de alcance, deliberado:** la Fase 1 termina cuando `PROGRESS.md` está completo, y ahí para.
Si algo no cabe, se recorta función. La app tiene que empezar a usarse antes de crecer.

### Fase 2 — después de la primera semana de uso real

Agregador completo (`tools/hub-sync.js` inyectado en TOEFL Lab, Chunk Trainer, Primer draft, Sentence
Lab y Pimsleur; endpoint `POST /api/ingest/<app>` con CORS restringido a `127.0.0.1`) · módulo de
sponsorship con mapa de socios de McKinsey rumbo a la evaluación de octubre · módulo financiero ·
escritura a `19.Second-brain/raw/inbox/`.

### Fase 3 — cuando haya ensayos que escribir

Banco de historias alimentado desde `19.Second-brain/wiki/` (Puente de Acero AISC 2021, SMNYL,
PepsiCo — su único fracaso declarado y sin examinar, oro puro para el ensayo de failure — tesis
sectorial de retail y consumo, rotación de IA) · coach de ensayos · simulador de entrevista en inglés.

**Clave de API:** patrón de `17.-Writting-practice` — archivo `anthropic-key.txt` junto al `index.html`,
en `.gitignore`, leído a memoria. **Nunca en la base de datos.** En los proyectos de GMAT hay claves
en texto plano dentro de `gmat.db` y en `api-key.txt`; no se repite aquí.

---

## Protocolo de ejecución en loop (sesión desatendida)

La Fase 1 se construye con `/loop` corriendo sin supervisión, de noche. `PLAN.md` es el contrato,
**`PROGRESS.md` es el estado.** Reglas que no se negocian.

### En cada iteración

1. Leer `PROGRESS.md` completo antes de tocar nada.
2. Tomar **el siguiente ítem sin marcar**, en orden. **Uno por iteración**, no varios.
3. Hacerlo completo, incluida la prueba que el propio ítem declara.
4. Marcarlo `[x]` con fecha y **una línea de qué quedó**. `PROGRESS.md` tiene que poder leerse en
   frío y saber exactamente en qué punto está el proyecto sin releer el código.
5. Si la ventana de tokens se corta a media tarea: dejarlo como `EN CURSO` con el detalle necesario
   para retomarlo. La siguiente iteración continúa ese ítem, no empieza otro.

### Reglas de parada

- **Al marcar el último ítem de `PROGRESS.md`: correr la verificación completa, anotar resultados y
  DETENER EL LOOP.** No seguir "por si sobran tokens".
- **Enmienda 2026-08-19 (decisión de Yutlanih, de viva voz):** la Fase 1 se cerró y se revisó. Las
  Fases 2 y 3 **sí se construyen en el mismo loop nocturno**, precedidas de un rediseño visual
  (la UI de Fase 1 se vio "sin vida, como página de universidad"). El tope ahora es el último ítem
  del Bloque I de `PROGRESS.md`. La condición original de "una semana de uso real" queda sustituida
  por la decisión explícita del usuario.
- **No implementar nada que no esté en `PROGRESS.md`.** Si aparece una buena idea, va a la sección
  `## Ideas para después` de ese archivo, y se sigue con lo que toca.
- **No refactorizar** lo ya marcado como hecho.
- Una fecha no publicada **no bloquea**: se estima según la regla de abajo y se sigue. Solo se marca
  `BLOQUEADO` lo que requiere decisión humana de verdad — una ambigüedad real del plan, un conflicto
  entre dos fuentes oficiales. En ese caso: `BLOQUEADO` con **la pregunta concreta**, saltar y seguir.

### Por qué existe esta sección

El riesgo documentado de este proyecto es construir en vez de usar. Un loop desatendido sin
condición de término es esa misma falla, automatizada y a mayor velocidad. Las reglas de arriba son
el freno.

---

## Archivos que se tocan fuera de este proyecto

Ninguno en la fase 1. En fase 2, cambios aditivos de ~25 líneas: un `<script src>` a `hub-sync.js` en
`14.-TOEFL/index.html`, `08. Spoken-english App/src/tracker.template.html`,
`11.-Written-communication/src/app.template.html`, `17.-Writting-practice/index.html` y
`12.-Pimsleur/app/ui.js`. En 08 y 11 el cambio va en la **plantilla**, no en el `dist/` generado, y
requiere recorrer su `build.js`.

`16.-GMAT-Tutor/data/gmat.db` se abre **siempre** en `file:...?mode=ro`, nunca se escribe, y la tabla
`setting` se excluye porque puede contener `ai_api_key`.

---

## Verificación

1. `python tools/validate.py` sale 0 y falla a propósito si se corrompe una fecha en `schools.json`.
2. `run.bat` levanta el servidor en 8120 y abre la portada; `GET /api/bootstrap` responde JSON.
3. **Prueba del motor:** cambiar el deadline de Wharton R2 en `schools.json` a una fecha 3 semanas
   antes y confirmar que la fecha límite del examen GMAT se recorre y la restricción activa cambia.
4. **Prueba de la compuerta:** resolver el gate como `no-go` vía la UI y confirmar que todo el
   calendario se recalcula a la vía 2028 sin perder escuelas ni aplicaciones capturadas.
5. **Prueba del adaptador:** con GMAT-Tutor corriendo en 8765, confirmar que la portada muestra
   0 intentos y 0 horas — el estado real hoy — y que abrir un `attempt` allá se refleja aquí.
6. **Prueba de aislamiento:** verificar por `sqlite3` que `mtime` de `16.-GMAT-Tutor/data/gmat.db` no
   cambia tras una sesión completa de uso de Ruta MBA.
7. Revisión a ojo del calendario generado contra los 4 deadlines confirmados (5, 5, 6, 7 de enero).

---

## Riesgos que el plan asume conscientemente

- **Esta app es, ella misma, una instancia del patrón construir-vs-usar.** Mitigación: tope de una
  sesión para la fase 1, y las fases 2 y 3 quedan condicionadas a que existan horas de estudio
  registradas. Si en dos semanas el contador sigue en cero, el problema no era la herramienta.
- **El umbral del go/no-go no es fijable sin el diagnóstico**, que sigue pendiente. La app lo trata
  como bloqueo raíz en lugar de inventar un número.
- **Los deadlines europeos de varias escuelas aún no estaban publicados** a inicios de agosto de 2026.
  Se estiman por el extremo temprano del histórico de 3 ciclos y quedan marcados `estimado` con su
  base explícita, nunca como dato duro. El riesgo residual es que una escuela mueva su calendario
  fuera de su patrón histórico: por eso las fechas `estimado` se re-verifican, no se dan por buenas.
- **19 semanas para R2 con 0 horas acumuladas es apretado de verdad.** El plan no lo suaviza: lo hace
  medible y le pone una salida ordenada en noviembre.

## Fuentes

- [MBA Application Deadlines 2026-2027 — Clear Admit](https://www.clearadmit.com/mba-application-deadlines/)
- [Application Dates — Harvard Business School](https://www.hbs.edu/mba/admissions/application-dates)
- [MBA Application Timelines & Deadlines — Wharton](https://mba.wharton.upenn.edu/application-timeline-deadlines/)
- [Chicago Booth MBA Deadlines 2026-2027 — Clear Admit](https://www.clearadmit.com/mba-application-deadlines/chicago-booth-mba-deadlines/)
- [Northwestern / Kellogg MBA Deadlines 2026-2027 — Clear Admit](https://www.clearadmit.com/mba-application-deadlines/northwestern-kellogg-mba-deadlines/)
- [INSEAD MBA Deadlines 2026-2027 — Clear Admit](https://www.clearadmit.com/mba-application-deadlines/insead-mba-deadlines/)
- [IESE Business School MBA Deadlines 2026-2027 — Clear Admit](https://www.clearadmit.com/mba-application-deadlines/iese-business-school-mba-deadlines/)
- [Convocatorias — FIDERH](https://www.fiderh.org.mx/convocatorias.html)
- [Financiamiento para Posgrado 2026 vía FIDERH y Banxico — CETYS](https://www.cetys.mx/noticias/conoce-las-oportunidades-de-financiamiento-para-posgrado-2026-disponibles-a-traves-de-fiderh-y-banxico/)
