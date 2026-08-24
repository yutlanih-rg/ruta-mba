// Cliente mínimo de la API local. Sin dependencias.

// Etiquetas de procedencia entre corchetes. En pantalla no va ninguna: [doc] e [inferido] son rastro de
// investigación, y [pendiente] resultó cansado de leer repartido por toda la prosa (166 apariciones).
// El JSON en content/ las conserva intactas: siguen siendo el rastro de la investigación.
//
// Con [pendiente] no basta con borrar el corchete. La etiqueta suele encabezar la oración, así que
// quitarla sola dejaba frases colgando en minúscula ("…y ya. cifras de cuánto se gasta de más"). Se
// quita la oración entera cuando la etiqueta la encabeza, y también cuando lo que queda es un muñón de
// cuatro palabras ("Rentas concretas."). Si la etiqueta va a media frase, se quita solo la etiqueta y
// la oración sobrevive, porque ahí sí dice algo.
//
// Lo que falta por confirmar no desaparece del producto: se cuenta en `tools/frescura.py`, se sirve en
// `GET /api/frescura` y se lee junto, en un solo lugar, al pie de Calendario.
const RE_TAG = /\[([^\]]*)\]/g;
const FIN_ORACION = /[.;:!?]/;

function cleanText(s) {
  let t = String(s);
  // 1) fuera las oraciones que solo existen para decir que algo esta pendiente
  for (let guard = 0; guard < 20; guard++) {
    RE_TAG.lastIndex = 0;
    let m, hallado = null;
    while ((m = RE_TAG.exec(t))) {
      if (/pendiente/i.test(m[1])) { hallado = m; break; }
    }
    if (!hallado) break;
    const ini = hallado.index, fin = ini + hallado[0].length;
    let desde = 0;
    for (let i = ini - 1; i >= 0; i--) {
      if (FIN_ORACION.test(t[i])) { desde = i + 1; break; }
    }
    let hasta = t.length;
    for (let i = fin; i < t.length; i++) {
      if (FIN_ORACION.test(t[i])) { hasta = i + 1; break; }
    }
    const encabeza = t.slice(desde, ini).trim() === '';
    const resto = (t.slice(desde, ini) + t.slice(fin, hasta)).replace(/[.;:!?]\s*$/, '').trim();
    const munion = resto.split(/\s+/).filter(Boolean).length <= 4;
    t = (encabeza || munion) ? t.slice(0, desde) + ' ' + t.slice(hasta)
                             : t.slice(0, ini) + t.slice(fin);
  }
  // 2) fuera el resto de etiquetas de procedencia
  return t.replace(RE_TAG, '')
    .replace(/\(\s*\)/g, '')
    .replace(/ {2,}/g, ' ')
    .replace(/\s+([.,;:!?])/g, '$1')
    .replace(/([.;:!?])\1+/g, '$1')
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
