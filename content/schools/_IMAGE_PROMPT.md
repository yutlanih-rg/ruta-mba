# Prompt para conseguir las imágenes que faltan (pegar en ChatGPT con navegación)

Copiar desde la línea de abajo hasta el final del archivo y pegarlo tal cual. Al terminar cada
escuela, el JSON de salida se integra en `content/schools/<id>.json` poniendo la URL en el campo
`url` del hueco correspondiente, y se verifica con `python tools/validate.py` y
`python tools/uicheck.py`.

---

Eres un investigador de imágenes. Tengo un sitio personal con una página larga por escuela de
negocios (MBA) y una galería por escuela. Algunos huecos de la galería no tienen imagen todavía:
cada hueco describe **qué se vería** (`placeholder`) y **qué buscar** (`query`). Tu trabajo es
encontrar, para cada hueco, la URL directa de una imagen real que corresponda a esa descripción.

## Reglas duras — no negociables

1. **Solo URLs que abriste y viste.** Nunca construyas, adivines ni "recuerdes" una URL de imagen.
   Abre la página, verifica que la imagen carga y que muestra lo que dice el hueco.
2. **URL directa a la imagen** (termina en .jpg/.png/.webp o responde contenido de imagen), no la
   URL de la página que la contiene. La página va aparte, en `source_page`.
3. **Fuentes en este orden de preferencia:**
   - Sitio oficial de la escuela (newsroom, admissions, páginas de student life, `og:image`).
   - Cuentas oficiales de la escuela (Flickr oficial, kit de prensa/media kit).
   - Wikimedia Commons u otra fuente con licencia libre explícita (anota la licencia).
   - Miniaturas de vídeos oficiales de YouTube (`https://i.ytimg.com/vi/<ID>/hqdefault.jpg`) solo
     si el fotograma corresponde a la descripción.
4. **La imagen tiene que mostrar lo que el hueco describe.** Si no encuentras exactamente eso,
   puedes proponer algo cercano SOLO marcándolo como `"aproximada": true` y explicando la
   diferencia. Si no hay nada digno, responde `"url": null` con una nota — un hueco vacío es
   mejor que una imagen que miente.
5. Evita imágenes de bancos de stock genéricos (Getty, Shutterstock, iStock): suelen tener
   protección anti-hotlink y no son de la escuela real.
6. Nada de imágenes generadas por IA.

## Formato de salida

Un bloque JSON por escuela, sin texto alrededor:

```json
{ "school": "<id>", "images": [
  { "slot": "gallery[N]", "url": "https://.../directa.jpg", "source_page": "https://...",
    "license": "oficial de la escuela | CC BY-SA 4.0 | ...", "aproximada": false, "nota": "" }
] }
```

## Los 23 huecos pendientes

Trabaja de una escuela a la vez, en este orden. `slot` es la posición exacta en la galería.

### booth
- `gallery[4]` — Tren Metra Electric saliendo de Millennium Station en invierno. · buscar: *Metra Electric Millennium Station winter*

### columbia
- `gallery[2]` — Happy hour de jueves en el atrio, estudiantes con gafetes de cluster. · buscar: *Columbia Business School Thursday happy hour students*
- `gallery[5]` — Skyline de Manhattan desde Riverside Park en invierno con nieve. · buscar: *Riverside Park Manhattan winter snow skyline*
- `gallery[6]` — Conferencia de LABA con banderas latinoamericanas y panel. · buscar: *Columbia Business School Latin American Business Conference LABA*

### hbs
- `gallery[6]` — Panel de la HBS-MIT LatAm Conference 2026 en Sloan, público con banderas de países latinoamericanos. · buscar: *HBS MIT LatAm Conference 2026 panel*
- `gallery[7]` — Estudiantes en el Harvard Innovation Lab (Batten Hall) trabajando en pizarras con diagramas de agentes de IA. · buscar: *Harvard Innovation Lab Batten Hall students whiteboard*

### hec-paris
- `gallery[1]` — Aula de MBA en forma de anfiteatro durante un caso. · buscar: *HEC Paris MBA classroom amphitheatre*

### ie
- `gallery[6]` — Graduación del IMBA con banderas de decenas de países. · buscar: *IE Business School International MBA graduation flags*

### iese
- `gallery[6]` — Alumnos de IESE esquiando en grupo durante SKIESE, banderas de varios países. · buscar: *SKIESE IESE ski trip MBA*

### imd
- `gallery[4]` — Regata del MBA en el lago Lemán con veleros y los Alpes. · buscar: *IMD MBA regatta Lake Geneva*

### insead
- `gallery[0]` — Edificio principal del campus Europa en Boulevard de Constance con el bosque de Fontainebleau detrás. · buscar: *INSEAD Europe campus Fontainebleau aerial*
- `gallery[1]` — Anfiteatro de clases lleno, pizarras con un caso, estudiantes con placas de país en la mesa. · buscar: *INSEAD MBA amphitheatre class discussion*
- `gallery[3]` — National Week: estudiantes con banderas y comida típica en el atrio del campus. · buscar: *INSEAD national week celebration campus*
- `gallery[6]` — Dash Day: toda la clase disfrazada en un aula normal. · buscar: *INSEAD Dash Day costumes class*

### kellogg
- `gallery[4]` — Ski Trip: cientos de estudiantes con chamarras Kellogg en la base de la montaña. · buscar: *Kellogg MBA Ski Trip Aspen group photo*

### lbs
- `gallery[4]` — Study group de 5-6 personas en una sala con pizarra, vista al parque. · buscar: *London Business School MBA study group classroom*

### mit-sloan
- `gallery[2]` — Un C-Function en el E62 un jueves por la noche: mesas con comida de un país, música, gente en playera. · buscar: *MIT Sloan C-Function party student life*
- `gallery[3]` — Equipo de G-Lab presentando a los fundadores de una startup en un mercado emergente. · buscar: *MIT Sloan G-Lab Global Entrepreneurship Lab team presentation*
- `gallery[5]` — Aula del core con una cohorte "ocean": profesor en pizarrón con modelo cuantitativo, laptops abiertas. · buscar: *MIT Sloan classroom core lecture cohort*
- `gallery[6]` — Sloan Ski Trip: el grupo de Sloanies en la nieve en Colorado con banderas de clubes. · buscar: *MIT Sloan ski trip Colorado students*

### stanford-gsb
- `gallery[6]` — Grupo de MBA en un sendero de los Dish trails o la costa de Half Moon Bay en fin de semana. · buscar: *Stanford Dish trail hike students*
- `gallery[7]` — Noche de FOAM o LPF: estudiantes con cervezas en el patio de la GSB al anochecer. · buscar: *Stanford GSB LPF happy hour courtyard*

### wharton
- `gallery[4]` — Leadership Venture en la Patagonia o la Antártida: grupo de estudiantes con mochilas en paisaje de hielo/montaña. · buscar: *Wharton Leadership Venture Antarctica Patagonia students*
