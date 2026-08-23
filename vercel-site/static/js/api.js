// Cliente mínimo de la API local. Sin dependencias.

// Etiquetas de procedencia entre corchetes. [doc] e [inferido] son rastro de investigación y se quitan
// de la pantalla (el JSON en content/ las conserva intactas). [pendiente] NO se quita: marca un hueco de
// dato, y ocultarlo va contra la regla de la app — "si un dato no existe, se muestra vacío y marcado como
// pendiente". Además, borrarlo dejaba frases colgando en minúscula ("…y ya. cifras de cuánto se gasta"),
// porque la etiqueta suele encabezar la oración. Por eso se traduce a texto legible en vez de borrarse.
function cleanText(s) {
  return s
    .replace(/\[([^\]]*)\]/g, (m, inner, off, full) => {
      const t = inner.trim().toLowerCase();
      if (!t.includes('pendiente')) return '';
      const resto = t.startsWith('pendiente')
        ? inner.trim().slice('pendiente'.length).replace(/^[:\s—-]+/, '').trim()
        : '';
      const antes = full.slice(0, off).replace(/\s+$/, '');
      const despues = full.slice(off + m.length).replace(/^\s+/, '');
      const encabeza = despues.length > 0 && (antes === '' || /[.;:!?]$/.test(antes));
      if (encabeza) return (resto ? 'Pendiente ' + resto : 'Pendiente') + ':';
      return resto ? '(pendiente: ' + resto + ')' : '(pendiente)';
    })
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
