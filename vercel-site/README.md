# Ruta MBA — escuelas (versión estática)

Espejo de solo lectura de los 15 micrositios de escuela de Ruta MBA, para compartir por link (sin
correr el servidor Python real). No lleva calendario, aplicaciones, ensayos ni ningún otro estado
personal — solo la información de cada escuela.

- `data/` — JSON generado desde la app real (`content/schools/*.json` + fechas de la vía activa),
  con los campos de estado personal (`app`, `essays`, `stories`) vaciados a propósito.
- `static/` — copia de `app/web/static/{css,js,img}` sin modificar, salvo `static/js/main.js`
  (nuevo: un enrutador mínimo que solo monta la vista `escuela`, en vez del `app.js` completo con
  las diez pestañas de la app real).
- `vercel.json` — reescribe `/api/sitios` y `/api/sitios/:id` hacia los archivos de `data/`, para
  que `api.js` y `views/escuela.js` funcionen exactamente igual que en la app real sin tocarlos.

Para regenerar `data/` después de editar `content/schools/*.json`: levanta el servidor real
(`python app/server.py --port 8120`) y vuelve a correr el script de export (ver PROGRESS.md o
pídele a Claude que lo repita).

Despliegue: proyecto de Vercel con **Root Directory = `vercel-site`**, sin build command (sitio
estático).
