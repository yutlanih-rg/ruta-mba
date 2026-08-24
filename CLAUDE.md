# Ruta MBA

Hub local de preparación pre-MBA para un solo usuario. Su trabajo no es organizar tareas: es **saber
las fechas reales, calcular hacia atrás qué toca hoy, medir el avance con evidencia externa y poder
decir "vas mal"**. Tiene una compuerta go/no-go dura en noviembre de 2026 que conmuta todo el plan
entre la vía 2027-R2 y la vía 2028-R1.

`PLAN.md` es el contrato y `PROGRESS.md` es el estado. Este archivo resume lo que un agente necesita
para no romper ninguno de los dos. Ante duda, gana `PLAN.md`.

**UI en español. Contenido de examen y de ensayo en inglés.**

---

## Lo que NO es

- No es una lista de pendientes con casillas. Es un motor que calcula fechas límite y deuda de horas.
- No es un dashboard motivacional. Tiene que poder mostrar cero sin suavizarlo.
- No inventa datos. Si una cifra o una fecha no existe, se muestra vacía y se puede saber que falta.
  En el JSON de `content/` eso se escribe `[pendiente]`; en pantalla **no** se imprime la etiqueta
  (leerla 166 veces cansa): un valor sin fuente sale como guion largo, y la cuenta de todo lo que falta
  se lee junta al pie de Calendario y con `tools/frescura.py`.
- No es otra app de GMAT ni de TOEFL. Lee la evidencia de las que ya existen.

---

## Anti-patrones obligatorios

Copiados literalmente de `PLAN.md`. No se negocian en ninguna fase.

- **Sin XP, sin insignias, sin rachas, sin celebraciones.** La app debe poder decir "vas mal".
- **El progreso se mide con evidencia externa, no con casillas auto-reportadas.** Marcar "estudié"
  a mano no cuenta como horas; las horas vienen de `attempt` y `study_session` de GMAT-Tutor y de
  los blobs sincronizados de las otras apps.
- **El primer elemento de la portada no es un checklist**, es el contador de evidencia de la semana
  (`X / 13 h`) y los días desde el último intento de GMAT registrado.
- **Sin números inventados.** Si un dato no existe, se muestra vacío y la app puede decir que falta —
  misma disciplina de `[pendiente]` del segundo cerebro, pero la etiqueta vive en el archivo, no en
  la pantalla: lo que falta se cuenta en un solo lugar en vez de repetirse en cada párrafo.

**Por qué existen.** El usuario construyó dos apps de GMAT y una de TOEFL y tiene 0 intentos
registrados en ambas bases de GMAT. Él mismo lo anticipó por escrito. Esta app es, por diseño, otro
objeto construible; su requisito #1 es medir el uso real, no tener más funciones.

---

## Arquitectura

Patrón de `../16.-GMAT-Tutor`: **Python stdlib + SQLite, cero dependencias externas.** Puerto
**8120** (8117 = TOEFL Lab, 8765 = GMAT Tutor, ya ocupados). Clave interna `ruta-mba`.

```
CLAUDE.md / AGENTS.md   contrato del agente (espejo)
run.bat                 libera 8120, lanza pythonw oculto, espera /api/bootstrap, abre navegador
.claude/launch.json     { name: "ruta-mba", port: 8120 }
app/
  server.py             ThreadingHTTPServer + Router regex, solo 127.0.0.1
  db.py                 esquema + SCHEMA_VERSION, WAL, autocommit bajo _db_lock
  seed.py               carga idempotente de content/*.json
  engine.py             ⭐ planificación inversa, ruta crítica, go/no-go, presupuesto de horas
  adapters/gmat.py      lee ../16.-GMAT-Tutor/data/gmat.db en file:...?mode=ro
  adapters/brain.py     lee ../19.Second-brain/wiki/**.md            (fase 2)
  adapters/inbox.py     recibe POST de las apps de localStorage       (fase 2)
  routes_*.py           hoy, escuelas, calendario, aplicaciones, ingest, export
  web/                  index.html + static/{css/app.css, js/...}
content/                ⭐ FUENTE DE VERDAD versionable, en JSON
  schools.json          escuelas, rondas reales, duración, costo, requisitos
  milestones.json       plantillas de hito con lead_days por vía y frente
  financing.json        FIDERH, Funed, McKinsey, becas, banca             (fase 2)
  essays.json           prompts reales por escuela
tools/validate.py       gate duro: sale ≠0 si el contenido es incoherente
data/ruta.db            estado del usuario (ignorado por git)
exports/
```

Tablas SQLite: `school`, `round`, `application`, `milestone`, `task`, `gate`, `track`, `hours_log`,
`evidence`, `document`, `setting`.

### Convenciones heredadas del ecosistema

Verificadas como consistentes en 08/11/14/16/17:

- **Cero dependencias externas.** Nada que se instale con pip ni que se descargue en runtime. La app
  funciona sin internet.
- **Contenido-como-JSON es la fuente de verdad**; SQLite guarda estado del usuario; el HTML es
  artefacto regenerable. `seed.py` es idempotente y nunca pisa lo que el usuario capturó.
- **Validador que corta.** `python tools/validate.py` sale ≠0 ante IDs repetidos, fechas
  malformadas, rondas fuera de orden, decisión anterior al deadline, `estimado` sin `date_basis`
  u `oficial` sin `source_url`.
- **Tokens CSS propios**, sin Tailwind ni framework. Tema por `[data-theme]` en `<html>` con
  `localStorage['theme']`, claro y oscuro.
- **Clave de API** (fase 3): `anthropic-key.txt` junto a `index.html`, en `.gitignore`, leída a
  memoria. **Nunca en la base de datos.**
- **`CLAUDE.md` y `AGENTS.md` son espejo.** Un cambio en uno va al otro.

---

## Procedencia de cada fecha — regla central del contenido

Ningún campo de fecha existe sin sus acompañantes:

```json
{
  "date": "2027-01-06",
  "date_source": "oficial",          // oficial | estimado
  "date_basis": null,                // obligatorio si es estimado: en qué se basa
  "source_url": "https://...",       // obligatorio si es oficial
  "checked_on": "2026-08-19"
}
```

- Una fecha no publicada **no bloquea**: se estima con los **últimos 3 ciclos de esa misma escuela y
  esa misma ronda**, tomando **la fecha más temprana** del rango (extremo conservador, nunca el
  promedio), y el rango textual va en `date_basis`. Sin 3 ciclos, mediana de escuelas comparables y
  se dice así.
- La UI marca `estimado` distinto de `oficial` en **toda** vista con fechas, por forma y no solo por
  color, y muestra `date_basis` al pasar el cursor.
- El motor propaga la procedencia: un hito derivado de un deadline `estimado` hereda esa condición.

### Forma de `content/milestones.json`

```json
{ "milestones": [ {
    "id": "gmat_examen_presentado", "title": "...", "frente": "gmat",   // frente ∈ catálogo de 10
    "via": "ambas",                       // 2027-r2 | 2028-r1 | ambas
    "anchor": "milestone",                // round_deadline | milestone | gate | fixed
    "anchor_ref": "gmat_score_oficial",   // id del hito (milestone) | id del gate (gate) | null
    "fixed_date": { ...bloque de fecha... },  // solo si anchor = fixed
    "lead_days": 21,                      // días ANTES del ancla (negativo solo con anchor gate)
    "critical": 1,                        // candidato a ruta crítica
    "evidence_key": "gmat_examen_presentado",  // lo resuelve un adaptador, no una casilla
    "description": "...", "ord": 60
} ] }
```

`round_deadline` se resuelve contra la ronda objetivo de la vía activa (la más temprana entre las
aplicaciones capturadas; sin aplicaciones, la más temprana de todas las escuelas). La cadena Wharton
R2 de `PLAN.md` sale de estas plantillas: `gmat_score_oficial` D-30 → `gmat_examen_presentado` 21
días antes = **2026-11-15**.

### Micrositios por escuela — `content/schools/<id>.json`

Una página larga por escuela (vista `#escuela/<id>`), pensada para que Yutlanih *investigue* la escuela:
fama, programa, IA, vida, estudiantes, clubs, carreras, "tú ahí", enlaces con guía, vídeos, galería de
huecos de imagen. Esquema y reglas en `content/schools/_SCHEMA.md`; prompt de investigación en
`content/schools/_RESEARCH_PROMPT.md`. Reglas: solo URLs vistas, cifras con fuente o null, sin relleno,
imágenes como huecos descritos (`placeholder` + `query`) salvo URL oficial encontrada. `validate.py` los revisa.

### Forma de `content/essays.json`

```json
{ "essays": [ {
    "id": "hbs-2027-business-minded", "school_id": "hbs", "cycle": "2026-27",
    "kind": "required",                   // required | optional | reapplicant | short_answer | video
    "title": "...", "prompt": "...(inglés, verbatim)...",
    "word_limit": 300, "char_limit": null, "notes": "...(español)...",
    "source_url": "https://...", "checked_on": "2026-08-19"
} ] }
```

### Forma de `content/schools.json`

```json
{
  "_meta": { "description": "...", "schema_version": 1 },
  "schools": [
    {
      "id": "wharton",                      // único, kebab-case; es la FK en toda la app
      "name": "The Wharton School, University of Pennsylvania",
      "short_name": "Wharton",
      "country": "US", "region": "us",      // region ∈ us | eu
      "city": "Philadelphia, PA",
      "duration_months": 21,                // columna de primera clase; null si no se sabe
      "duration_note": "...",
      "website": "https://...", "admissions_url": "https://...",
      "tuition":     { "amount": 93008, "currency": "USD", "period": "year|total",
                       "academic_year": "2026-27", "note": "...", "source_url": "...", "checked_on": "2026-08-19" },
      "living_cost": { ...misma forma que tuition... },
      "toefl":  { "policy": "...", "waiver_possible": false, "waiver_note": "...", "source_url": "...", "checked_on": "..." },
      "gmat":   { "policy": "...", "source_url": "...", "checked_on": "..." },
      "application": { "essays": "...", "recommendations": 1, "interview": "...", "source_url": "...", "checked_on": "..." },
      "rounds": [
        {
          "id": "wharton-2027-r2",          // <school>-<año de ingreso>-<ronda>
          "intake": "2027-fall",            // 2027-fall | 2028-fall | 2028-jan ...
          "round": "R2",                    // R1..R5 | rolling
          "label": "Round 2", "ord": 2,     // ord: orden cronológico dentro del intake
          "deadline": { "date": "2027-01-05", "time": "17:00", "tz": "America/New_York",
                        "date_source": "oficial", "date_basis": null,
                        "source_url": "https://...", "checked_on": "2026-08-19" },
          "decision": { ...bloque de fecha, opcional... },
          "via": "2027-r2",                 // opcional: 2027-r2 | 2028-r1. Fija qué vía usa esta ronda
                                            // cuando no aplica el patrón R2-enero / R1-septiembre
                                            // (INSEAD: la de enero es R3; HEC: R5; IMD: entrada enero; IE: rolling)
          "notes": "..."
        }
      ],
      "scholarships": [ { "name": "...", "deadline": { ...bloque de fecha... }, "note": "..." } ],
      "fit_notes": "..."
    }
  ]
}
```

Reglas que `validate.py` hace cumplir: ids únicos (escuela y ronda), `ord` entero, rondas de un
mismo intake en orden cronológico, `decision.date ≥ deadline.date`, `via` ∈ {2027-r2, 2028-r1} si
existe, y el bloque de procedencia en **cualquier** objeto que tenga llave `date` (rondas, becas, lo
que sea). Cada escuela lleva al menos una ronda que sirve a la vía 2027-R2 y una a la vía 2028-R1:
por defecto el motor toma `R2` de intake `2027-fall` y `R1` de intake `2028-fall`; si la ronda trae
`via`, ese valor manda. Las rondas 2028 suelen ser `estimado` hasta que la escuela publique el ciclo.
Las escuelas rolling (IE) llevan `round: "rolling"` y una fecha interna de planificación marcada
`estimado` con `date_basis` que lo dice explícitamente. Intakes: `2027-fall`, `2028-fall`, `2028-jan`
(INSEAD/IE/HEC/IMD entrada enero), `2027-jan` (IMD clase 2027, ya fuera de alcance).

Fechas confirmadas al 2026-08-19: HBS y Wharton R2 **5-ene-2027**, Kellogg **6-ene**, Booth **7-ene**.

---

## El motor

1. **Planificación inversa** — `milestones.json` × rondas de `schools.json` → fecha límite segura de
   cada prerrequisito. Prueba canónica: Wharton R2 = 2027-01-05 ⇒ examen GMAT presentado =
   **2026-11-15**.
2. **Ruta crítica** — la *restricción activa* es el eslabón más cerca de romperse considerando hoy.
3. **Compuerta go/no-go** — objeto de primera clase, `id: go-nogo-nov-2026`, resolución 2026-11-15,
   condición `gmat_score_oficial >= umbral`. `umbral = null` mientras `gmat_diagnostico_hecho` sea
   falso; en ese estado la portada muestra el diagnóstico como **bloqueo raíz** por encima de todo.
   Al resolverse, el calendario entero se recalcula sobre la otra vía sin perder escuelas,
   aplicaciones, ensayos ni recomendadores.
4. **Presupuesto de horas** — 13 h/semana base. Deuda = planeadas − con evidencia, desde el arranque
   del plan. **Nunca se reinicia sola.**

---

## Lo que no se toca

- `../16.-GMAT-Tutor/data/gmat.db` se abre **siempre** en `file:...?mode=ro`, nunca se escribe, y la
  tabla `setting` se excluye (puede contener `ai_api_key`). Su tabla `journey_step` es logística
  del examen, no del proceso de aplicación: no se migra ni se duplica; solo se derivan 4 hitos
  (`gmat_cuenta_creada`, `gmat_diagnostico_hecho`, `gmat_cita_agendada`, `gmat_score_oficial`).
- Ningún archivo fuera de este proyecto se modifica en Fase 1.
- Si la BD de GMAT-Tutor no existe o está bloqueada, la app arranca igual y muestra la evidencia
  como **no disponible**, no como cero.

---

## Diseño (v2, 2026-08-19 — tras revisión de Yutlanih: la v1 se veía "sin vida, como página de universidad")

Dirección: **editorial de lujo, no dashboard**. Skill `high-end-visual-design` leída; se toma su
arquetipo *Editorial Luxury* + *bento asimétrico*, y se descartan las partes que chocan con PLAN.md
(fuentes descargables, iconos externos, navbar flotante tipo píldora, motion llamativo).

Valores concretos, no adjetivos:

- **Papel:** claro `#f4efe6` (crema profunda, no blanco) con grano fijo al 3 % (`position:fixed`,
  `pointer-events:none`, SVG `feTurbulence` inline); oscuro `#14110e` (espresso), mismo grano al 6 %.
- **Tinta:** `#1a1612` / `#efe7da`. Secundaria `#6b6157` / `#a89c8e`.
- **Acento único:** terracota `#c4583a` (oscuro `#e28a6a`). Se usa en: restricción activa, gate, anillo de
  progreso, enlace activo. Nunca en fondos grandes. Cero horas = tinta secundaria, no acento ni rojo.
- **Tipografía del sistema, dos voces marcadas:** display/serif `"Iowan Old Style", "Palatino Linotype",
  Palatino, Georgia, serif` con `letter-spacing:-0.035em` y `line-height:0.95` en cifras y titulares
  (≥ 3.5 rem la cifra protagonista de Hoy); sans del sistema para chrome y datos, tracking `0.02em` en
  etiquetas microscópicas (`0.68rem`, mayúsculas, `letter-spacing:0.18em`).
- **Doble bisel:** toda tarjeta = shell exterior (`padding:6px`, fondo tinta al 4 %, radio 22px, filete
  tinta al 6 %) + núcleo interior (fondo papel-2, radio 16px, resalte interior `inset 0 1px 0 blanco 40 %`).
- **Sombras:** solo ambientales, teñidas del papel: `0 24px 60px -30px rgba(60,40,20,.25)`.
- **Ritmo:** secciones con `margin-top: 3.5rem`; bento de 12 columnas en Hoy (8/4, 4/4/4); colapso a una
  columna bajo 860 px.
- **Motion:** entrada `translateY(14px) + opacity 0 → 1` en 700 ms con `cubic-bezier(0.32,0.72,0,1)`,
  escalonada 60 ms por tarjeta, vía `IntersectionObserver`; hover de tarjeta = elevación 2 px; botón
  `:active scale(.98)`. Nada parpadea, nada celebra. `prefers-reduced-motion` lo apaga todo.
- **Procedencia:** se mantiene forma + color (cuadro relleno / círculo punteado + "est." + tooltip).
- **Gráficas:** barras de semanas con altura real y línea de 13 h; anillo SVG del go/no-go (días
  transcurridos / días totales); barras de duración proporcionales en Escuelas; 4 medidores por
  aplicación. Todo inline SVG/CSS, sin librerías.

Lo que sigue prohibido: emojis, XP, insignias, rachas, confeti, rojo para el cero, fuentes externas,
iconos de librería, framework CSS.

---

## Cómo trabajar aquí

- Leer `PROGRESS.md` completo antes de tocar nada. Un ítem por iteración, en orden, con su prueba.
- Marcar `[x]` con fecha y una línea de qué quedó. `PROGRESS.md` debe leerse en frío.
- No implementar nada que no esté en `PROGRESS.md`; las ideas van a `## Ideas para después`.
- No refactorizar lo ya marcado como hecho. No empezar Fase 2 ni 3.
- `BLOQUEADO` solo ante una decisión humana real, con la pregunta concreta. Una fecha no publicada
  no bloquea: se estima.
- Comandos: `python tools/validate.py` · `python app/server.py --port 8120` · `run.bat`.
- Dos revisiones más, ambas sin dependencias y ambas nacidas de defectos reales:
  - `python tools/frescura.py` — qué del contenido está por confirmarse: fechas `estimado` vigentes,
    `checked_on` viejo, escuelas sin ronda para una vía, montos en `null`, `[pendiente]` por micrositio.
    También vive en `GET /api/frescura` y al pie de Calendario. No corta; solo dice qué hay que volver a mirar.
  - `python tools/uicheck.py` — abre Chrome headless y recorre las 25 rutas: errores de JS, peticiones
    fallidas, vistas vacías, desborde a 390 px, columnas escondidas en la tabla, contraste del texto pequeño
    y, cortando los dominios externos, imágenes rotas sin reponer. Sale ≠0 si algo rompe el contrato.
    Necesita el servidor levantado.
