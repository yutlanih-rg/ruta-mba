// Vista Patrocinio: evaluación de octubre, masa crítica (sin meta inventada), contactos, preguntas abiertas.
import { api } from '../api.js';
import { el, esc, fmtDate, days, daysShort, dateMark, toast, plural } from '../util.js';

export async function render(root, params, ctx) {
  const d = await api.get('/api/patrocinio');
  root.innerHTML = '';
  const ev = d.evaluation || {}, cm = d.critical_mass;
  root.appendChild(el(`<div class="view-head"><div><span class="eyebrow">${esc(d.firm || '')}</span><h1 style="margin-top:.5rem">Patrocinio</h1></div>
    <span class="spacer"></span><span class="sub">Sponsorship del MBA · lo que la firma paga, a cambio de tiempo</span></div>`));

  // ---------- evaluación + masa crítica
  const tgtTxt = cm.target == null ? '<span class="pending"></span>' : cm.target;
  root.appendChild(el(`<section class="bento">
    <div class="shell reveal b5 accent"><div class="core">
      <span class="eyebrow">Evaluación que define el sponsorship</span>
      <div class="display xl num ${ev.days == null ? 'zero' : ''}" style="margin-top:.75rem">${ev.days == null ? '—' : ev.days}<span class="unit">${ev.days == null ? '' : plural(ev.days, 'día', 'días')}</span></div>
      <p class="lede" style="margin-top:1rem">${ev.date ? dateMark(ev, { long: true }) : '<span class="pending"></span>'}. ${esc(ev.if_ok || '')}</p>
      <p class="small muted" style="margin-top:.6rem">${esc(ev.if_not || '')}</p>
    </div></div>
    <div class="shell reveal b7"><div class="core">
      <span class="eyebrow">Masa crítica de socios</span>
      <div class="hero-num" style="margin-top:.75rem;gap:2rem">
        <div class="mini-kpi"><b class="num" style="font-size:2.6rem">${cm.favor}</b><span class="xs faint">a favor</span></div>
        <div class="mini-kpi"><b class="num" style="font-size:2.6rem;color:var(--ink-2)">${cm.contacted}</b><span class="xs faint">contactados</span></div>
        <div class="mini-kpi"><b class="num" style="font-size:2.6rem;color:var(--ink-2)">${cm.partners}</b><span class="xs faint">socios y APs en la lista</span></div>
        <div class="mini-kpi"><b class="num" style="font-size:2.6rem;color:var(--ink-3)">${tgtTxt}</b><span class="xs faint">masa crítica (la fijas tú)</span></div>
      </div>
      <p class="small muted" style="margin-top:1rem">${esc(cm.text || '')} ${esc(cm.target_note || '')}</p>
      <div class="form-row" style="margin-top:.75rem"><input type="number" id="tgt" placeholder="nº de socios" style="width:8rem" value="${cm.target == null ? '' : cm.target}"><button class="btn ghost sm" id="tgt-btn">Fijar masa crítica</button></div>
    </div></div>
  </section>`));

  // ---------- grupos a cubrir
  root.appendChild(el(`<section class="bento"><div class="shell reveal b12"><div class="core">
    <span class="eyebrow">Grupos a cubrir</span>
    <div class="bento" style="margin-top:1rem;gap:.75rem">${d.groups.map(g => `<div class="b4" style="border-left:2px solid ${g.priority === 1 ? 'var(--accent)' : 'var(--ink-4)'};padding-left:.9rem">
      <b>${esc(g.label)}</b><div class="small muted">${esc(g.note || '')}</div>
      <div class="xs faint" style="margin-top:.3rem">${g.count} en la lista · ${g.favor} a favor · ${g.recommenders} ${g.recommenders === 1 ? 'posible carta' : 'posibles cartas'}</div></div>`).join('')}</div>
  </div></div></section>`));

  // ---------- contactos
  const roles = d.roles, sts = d.statuses;
  const rowHtml = (x) => `<tr>
    <td><input type="text" data-cf="name" data-cid="${x.id}" value="${esc(x.name)}" style="width:11rem"></td>
    <td><select data-cf="role" data-cid="${x.id}">${roles.map(r => `<option ${r === x.role ? 'selected' : ''}>${r}</option>`).join('')}</select></td>
    <td><input type="text" data-cf="level" data-cid="${x.id}" value="${esc(x.level || '')}" placeholder="nivel" style="width:6rem"></td>
    <td><input type="text" data-cf="project" data-cid="${x.id}" value="${esc(x.project || '')}" placeholder="proyecto" style="width:9rem"></td>
    <td><select data-cf="sponsor_status" data-cid="${x.id}">${sts.map(s => `<option ${s === x.sponsor_status ? 'selected' : ''}>${s}</option>`).join('')}</select></td>
    <td style="text-align:center"><input type="checkbox" class="check" data-cf="recommender" data-cid="${x.id}" ${x.recommender ? 'checked' : ''} title="candidato a carta"></td>
    <td><input type="date" data-cf="last_touch" data-cid="${x.id}" value="${esc(x.last_touch || '')}"></td>
    <td><input type="text" data-cf="next_step" data-cid="${x.id}" value="${esc(x.next_step || '')}" placeholder="siguiente paso" style="width:12rem"><input type="date" data-cf="next_step_date" data-cid="${x.id}" value="${esc(x.next_step_date || '')}" style="margin-left:.3rem"></td>
    <td><button class="btn danger xs" data-cdel="${x.id}">×</button></td></tr>`;
  root.appendChild(el(`<section class="bento"><div class="shell reveal b12"><div class="core">
    <span class="eyebrow">Personas</span>
    <p class="small muted" style="margin:.5rem 0 .75rem">La lista que falta en el segundo cerebro: nombre, rol y nivel, proyecto en común, reach out y respuesta, y si es candidato a carta. Sin nombres no hay masa crítica que medir.</p>
    <div class="table-wrap"><table class="cmp"><thead><tr><th>Nombre</th><th>Rol</th><th>Nivel</th><th>Proyecto</th><th>Sponsorship</th><th>Carta</th><th>Último contacto</th><th>Siguiente paso</th><th></th></tr></thead>
      <tbody>${d.contacts.length ? d.contacts.map(rowHtml).join('') : '<tr><td colspan="9" class="empty">Sin personas capturadas. Empieza por el par de socios que ya te apoyan.</td></tr>'}</tbody></table></div>
    <form class="form-row" id="c-form" style="margin-top:.9rem">
      <input type="text" name="name" placeholder="Nombre" required style="width:12rem">
      <select name="role">${roles.map(r => `<option value="${r}">${r}</option>`).join('')}</select>
      <input type="text" name="level" placeholder="nivel (Partner, AP, EM…)" style="width:11rem">
      <input type="text" name="project" placeholder="proyecto en común" style="width:11rem">
      <select name="sponsor_status">${sts.map(s => `<option value="${s}">${s}</option>`).join('')}</select>
      <label class="xs faint" style="display:inline-flex;align-items:center;gap:.3rem"><input type="checkbox" name="recommender" class="check">carta</label>
      <button class="btn sm" type="submit">Agregar <span class="arr">↑</span></button>
    </form>
  </div></div></section>`));

  // ---------- preguntas abiertas + mecánica
  root.appendChild(el(`<section class="bento">
    <div class="shell reveal b6"><div class="core">
      <span class="eyebrow">Preguntas abiertas</span>
      <ul class="list" style="margin-top:.5rem">${d.open_questions.map(q => `<li class="${q.state.resolved ? 'done' : ''}">
        <input type="checkbox" class="check" data-q="${q.id}" ${q.state.resolved ? 'checked' : ''}>
        <span class="what">${esc(q.text)}<br><input type="text" data-qa="${q.id}" value="${esc(q.state.answer || '')}" placeholder="respuesta, cuando la tengas" style="width:100%;margin-top:.3rem"></span></li>`).join('')}</ul>
    </div></div>
    <div class="shell reveal b6"><div class="core">
      <span class="eyebrow">Lo que se sabe de la mecánica</span>
      <ul class="list" style="margin-top:.5rem">${d.mechanics.map(m => `<li><span class="tag ${m.tag === 'dicho' ? 'accent' : m.tag === 'pendiente' ? 'ghost' : ''}">${esc(m.tag)}</span><span class="what small">${esc(m.text)}</span></li>`).join('')}</ul>
      <hr><span class="eyebrow">Guion para la conversación</span>
      <ol class="small" style="margin:.5rem 0 0 1.1rem;padding:0;color:var(--ink-2)">${d.talking_points.map(t => `<li style="margin-bottom:.3rem">${esc(t)}</li>`).join('')}</ol>
    </div></div>
  </section>`));

  // ---------- handlers
  const rr = () => render(root, params, ctx).then(() => ctx.reveal && ctx.reveal());
  root.querySelector('#tgt-btn').addEventListener('click', async () => { try { await api.put('/api/patrocinio/target', { target: root.querySelector('#tgt').value }); toast('Guardado'); rr(); } catch (e) { toast(e.message); } });
  root.querySelector('#c-form').addEventListener('submit', async (e) => {
    e.preventDefault(); const f = e.target;
    try { await api.post('/api/contacts', { name: f.name.value, role: f.role.value, level: f.level.value, project: f.project.value, sponsor_status: f.sponsor_status.value, recommender: f.recommender.checked }); toast('Contacto agregado'); rr(); } catch (err) { toast(err.message); }
  });
  root.querySelectorAll('[data-cf]').forEach(i => i.addEventListener('change', async (e) => {
    const f = e.target.dataset.cf; const v = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    try { await api.put('/api/contacts/' + e.target.dataset.cid, { [f]: v }); toast('Guardado'); if (f === 'role' || f === 'sponsor_status' || f === 'recommender') rr(); } catch (err) { toast(err.message); }
  }));
  root.querySelectorAll('[data-cdel]').forEach(b => b.addEventListener('click', async (e) => { if (!confirm('¿Quitar este contacto?')) return; try { await api.del('/api/contacts/' + e.currentTarget.dataset.cdel); rr(); } catch (err) { toast(err.message); } }));
  root.querySelectorAll('[data-q]').forEach(cb => cb.addEventListener('change', async (e) => { try { await api.put('/api/patrocinio/question/' + e.target.dataset.q, { resolved: e.target.checked }); rr(); } catch (err) { toast(err.message); } }));
  root.querySelectorAll('[data-qa]').forEach(i => i.addEventListener('change', async (e) => { try { await api.put('/api/patrocinio/question/' + e.target.dataset.qa, { answer: e.target.value }); toast('Guardado'); } catch (err) { toast(err.message); } }));
}
