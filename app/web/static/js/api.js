// Cliente mínimo de la API local. Sin dependencias.

// Etiquetas de procedencia entre corchetes. [doc] e [inferido] son rastro de investigación y se quitan
// de la pantalla (el JSON en content/ las conserva intactas).
//
// [pendiente] es distinto y NO se quita, por dos razones. La primera es de contrato: marca un hueco de
// dato, y "si un dato no existe, se muestra vacío y marcado como pendiente". La segunda es de lectura:
// la etiqueta suele encabezar la oración, así que borrarla dejaba frases colgando en minúscula
// ("…y ya. cifras de cuánto se gasta de más"). Se deja tal cual, que además es el mismo token que la
// hoja de estilo pinta con `.pending::before { content: "[pendiente] " }`: una sola convención en toda
// la app, en tablas y en prosa.
function cleanText(s) {
  return s
    .replace(/\[([^\]]*)\]/g, (m, inner) => (/pendiente/i.test(inner) ? m : ''))
    .replace(/ {2,}/g, ' ')
    .replace(/[ \t]+([.,;:!?])/g, '$1')
    .trim();
}
function deepClean(v) {
  if (typeof v === 'string') return cleanText(v);
  if (Array.isArray(v)) return v.map(deepClean);
  if (v && typeof v === 'object') { const o = {}; for (const k in v) o[k] = deepClean(v[k]); return o; }
  return v;
}

async function call(method, path, body) {
  const opt = { method, headers: {} };
  if (body !== undefined) { opt.headers['Content-Type'] = 'application/json'; opt.body = JSON.stringify(body); }
  const r = await fetch(path, opt);
  let data = null;
  try { data = await r.json(); } catch (e) { data = null; }
  if (!r.ok) { const err = new Error((data && data.error) || ('HTTP ' + r.status)); err.status = r.status; err.data = data; throw err; }
  return method === 'GET' ? deepClean(data) : data;
}
export const api = {
  get: (p) => call('GET', p),
  post: (p, b) => call('POST', p, b || {}),
  put: (p, b) => call('PUT', p, b || {}),
  del: (p) => call('DELETE', p),
};
