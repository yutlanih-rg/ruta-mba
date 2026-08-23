// Vista Historias: banco SAR (situación, acción, resultado, aprendizaje), cobertura por tema, extracción desde la wiki con IA.
import { api } from '../api.js';
import { el, esc, toast, num } from '../util.js';

const THEME_ES = { leadership: 'liderazgo', teamwork: 'equipo', failure: 'fracaso', impact: 'impacto', curiosity: 'curiosidad', initiative: 'iniciativa', conflict: 'conflicto', ethics: 'ética', analytical: 'analítico', growth: 'crecimiento', community: 'comunidad', 'why-mba': 'por qué MBA' };
let filterTheme = '';

export async function render(root, params, ctx) {
  const d = await api.get('/api/historias');
  root.innerHTML = '';
  root.appendChild(el(`<div class="view-head"><div><span class="eyebrow">Banco de historias</span><h1 style="margin-top:.5rem">Historias</h1></div>
    <span class="spacer"></span><span class="sub">${d.stories.length} ${d.stories.length === 1 ? 'historia' : 'historias'} · ${d.stories.filter(s => s.status === 'lista').length} listas</span></div>`));

  // ---------- cobertura + fuentes
  const aiOk = d.ai.available;
  root.appendChild(el(`<section class="bento">
    <div class="shell reveal b7"><div class="core">
      <span class="eyebrow">Cobertura por tema</span>
      <p class="small muted" style="margin:.5rem 0 .75rem">Un ensayo necesita historias distintas para temas distintos. Los huecos se ven aquí; el de <b>fracaso</b> (PepsiCo) es el que más cuesta y más vale.</p>
      <div class="filters" style="margin:0">${d.themes.map(t => `<button class="chip ${filterTheme === t ? 'on' : ''}" data-th="${t}">${esc(THEME_ES[t] || t)} <b>${d.coverage[t]}</b></button>`).join('')}${filterTheme ? '<button class="chip" data-th="">todas</button>' : ''}</div>
    </div></div>
    <div class="shell reveal b5"><div class="core">
      <span class="eyebrow">Extraer de la wiki con IA</span>
      <p class="small muted" style="margin:.5rem 0 .6rem">${d.brain.available ? `Segundo cerebro leído en solo lectura: ${d.brain.pages} páginas, ${d.sources.length} candidatas con sustancia.` : 'No se encontró el segundo cerebro (setting brain_dir).'} ${aiOk ? `IA: ${esc(d.ai.model)} · gastado este mes US$${num(d.ai.usage.cost_usd, 3)} de ${num(d.ai.usage.budget_usd, 2)}.` : '<b>Sin clave de IA</b>: crea app/web/anthropic-key.txt. Mientras, captura historias a mano.'}</p>
      <div class="form-row"><select id="src-sel" multiple size="6" style="flex:1;min-width:14rem">${d.sources.map(s => `<option value="${esc(s.path)}">${esc(s.section)}/${esc(s.title)} (${s.words} pal.)</option>`).join('')}</select></div>
      <div class="form-row" style="margin-top:.6rem"><button class="btn sm" id="extract-btn" ${aiOk ? '' : 'disabled'}>Extraer candidatas <span class="arr">→</span></button><span class="xs faint">Ctrl+clic para varias páginas (máx. 6 por corrida).</span></div>
    </div></div>
  </section>`));

  // ---------- historias
  let list = d.stories.filter(s => !filterTheme || s.themes.includes(filterTheme));
  const card = (s) => `<div class="shell reveal" style="margin-bottom:1rem"><div class="core">
    <div class="form-row" style="justify-content:space-between;align-items:flex-start">
      <div style="flex:1;min-width:16rem"><input type="text" data-sf="title" data-sid="${s.id}" value="${esc(s.title)}" style="width:100%;font-family:var(--serif);font-size:1.15rem;letter-spacing:-.01em;border:0;background:transparent;padding:0"></div>
      <div class="form-row">
        <select data-sf="status" data-sid="${s.id}">${['candidata', 'borrador', 'lista'].map(x => `<option ${x === s.status ? 'selected' : ''}>${x}</option>`).join('')}</select>
        <input type="text" data-sf="year" data-sid="${s.id}" value="${esc(s.year || '')}" placeholder="año" style="width:5rem">
        <span class="tag ${s.origin === 'ia' ? 'ghost' : ''}">${s.origin === 'ia' ? 'extraída por IA' : 'manual'}</span>
        <button class="btn danger xs" data-sdel="${s.id}">×</button>
      </div>
    </div>
    <div class="bento" style="margin-top:.75rem;gap:.75rem">
      ${['situation', 'action', 'result', 'learning'].map(f => `<div class="b6"><span class="label">${{ situation: 'Situación', action: 'Acción', result: 'Resultado', learning: 'Aprendizaje' }[f]}</span><textarea data-sf="${f}" data-sid="${s.id}" rows="3" style="width:100%;margin-top:.3rem;font-family:var(--serif);font-size:.98rem">${esc(s[f] || '')}</textarea></div>`).join('')}
    </div>
    <div class="form-row" style="margin-top:.6rem">${d.themes.map(t => `<label class="chip ${s.themes.includes(t) ? 'on' : ''}" style="cursor:pointer"><input type="checkbox" data-sth="${t}" data-sid="${s.id}" ${s.themes.includes(t) ? 'checked' : ''} style="display:none">${esc(THEME_ES[t] || t)}</label>`).join('')}
      <span class="xs faint" style="margin-left:auto">${s.sources.length ? 'fuente: ' + s.sources.map(esc).join(', ') : 'sin fuente en la wiki'}</span></div>
  </div></div>`;
  const wrap = el(`<section>${list.length ? list.map(card).join('') : '<div class="shell reveal"><div class="core"><p class="empty">Sin historias todavía. Extrae candidatas de la wiki o captura una a mano.</p></div></div>'}</section>`);
  root.appendChild(wrap);

  // alta manual
  root.appendChild(el(`<section class="bento"><div class="shell reveal b12 flat"><div class="core">
    <span class="eyebrow">Nueva historia a mano</span>
    <form class="form-row" id="s-form" style="margin-top:.6rem"><input type="text" name="title" placeholder="Título corto (p. ej. Puente de Acero AISC 2021: el modelo que falló)" required style="flex:1;min-width:16rem"><input type="text" name="year" placeholder="año" style="width:5rem"><button class="btn sm" type="submit">Agregar <span class="arr">↑</span></button></form>
  </div></div></section>`));

  // ---------- handlers
  const rr = () => render(root, params, ctx).then(() => ctx.reveal && ctx.reveal());
  root.querySelectorAll('[data-th]').forEach(b => b.addEventListener('click', () => { filterTheme = b.dataset.th; rr(); }));
  root.querySelector('#s-form').addEventListener('submit', async (e) => { e.preventDefault(); const f = e.target; try { await api.post('/api/historias', { title: f.title.value, year: f.year.value || null }); toast('Historia creada'); rr(); } catch (err) { toast(err.message); } });
  root.querySelectorAll('[data-sf]').forEach(i => i.addEventListener('change', async (e) => { const f = e.target.dataset.sf; try { await api.put('/api/historias/' + e.target.dataset.sid, { [f]: e.target.value }); toast('Guardado'); if (f === 'status') rr(); } catch (err) { toast(err.message); } }));
  root.querySelectorAll('[data-sth]').forEach(cb => cb.addEventListener('change', async (e) => {
    const sid = e.target.dataset.sid; const s = d.stories.find(x => String(x.id) === sid); const set = new Set(s.themes);
    if (e.target.checked) set.add(e.target.dataset.sth); else set.delete(e.target.dataset.sth);
    try { await api.put('/api/historias/' + sid, { themes: [...set] }); s.themes = [...set]; e.target.parentElement.classList.toggle('on', e.target.checked); } catch (err) { toast(err.message); }
  }));
  root.querySelectorAll('[data-sdel]').forEach(b => b.addEventListener('click', async (e) => { if (!confirm('¿Borrar esta historia?')) return; try { await api.del('/api/historias/' + e.currentTarget.dataset.sdel); rr(); } catch (err) { toast(err.message); } }));
  const ex = root.querySelector('#extract-btn');
  ex.addEventListener('click', async () => {
    const paths = [...root.querySelector('#src-sel').selectedOptions].map(o => o.value);
    if (!paths.length) { toast('Elige al menos una página'); return; }
    ex.disabled = true; ex.textContent = 'Leyendo y extrayendo…';
    try { const r = await api.post('/api/historias/extract', { paths }); toast(`${r.created.length} candidatas nuevas · US$${num(r.ai_usage.cost_usd, 3)} este mes`); rr(); } catch (err) { toast(err.message); ex.disabled = false; ex.textContent = 'Extraer candidatas →'; }
  });
}
