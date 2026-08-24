# Micrositio por escuela — qué lleva y por qué

Una página por escuela, pensada para **Yutlanih** (ingeniero estructural UNAM → McKinsey 4.5 años → rotación
en IA; quiere dos años fuera, red, y entender cómo es vivir ahí; evalúa sponsorship; interesado en IA).
No es un folleto: es el lugar donde él entra a *investigar* una escuela y sale sabiendo cómo sería su vida ahí.

Ritmo: lento, largo, una idea por capítulo, con aire e imágenes grandes. Contenido real o hueco explícito.

## Capítulos (en este orden)

1. **Portada** — nombre, ciudad, una frase que capture su fama (`tagline`), imagen grande (hueco descrito),
   3 datos duros (duración, tamaño de clase, deadline de la vía activa: lo pone la app).
2. **La fama** — qué dice la gente que *es* esta escuela y qué *no* es. Reputación real, sin rankings como muleta.
3. **El programa por dentro** — estructura (core/electivos, flexibilidad), método (caso, conferencia,
   experiencial), experiencias firma (treks, labs, inmersiones), calificaciones (grade non-disclosure), cohortes.
4. **Inteligencia artificial aquí** — centros/institutos, cursos y concentraciones, profesores visibles, clubs y
   hackathons, cómo está (o no) integrada al currículo. Veredicto honesto: ¿es fuerte o es marketing?
5. **La vida ahí** — campus y ciudad en sensación, dónde viven los estudiantes, costo de vida en sensación (los
   números duros están en Finanzas), clima, ritmo de la semana, tradiciones, parejas/familia.
6. **Quiénes son los estudiantes** — class profile con fuente (tamaño, % internacional, % mujeres, edad,
   experiencia, GMAT promedio, países), comunidad latinoamericana/mexicana, cultura en adjetivos honestos.
7. **Clubs y comunidades** — tarjetas con enlace: consultoría, tech/IA, LatAm/Hispanic, infraestructura/energía,
   emprendimiento, deporte/outdoors. Qué haría él ahí.
8. **Después: carreras** — employment report, industrias y empleadores top, peso de consultoría (McKinsey),
   mediana salarial, cómo es el recruiting para internacionales.
9. **Tú ahí** — por qué encaja con su perfil y plan; watch-outs (TOEFL, dos años vs un año, costo, visa,
   ensayos); qué historias del banco resuenan con los ensayos de esta escuela; 3 preguntas para un alumni.
10. **Explora** — enlaces con "qué vas a encontrar ahí": oficial, admisiones, blog, YouTube (canal + vídeos
    concretos), Instagram, LinkedIn, podcasts, blogs de estudiantes, Clear Admit / P&Q, employment report,
    tour virtual.
11. **Galería** — 6-8 huecos de imagen con descripción y consulta sugerida (para buscar/generar con Codex).
12. **Fuentes** — lista y fecha de verificación.

## Reglas duras de contenido

- **Solo URLs visitadas o vistas en resultados de búsqueda.** Nada de URLs "probables".
- **Cifras con `source_url`** o `null` + nota `[pendiente]`. Nunca un número de memoria sin fuente.
- Texto en **español**; citas en el idioma original entre comillas.
- Etiquetas de procedencia en texto: `[doc]` leído de fuente, `[inferido]`, `[pendiente]`.
- Sin adjetivos vacíos ("excelente", "de clase mundial"). Si algo es flojo o caro, se dice.
- Imágenes: **no se inventan URLs de imagen.** Cada hueco lleva `placeholder` (qué se vería) y `query`
  (qué buscar). Si se encontró una URL de imagen oficial (og:image, galería pública), va en `url`.

## Esquema `content/schools/<id>.json`

```json
{
  "id": "wharton", "checked_on": "2026-08-19",
  "hero": { "tagline": "…", "subtitle": "…", "image": { "url": null, "placeholder": "…", "query": "…" } },
  "fame": { "is": "…", "is_not": "…", "adjectives": ["…"], "notes": "…" },
  "program": { "structure": "…", "method": "…", "signature": [ {"name": "…", "what": "…", "url": null} ],
               "grading": "…", "cohorts": "…", "class_size": 0 },
  "ai": { "verdict": "…", "centers": [ {"name": "…", "what": "…", "url": null} ], "courses": "…",
          "faculty": [ {"name": "…", "why": "…", "url": null} ], "clubs": [ {"name": "…", "url": null} ], "notes": "…" },
  "life": { "campus": "…", "city": "…", "housing": "…", "cost_feel": "…", "weather": "…", "week_rhythm": "…",
            "connectivity": "…", // qué tan conectada está la ciudad: aeropuerto (hub, low-cost), trenes, qué tan fácil es salir
            "day_trips": [ {"place": "…", "time": "…", "what": "…"} ],      // escapes de unas horas, ida y vuelta el mismo día
            "farther_trips": [ {"place": "…", "how": "…", "what": "…"} ],   // fin de semana: vuelo/tren corto, no tan cerca pero se puede
            "plans_typical": "…",     // lo organizado: lo que promueve la escuela/los clubs, el circuito obvio
            "plans_underground": "…", // lo real y no tan bonito: Reddit/Blind/blogs de estudiantes, quejas de presupuesto,
                                       // lugares de locales (no turísticos), lo que no sale en el marketing de la escuela
            "traditions": [ {"name": "…", "what": "…"} ], "partners": "…",
            "family": { "housing": "…", "childcare": "…", "partner_work": "…", "health": "…",
                        "budget_delta": "…", "community": "…", "verdict": "…" } },
            // `family`: se muda con esposa e hija (nacida ene-2026). Cada campo con fuente o null.
            // childcare lleva SIEMPRE la edad mínima de admisión y la lista de espera; partner_work dice
            // si la pareja puede trabajar con la visa de acompañante (F-2 en EE. UU.: no).
  "students": { "profile": { "class_size": null, "intl_pct": null, "women_pct": null, "avg_age": null,
                              "avg_work_years": null, "avg_gmat": null, "countries": null, "source_url": null, "year": null },
                "latam": "…", "culture": "…" },
  "clubs": [ {"name": "…", "kind": "consulting|tech|latam|infra|entrepreneurship|sports|other", "what": "…", "url": null, "for_you": "…"} ],
  "careers": { "report_url": null, "industries": "…", "employers": "…", "consulting_share": "…",
               "exit_consulting": "…", // rutas concretas para salir de consultoría; separa evidencia de inferencia y nombra fricciones
               "exit_strategy": { "best_bet": "…", "target_roles": ["…"], "focus": ["…"],
                                  "first_90_days": ["…"], "proof_project": "…", "avoid": "…" },
               // guía de ejecución personalizada: no repetir porcentajes; decir qué hacer dentro de esa escuela
               "salary": "…", "intl_recruiting": "…" },
  "for_you": { "fit": "…", "watch_outs": ["…"], "essay_angles": "…", "ask_an_alum": ["…","…","…"] },
  "links": [ {"label": "…", "url": "…", "kind": "official|admissions|blog|video|social|podcast|student|report|tour|press|club", "guide": "qué vas a encontrar"} ],
  "videos": [ {"title": "…", "url": "https://www.youtube.com/…", "guide": "…", "minutes": null} ],
  "gallery": [ {"url": null, "placeholder": "…", "query": "…"} ],
  "sources": [ "https://…" ]
}
```

`validate.py` comprueba: id coincide con el archivo y con `schools.json`; toda URL empieza por `http`; cifras de
`students.profile` numéricas o null; `checked_on` ISO; sin claves desconocidas en el primer nivel.
