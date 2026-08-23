// Cliente mínimo de la API local. Sin dependencias.

// Quita etiquetas de procedencia entre corchetes ([doc], [inferido], [pendiente], [doc, Clear Admit]...)
// de todo texto que llega del servidor. El JSON fuente en content/ las conserva intactas (son rastro
// de investigación); esto solo limpia lo que se muestra en pantalla.
function cleanText(s) {
  return s
    .replace(/\[[^\]]*\]/g, '')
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
