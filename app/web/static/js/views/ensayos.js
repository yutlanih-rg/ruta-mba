// Vista Ensayos: por prompt, editor con conteo vs límite, versiones, feedback de IA contra el prompt y el banco de historias.
import { api } from '../api.js';
import { el, esc, toast, num, fmtDate } from '../util.js';

let current = null;

export async function render(root, params, ctx) {
  const d = await api.get('/api/ensayos');
  root.innerHTML = '';
  const sel = params && params[0] ? params[0] : current;
  root.appendChild(el(`<div class="view-head"><div><span class="eyebrow">Coach de ensayos</span><h1 style="margin-top:.5rem">Ensayos</h1></div>
    <span class="spacer"></span><span class="sub">${d.essays.filter(e => e.captured).length} prompts de tus escuelas · ${d.stories_ready} historias en borrador o listas${d.ai.available ? '' : ' · sin clave de IA'}</span></div>`));

  // lista de prompts
  const byCaptured = [d.essays.filter(e => e.captured), d.essays.filter(e => !e.captured)];
  const item = (e) => `<li class="${sel === e.id ? 'active' : ''}" style="cursor:pointer" data-open="${e.id}">
    <span class="when">${esc(e.school || e.school_id)}</span>
    <span class="what">${esc(e.title || e.kind)} <span class="xs faint">${esc(e.kind)}${e.word_limit ? ' · ' + e.word_limit + ' pal.' : ''}${e.char_limit ? ' · ' + e.char_limit + ' car.' : ''}</span></span>
    <span class="who">${e.latest ? `v${e.latest.version} · ${e.latest.word_count} pal.${e.latest.feedback_at ? ' · con feedback' : ''}` : 'sin borrador'}</span></li>`;
  root.appendChild(el(`<section class="bento">
    <div class="shell reveal b4"><div class="core">
      <span class="eyebrow">Prompts</span>
      ${byCaptured[0].length ? `<ul class="list" style="margin-top:.5rem">${byCaptured[0].map(item).join('')}</ul>` : '<p class="empty" style="margin-top:.5rem">Aún no hay aplicaciones capturadas; abajo están todos los prompts.</p>'}
      <details style="margin-top:.75rem" ${byCaptured[0].length ? '' : 'open'}><summary>Otras escuelas (${byCaptured[1].length})</summary><ul class="list">${byCaptured[1].map(item).join('')}</ul></details>
    </div></div>
    <div class="shell reveal b8"><div class="core" id="editor"><p class="empty">Elige un prompt a la izquierda.</p></div></div>
  </section>`));
  root.querySelectorAll('[data-open]').forEach(li => li.addEventListener('click', () => { current = li.dataset.open; location.hash = '#ensayos/' + current; }));
  if (sel) await openEditor(root.querySelector('#editor'), sel, d);
}

async function openEditor(box, eid, d) {
  let data;
  try { data = await api.get('/api/ensayos/' + eid); } catch (e) { box.innerHTML = `<p class="note warn">${esc(e.message)}</p>`; return; }
  const e = data.essay, drafts = data.drafts, last = drafts[0];
  const limit = e.word_limit, climit = e.char_limit;
  box.innerHTML = `
    <span class="eyebrow">${esc(e.school_id)} · ${esc(e.kind)}${e.cycle ? ' · ' + esc(e.cycle) : ''}</span>
    <p class="prose" style="margin-top:.6rem"><span class="q">${esc(e.prompt)}</span></p>
    <p class="xs faint" style="margin-top:.3rem">${limit ? 'Límite ' + limit + ' palabras' : ''}${climit ? 'Límite ' + climit + ' caracteres' : ''}${e.notes ? ' · ' + esc(e.notes) : ''}${e.source_url ? ` · <a href="${esc(e.source_url)}" target="_blank" rel="noopener">fuente ↗</a>` : ''}</p>
    <textarea id="ed" rows="14" style="width:100%;margin-top:.9rem;font-family:var(--serif);font-size:1.05rem;line-height:1.6" placeholder="Escribe aquí. Se guarda una versión nueva cada vez que pides feedback o guardas.">${esc(last ? last.text : '')}</textarea>
    <div class="form-row" style="margin-top:.6rem;justify-content:space-between">
      <span class="small num" id="wc"></span>
      <span class="form-row">
        <button class="btn ghost sm" id="save">Guardar versión</button>
        <button class="btn sm" id="fb" ${d.ai.available ? '' : 'disabled title="Sin clave de IA"'}>Pedir feedback <span class="arr">→</span></button>
      </span>
    </div>
    <div id="fbbox" style="margin-top:1rem">${last && last.feedback ? renderFb(last) : ''}</div>
    ${drafts.length ? `<details style="margin-top:1rem"><summary>Versiones (${drafts.length})</summary><ul class="list">${drafts.map(v => `<li><span class="when">v${v.version}</span><span class="what small">${v.word_count} palabras · ${esc(fmtDate(v.created_at))}${v.feedback_at ? ' · feedback' : ''}</span><button class="btn ghost xs" data-load="${v.id}">cargar</button></li>`).join('')}</ul></details>` : ''}`;
  const ta = box.querySelector('#ed'), wc = box.querySelector('#wc');
  const count = () => { const t = ta.value; const w = (t.match(/\S+/g) || []).length; const c = t.length; let s = `${w} palabras`; if (limit) s += ` de ${limit}` + (w > limit ? ` · <b style="color:var(--bad)">+${w - limit}</b>` : ''); if (climit) s += ` · ${c} caracteres de ${climit}` + (c > climit ? ` · <b style="color:var(--bad)">+${c - climit}</b>` : ''); wc.innerHTML = s; };
  ta.addEventListener('input', count); count();
  box.querySelector('#save').addEventListener('click', async () => { try { const r = await api.post(`/api/ensayos/${eid}/draft`, { text: ta.value }); toast('Versión ' + r.version + ' guardada'); openEditor(box, eid, d); } catch (err) { toast(err.message); } });
  const fb = box.querySelector('#fb');
  fb.addEventListener('click', async () => {
    fb.disabled = true; fb.textContent = 'Leyendo…';
    try { const r = await api.post(`/api/ensayos/${eid}/feedback`, { text: ta.value }); toast(`Feedback listo · US$${num(r.cost_usd, 3)} · ${r.seconds}s`); openEditor(box, eid, d); } catch (err) { toast(err.message); fb.disabled = false; fb.innerHTML = 'Pedir feedback <span class="arr">→</span>'; }
  });
  box.querySelectorAll('[data-load]').forEach(b => b.addEventListener('click', () => { const v = drafts.find(x => String(x.id) === b.dataset.load); ta.value = v.text; count(); box.querySelector('#fbbox').innerHTML = v.feedback ? renderFb(v) : ''; }));
}

function renderFb(v) {
  return `<div class="note accent"><span class="eyebrow" style="margin-bottom:.4rem">Feedback · v${v.version} · ${esc(fmtDate(v.feedback_at))}</span><div class="prose small" style="white-space:pre-wrap;font-family:var(--sans);font-size:.9rem;max-width:none">${esc(v.feedback)}</div></div>`;
}
