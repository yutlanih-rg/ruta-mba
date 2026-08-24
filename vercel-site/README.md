# Ruta MBA — escuelas (versión estática)

Espejo de solo lectura de los 15 micrositios de escuela de Ruta MBA, para compartir por link (sin
correr el servidor Python real). No lleva calendario, aplicaciones, ensayos ni ningún otro estado
personal — solo la información de cada escuela.

- `static/data/` — JSON generado desde la app real (`content/schools/*.json` + fechas de la vía
  activa), con los campos de estado personal (`app`, `essays`, `stories`) vaciados a propósito.
  Vive dentro de `static/` (no en un `data/` de nivel raíz) porque el build estático de Vercel con
  preset "Other" solo incluyó en el output las carpetas que ya conocía (`static/`, `index.html`) y
  descartó una carpeta `data/` puesta al mismo nivel — moverla adentro de `static/` lo resolvió.
- `static/` — copia sincronizada de los assets compartibles de `app/web/static/{css,js,img}`, salvo `static/js/main.js`
  (nuevo: un enrutador mínimo que solo monta la vista `escuela`, en vez del `app.js` completo con
  las diez pestañas de la app real). `tools/export_vercel_static.py` actualiza CSS, imágenes, utilidades
  y las vistas `escuela`/`escuelas`; así el sitio público no conserva una interfaz vieja con datos nuevos.
- `vercel.json` — reescribe `/api/sitios` y `/api/sitios/:id` hacia los archivos de `static/data/`,
  para que `api.js` y `views/escuela.js` funcionen exactamente igual que en la app real sin tocarlos.

Para regenerar `static/data/` después de editar `content/schools/*.json`: levanta el servidor real
(`python app/server.py --port 8120`) y corre `python tools/export_vercel_static.py` desde la raíz
del proyecto. Ese script también quita cualquier prefijo `http://127.0.0.1:8120` que se cuele en una
URL (desde K7 el contenido ya usa rutas relativas `/static/img/…`; el strip queda como red de seguridad).

Despliegue: proyecto de Vercel con **Root Directory = `vercel-site`**, sin build command (sitio
estático).
