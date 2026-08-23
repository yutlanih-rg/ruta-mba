// Vista Aplicaciones: estado por escuela — ensayos, recomendadores, entrevista, documentos.
import { api } from '../api.js';
import { el, esc, fmtDate, dateMark, toast, viaLabel, tzShort } from '../util.js';

const OPTS = {
  essays: ['sin empezar', 'banco de historias', 'borrador 1', 'borrador 2', 'revisado', 'final', 'cargado'],
  recs: ['sin contactar', 'contactados', 'confirmados', 'briefeados', 'enviadas'],
  interview: ['no aplica aún', 'invitado', 'preparando', 'hecha', 'sin invitación'],
  docs: ['pendientes', 'en trámite', 'listos', 'cargados'],
};

export async function render(root, params, ctx) {
  const d = await api.get('/api/applications');
  root.innerHTML = '';
  root.appendChild(el(`<div class="view-head"><div><span class="eyebrow">${d.applications.length} ${d.applications.length === 1 ? 'capturada' : 'capturadas'}</span><h1 style="margin-top:.5rem">Aplicaciones</h1></div></div>`));

  // alta
  const addForm = el(`<form class="form-row" style="margin-bottom:1.5rem">
    <select name="school_id" required><option value="">Agregar escuela…</option>${d.available_schools.map(s => `<option value="${s.id}">${esc(s.short_name || s.name)} · ${s.region === 'us' ? 'EE.UU.' : 'Europa'} · ${s.duration_months} m</option>`).join('')}</select>
    <select name="status">${d.statuses.map(s => `<option value="${s}" ${s === 'aplicando' ? 'selected' : ''}>${s}</option>`).join('')}</select>
    <button class="btn sm" type="submit">Agregar <span class="arr">↑</span></button>
    <span class="xs faint">Agregar una escuela la convierte en ancla candidata del calendario.</span>
  </form>`);
  root.appendChild(addForm);
  addForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const f = e.target; if (!f.school_id.value) return;
    try { await api.post('/api/applications', { school_id: f.school_id.value, status: f.status.value }); toast('Aplicación creada'); rr(root, params, ctx); } catch (err) { toast(err.message); }
  });

  if (!d.applications.length) {
    root.appendChild(el(`<div class="shell reveal"><div class="core"><p class="empty">Aún no hay aplicaciones capturadas. Mientras tanto el calendario usa el deadline más temprano de todas las escuelas como ancla.</p></div></div>`));
  }
  for (const a of d.applications) root.appendChild(appCard(a, d, root, params, ctx));

  // documentos generales
  root.appendChild(docsBlock(d.documents, null, root, params, ctx));
}

function sel(name, value, opts, aid) {
  return `<select data-field="${name}" data-aid="${aid}">${opts.map(o => `<option value="${o}" ${o === value ? 'selected' : ''}>${o}</option>`).join('')}${value && !opts.includes(value) ? `<option selected>${esc(value)}</option>` : ''}</select>`;
}

const STEPS = { essays: OPTS.essays, recs: OPTS.recs, interview: OPTS.interview, docs: OPTS.docs };
function pct(kind, value) {
  const arr = STEPS[kind]; const i = arr.indexOf(value); if (i < 0) return 0;
  if (kind === 'interview' && (value === 'no aplica aún' || value === 'sin invitación')) return 0;
  return Math.round(100 * i / (arr.length - 1));
}
function meter(kind, field, value, aid, sub) {
  const p = pct(kind, value || STEPS[kind][0]);
  return `<div class="meter ${p >= 100 ? 'full' : ''}"><span class="lbl">${{ essays: 'Ensayos', recs: 'Recomendadores', interview: 'Entrevista', docs: 'Documentos' }[kind]}</span>
    <div class="bar"><i style="width:${p}%"></i></div>${sel(field, value || STEPS[kind][0], STEPS[kind], aid)}${sub ? `<span class="xs faint">${sub}</span>` : ''}</div>`;
}

function appCard(a, d, root, params, ctx) {
  const r = a.round, t = a.target_round;
  const stale = r && t && r.id !== t.id;
  const dleft = r ? Math.round((new Date(r.deadline) - new Date(d.today)) / 86400000) : null;
  const c = el(`<div class="shell reveal" style="margin-bottom:1.1rem"><div class="core">
    <div class="app-grid">
      <div>
        <div style="display:flex;gap:1rem;align-items:flex-start">
          <div class="days-big num">${dleft == null ? '—' : dleft}<small>${dleft == null ? '' : 'días'}</small></div>
          <div>
            <b style="font-family:var(--serif);font-size:1.3rem;letter-spacing:-.02em"><a href="#escuela/${a.school_id}">${esc(a.school.short_name || a.school.name)}</a></b>
            <div class="small muted">${r ? `${esc(r.label || r.round)} · ${dateMark(r, { year: true })}${r.time ? ` ${esc(r.time)} ${esc(tzShort(r.tz))}` : ''}` : '<span class="pending"></span>'}</div>
            ${stale ? `<div class="xs" style="color:var(--warn)">La ronda capturada no es la de la vía activa (${esc(t.label)} ${esc(fmtDate(t.deadline))}).</div>` : ''}
          </div>
        </div>
        <div class="form-row" style="margin-top:.8rem">
          <select data-field="status" data-aid="${a.id}">${d.statuses.map(s => `<option value="${s}" ${s === a.status ? 'selected' : ''}>${s}</option>`).join('')}</select>
          <input type="number" data-field="priority" data-aid="${a.id}" value="${a.priority || ''}" placeholder="prio" style="width:4.5rem" title="Prioridad (1 = más alta)">
          <button class="btn danger xs" data-del="${a.id}">quitar</button>
        </div>
      </div>
      ${meter('essays', 'essays_status', a.essays_status, a.id, a.essays.length ? `${a.essays.filter(e => e.kind === 'required' || e.kind === 'short_answer').length} obligatorios${a.essays.some(e => e.kind === 'video') ? ' · video' : ''}` : 'prompts no cargados')}
      ${meter('recs', 'recs_status', a.recs_status, a.id, '')}
      ${meter('interview', 'interview_status', a.interview_status, a.id, '')}
      ${meter('docs', 'docs_status', a.docs_status, a.id, `${a.docs.length} ${a.docs.length === 1 ? 'documento propio' : 'documentos propios'}`)}
    </div>
    <details style="margin-top:1rem"><summary>Notas, prompts y documentos de esta escuela</summary>
      <textarea data-field="notes" data-aid="${a.id}" rows="3" style="width:100%" placeholder="Notas: recomendadores elegidos, ángulo de los ensayos, dudas…">${esc(a.notes || '')}</textarea>
      ${a.essays.length ? `<div class="prose" style="margin-top:.75rem">${a.essays.map(e => `<p style="margin-bottom:.5rem"><span class="xs faint" style="font-family:var(--sans)">${esc(e.title || e.kind)}${e.word_limit ? ' · ' + e.word_limit + ' palabras' : ''}${e.char_limit ? ' · ' + e.char_limit + ' caracteres' : ''}</span><br><span class="q">${esc(e.prompt)}</span></p>`).join('')}</div>` : '<p class="xs faint" style="margin-top:.5rem">Sin prompts cargados para esta escuela en essays.json.</p>'}
      <div id="docs-${a.id}"></div>
    </details>
  </div></div>`);
  c.querySelector('#docs-' + a.id).appendChild(docsBlock(a.docs, a.school_id, root, params, ctx, true));
  c.querySelectorAll('[data-field]').forEach(inp => inp.addEventListener('change', async (e) => {
    const f = e.target.dataset.field; let v = e.target.value;
    if (f === 'priority') v = v === '' ? null : Number(v);
    try { await api.put('/api/applications/' + e.target.dataset.aid, { [f]: v }); toast('Guardado'); rr(root, params, ctx); } catch (err) { toast(err.message); }
  }));
  c.querySelector('[data-del]').addEventListener('click', async (e) => {
    if (!confirm('Quitar esta aplicación. No borra la escuela ni sus fechas.')) return;
    try { await api.del('/api/applications/' + e.currentTarget.dataset.del); rr(root, params, ctx); } catch (err) { toast(err.message); }
  });
  return c;
}
function rr(root, params, ctx) { render(root, params, ctx).then(() => ctx.reveal && ctx.reveal()); }

function docsBlock(docs, schoolId, root, params, ctx, inner) {
  const b = el(`<div class="${inner ? '' : 'shell reveal'}" style="${inner ? 'margin-top:.75rem' : ''}"><div class="${inner ? '' : 'core'}">
    <span class="eyebrow">${schoolId ? 'Documentos de esta escuela' : 'Documentos generales'}</span>
    <ul class="list" style="margin-top:.5rem">${docs.length ? docs.map(x => `<li class="${x.status === 'obtenido' ? 'done' : ''}">
      <select data-doc="${x.id}" style="width:9rem"><option ${x.status === 'pendiente' ? 'selected' : ''}>pendiente</option><option ${x.status === 'en trámite' ? 'selected' : ''}>en trámite</option><option ${x.status === 'obtenido' ? 'selected' : ''}>obtenido</option></select>
      <span class="what">${esc(x.name)} <span class="xs faint">${esc(x.kind || '')}${x.required_by ? ' · para ' + esc(fmtDate(x.required_by)) : ''}${x.location ? ' · ' + esc(x.location) : ''}</span></span>
      <button class="btn danger sm" data-doc-del="${x.id}">×</button></li>`).join('') : `<li class="empty">${schoolId ? 'Sin documentos propios.' : 'Título UNAM, certificado, pasaporte, CV… captúralos aquí con su fecha límite.'}</li>`}</ul>
    <form class="form-row" style="margin-top:.5rem">
      <input type="text" name="name" placeholder="Documento" required style="flex:1;min-width:10rem">
      <input type="text" name="kind" placeholder="tipo (título, pasaporte…)" style="width:11rem">
      <input type="date" name="required_by" title="fecha límite">
      <button class="btn sm ghost" type="submit">Agregar</button>
    </form></div></div>`);
  b.querySelector('form').addEventListener('submit', async (e) => {
    e.preventDefault(); const f = e.target;
    try { await api.post('/api/documents', { name: f.name.value, kind: f.kind.value || null, required_by: f.required_by.value || null, school_id: schoolId }); rr(root, params, ctx); } catch (err) { toast(err.message); }
  });
  b.querySelectorAll('[data-doc]').forEach(s => s.addEventListener('change', async (e) => {
    try { await api.put('/api/documents/' + e.target.dataset.doc, { status: e.target.value }); toast('Guardado'); rr(root, params, ctx); } catch (err) { toast(err.message); }
  }));
  b.querySelectorAll('[data-doc-del]').forEach(x => x.addEventListener('click', async (e) => {
    try { await api.del('/api/documents/' + e.target.dataset.docDel); rr(root, params, ctx); } catch (err) { toast(err.message); }
  }));
  return b;
}
