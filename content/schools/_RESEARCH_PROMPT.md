# Prompt de investigación por escuela (para subagentes)

Eres un investigador meticuloso. Tu trabajo: construir el micrositio de UNA escuela de MBA para Yutlanih,
siguiendo exactamente `content/schools/_SCHEMA.md` (léelo completo antes de empezar) y escribir el resultado
en `content/schools/<id>.json`. Escribe en español (citas en el idioma original).

## Quién es Yutlanih (para el capítulo "Tú ahí" y "Clubs")
Ingeniero civil/estructural por la UNAM (diseñó puentes de acero, equipo AISC 2021), 4.5 años en McKinsey
México (9 proyectos: SMNYL, Chedraui, PepsiCo Mexican Foods, Tec de Monterrey, retail/consumo, farma,
electrolit…), hoy en una rotación interna de capacitación en IA para consultores. Quiere un MBA full-time a
partir de 2027, **preferiría dos años fuera**, le importa la red y entender la vida real ahí, está evaluando el
sponsorship de McKinsey (y no está seguro de volver a consultoría), le interesa mucho la IA, es mexicano,
inglés avanzado (TOEFL pendiente). **Se muda con su esposa y su hija**, nacida en enero de 2026: al empezar
clases en agosto de 2027 tendrá ~19 meses, y ~4 años al graduarse de un programa de dos años. La familia no
es un detalle del perfil, es una restricción de primer orden — guardería, permiso de trabajo de la pareja,
vivienda de dos recámaras y seguro de dependientes cambian el costo y la viabilidad de cada escuela.
Sus historias para ensayos: puente AISC, SMNYL, PepsiCo
(el proyecto que salió mal), tesis sectorial de retail, rotación de IA.

## Qué investigar (usa WebSearch y WebFetch; sitio oficial primero)
1. Fama e identidad: cómo la describen la propia escuela, Poets&Quants, Clear Admit, estudiantes (Reddit,
   blogs). Qué es y qué no es.
2. Programa: estructura, core/electivos, método, experiencias firma (treks, labs, inmersiones, proyectos
   con empresas), grade non-disclosure, cohortes/secciones/"clusters".
3. IA: centros/institutos, cursos o concentraciones en IA/analytics, profesores visibles en IA, clubs y
   hackathons, integración real. Veredicto honesto.
4. Vida: campus y ciudad, dónde viven los MBA (barrios/residencias), clima, ritmo, tradiciones con nombre.
   **Familia (bloque `life.family`, crítico para él)** — cada campo con fuente o `null`, nunca de memoria:
   - `housing`: ¿hay vivienda familiar de la universidad? ¿precio real de dos recámaras y hay lista de espera?
   - `childcare`: guardería en campus o cerca, **edad mínima de admisión** (importa: la niña entra con ~19
     meses), costo mensual y tiempo de espera. Es el dato que más gente descubre tarde.
   - `partner_work`: si la pareja puede trabajar o estudiar con la visa de acompañante. En EE. UU. la F-2
     **no permite trabajar**; Reino Unido, Schengen y Suiza tienen reglas distintas y hay que decirlas.
   - `health`: costo del seguro médico para cónyuge e hija; en EE. UU. es una línea grande del presupuesto.
   - `budget_delta`: cuánto sube el presupuesto oficial de la escuela con cónyuge y un hijo.
   - `community`: club de parejas, eventos familiares, cuántas familias hay en la clase.
   - `verdict`: lectura honesta para una familia de tres con una niña pequeña. Si la escuela es mala idea
     con familia, se dice.
   Además, la ciudad y sus alrededores (factor clave para decidir):
   - `connectivity`: qué tan bien conectada está la ciudad (aeropuerto — hub grande o chico, aerolíneas
     low-cost, trenes) y qué tan fácil es salir de ahí.
   - `day_trips` (2-4): lugares a unas horas, ida y vuelta el mismo día.
   - `farther_trips` (2-4): fin de semana con vuelo o tren corto — no está a la vuelta de la esquina pero
     el hub de la ciudad lo hace viable.
   - `plans_typical`: lo organizado — treks de la escuela, el circuito que promueven los clubs, lo obvio.
   - `plans_underground`: la versión real, no la de folleto. Busca en Reddit (r/MBA, subreddit de la
     ciudad/escuela si existe), Blind, blogs de estudiantes (muchos ya están en `links[]` con
     `kind:"student"`), vídeos "day in the life" u honestos en YouTube, hilos de GradCafe. Qué se quejan
     de presupuesto, a dónde van los locales que no es lo turístico, qué nadie te dice en el open house.
     Si no encuentras material real, no inventes: dilo como `[pendiente]` en vez de rellenar con genérico.
5. Estudiantes: class profile oficial más reciente (cifras CON source_url), presencia latinoamericana /
   mexicana (club LatAm/Hispanic), cultura en adjetivos honestos.
6. Clubs: al menos 6 con URL (consultoría, tech/IA, LatAm/Hispanic, infraestructura/energía/real estate,
   emprendimiento, deporte/outdoors/otros). Di qué haría Yutlanih en cada uno.
7. Carreras: employment report más reciente (URL), industrias y empleadores top, peso de consultoría y de
   McKinsey si se publica, mediana salarial, recruiting para internacionales/visa.
8. Tú ahí: ajuste con su perfil y plan; watch-outs concretos (TOEFL, duración, costo, visa, ensayos,
   deadline); ángulos de ensayo con sus historias; 3 preguntas para un alumni.
9. Explora: 10-16 enlaces con `guide` ("qué vas a encontrar"): web oficial, admisiones, blog de admisiones,
   canal de YouTube, 3-6 vídeos concretos (day in the life, campus tour, info session, clase), Instagram,
   LinkedIn, podcast si hay, blog de estudiantes, Clear Admit/P&Q, employment report, tour virtual.
10. Galería: 6-8 huecos con `placeholder` (qué se vería: edificio concreto, aula, ciudad, evento) y `query`
    (búsqueda sugerida en inglés). Si encuentras URL de imagen oficial pública (og:image, galería), ponla en `url`.

## Reglas que no se negocian
- Solo URLs que hayas visto en un resultado de búsqueda o hayas abierto. Si no estás seguro, no la pongas.
- Cifras con `source_url` o `null` + "[pendiente]" en texto. Nada de memoria.
- Sin relleno. Cada párrafo dice algo concreto. Sin "excelente", "de clase mundial", "única".
- Si algo es flojo, caro, lejano o poco claro, dilo.
- Longitud objetivo: cada campo de texto largo 80-220 palabras; el JSON total 1.5-3.5k palabras.
- El JSON debe ser válido y seguir el esquema al pie de la letra (claves de primer nivel exactas).
- Escribe el archivo con la herramienta Write en la ruta indicada. Devuelve como respuesta final SOLO un
  resumen de 5 líneas: qué fuentes usaste, qué quedó [pendiente], y cuántos enlaces/vídeos/clubs incluiste.
