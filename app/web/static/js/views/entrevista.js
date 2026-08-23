// Vista Entrevista: sesiones por escuela; modo escrito (3 preguntas, sin reloj) o cronometrado (5 preguntas, 60 s cada una,
// al estilo Kellogg/IESE/MIT). Feedback en inglés.
import { api } from '../api.js';
import { el, esc, toast, num, fmtDate } from '../util.js';

let active = null;   // id de sesión abierta
let timer = null;

export async function render(root, params, ctx) {
  const d = await api.get('/api/entrevista');
  root.innerHTML = '';
  if (params && params[0]) active = Number(params[0]);
  root.appendChild(el(`<div class="view-head"><div><span class="eyebrow">Simulador</span><h1 style="margin-top:.5rem">Entrevista</h1></div>
    <span class="spacer"></span><span class="sub">en inglés · ${d.sessions.length} ${d.sessions.length === 1 ? 'sesión' : 'sesiones'}${d.ai.available ? '' : ' · sin clave de IA: sin feedback ni preguntas generadas'}</span></div>`));

  root.appendChild(el(`<section class="bento">
    <div class="shell reveal b5"><div class="core">
      <span class="eyebrow">Nueva sesión</span>
      <form class="form-row" id="new" style="margin-top:.75rem">
        <select name="school_id"><option value="general">General</option>${d.schools.map(s => `<option value="${s.id}" ${d.captured.includes(s.id) ? 'style="font-weight:600"' : ''}>${esc(s.short_name)}${d.captured.includes(s.id) ? ' ·' : ''}</option>`).join('')}</select>
        <select name="mode"><option value="escrita">Escrita (3 preguntas, sin reloj)</option><option value="cronometrada">Cronometrada (5 × 60 s)</option></select>
        <label class="xs faint" style="display:inline-flex;align-items:center;gap:.3rem"><input type="checkbox" name="generate" class="check" ${d.ai.available ? 'checked' : 'disabled'}>preguntas generadas por IA</label>
        <button class="btn sm" type="submit">Empezar <span class="arr">→</span></button>
      </form>
      <p class="xs faint" style="margin-top:.6rem">Modo cronometrado: la pregunta aparece, tienes 60 s para escribir (en video essay real hablarías). Al terminar, feedback en inglés.</p>
    </div></div>
    <div class="shell reveal b7"><div class="core">
      <span class="eyebrow">Sesiones</span>
      <ul class="list" style="margin-top:.5rem">${d.sessions.length ? d.sessions.map(s => `<li class="${active === s.id ? 'active' : ''}"><span class="when">${esc(fmtDate(s.started_at))}</span><span class="what" style="cursor:pointer" data-open="${s.id}">${esc(s.school_id || 'general')} · ${esc(s.mode)} · ${s.questions.length} preguntas ${s.has_feedback ? '<span class="tag ok">feedback</span>' : s.finished_at ? '' : '<span class="tag">en curso</span>'}</span><button class="btn danger xs" data-del="${s.id}">×</button></li>`).join('') : '<li class="empty">Sin sesiones todavía.</li>'}</ul>
    </div></div>
  </section>`));
  root.appendChild(el(`<section class="bento"><div class="shell reveal b12"><div class="core" id="room"><p class="empty">Empieza una sesión o abre una existente.</p></div></div></section>`));

  const rr = () => render(root, params, ctx).then(() => ctx.reveal && ctx.reveal());
  root.querySelector('#new').addEventListener('submit', async (e) => { e.preventDefault(); const f = e.target; try { const s = await api.post('/api/entrevista/start', { school_id: f.school_id.value, mode: f.mode.value, generate: f.generate.checked }); active = s.id; location.hash = '#entrevista/' + s.id; } catch (err) { toast(err.message); } });
  root.querySelectorAll('[data-open]').forEach(x => x.addEventListener('click', () => { active = Number(x.dataset.open); location.hash = '#entrevista/' + active; }));
  root.querySelectorAll('[data-del]').forEach(b => b.addEventListener('click', async (e) => { try { await api.del('/api/entrevista/' + e.currentTarget.dataset.del); if (active === Number(e.currentTarget.dataset.del)) active = null; rr(); } catch (err) { toast(err.message); } }));
  if (active) await openRoom(root.querySelector('#room'), active, d);
}

async function openRoom(box, sid, d) {
  clearInterval(timer);
  let s;
  try { s = await api.get('/api/entrevista/' + sid); } catch (e) { box.innerHTML = `<p class="note warn">${esc(e.message)}</p>`; return; }
  const timed = s.mode === 'cronometrada' && !s.finished_at;
  box.innerHTML = `<span class="eyebrow">${esc(s.school_id || 'general')} · ${esc(s.mode)}${s.finished_at ? ' · terminada' : ''}</span>
    ${timed ? `<div class="display l num" id="clock" style="margin-top:.5rem">60<span class="unit">s</span></div>` : ''}
    <div id="qs" style="margin-top:1rem"></div>
    <div class="form-row" style="margin-top:1rem;justify-content:flex-end">
      <button class="btn ghost sm" id="save">Guardar respuestas</button>
      <button class="btn sm" id="fb" ${d.ai.available ? '' : 'disabled'}>Terminar y pedir feedback <span class="arr">→</span></button>
    </div>
    <div id="fbbox" style="margin-top:1rem">${s.feedback ? `<div class="note accent"><span class="eyebrow" style="margin-bottom:.4rem">Feedback (English)</span><div class="small" style="white-space:pre-wrap">${esc(s.feedback)}</div></div>` : ''}</div>`;
  const qs = box.querySelector('#qs');
  const answers = [...s.answers];
  const renderQ = (i) => `<div class="q-block" data-i="${i}" style="margin-bottom:1rem"><p class="prose"><b>Q${i + 1}.</b> <span class="q">${esc(s.questions[i])}</span></p><textarea data-a="${i}" rows="${timed ? 4 : 5}" style="width:100%;margin-top:.4rem" placeholder="Answer in English…">${esc(answers[i] || '')}</textarea></div>`;
  if (!timed) {
    qs.innerHTML = s.questions.map((_, i) => renderQ(i)).join('');
  } else {
    let i = 0;
    const show = () => { qs.innerHTML = renderQ(i) + `<p class="xs faint">Pregunta ${i + 1} de ${s.questions.length}. Al llegar a 0 pasa a la siguiente.</p>`; qs.querySelector('textarea').focus(); let left = 60; const clock = box.querySelector('#clock'); clock.firstChild.textContent = left; timer = setInterval(() => { left--; clock.firstChild.textContent = left; if (left <= 0) { clearInterval(timer); answers[i] = qs.querySelector('textarea').value; i++; if (i < s.questions.length) show(); else { qs.innerHTML = s.questions.map((_, k) => renderQ(k)).join(''); box.querySelector('#clock').innerHTML = 'listo'; } } }, 1000); };
    show();
  }
  const collect = () => { box.querySelectorAll('[data-a]').forEach(t => { answers[Number(t.dataset.a)] = t.value; }); return answers; };
  box.querySelector('#save').addEventListener('click', async () => { try { await api.put('/api/entrevista/' + sid, { answers: collect() }); toast('Guardado'); } catch (e) { toast(e.message); } });
  const fb = box.querySelector('#fb');
  fb.addEventListener('click', async () => { clearInterval(timer); fb.disabled = true; fb.textContent = 'Evaluando…'; try { const r = await api.post(`/api/entrevista/${sid}/feedback`, { answers: collect() }); toast(`Feedback · US$${num(r.cost_usd, 3)}`); openRoom(box, sid, d); } catch (e) { toast(e.message); fb.disabled = false; fb.innerHTML = 'Terminar y pedir feedback <span class="arr">→</span>'; } });
}
