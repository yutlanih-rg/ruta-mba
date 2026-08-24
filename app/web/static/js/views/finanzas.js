// Vista Finanzas: costo total por escuela en MXN (tipo de cambio capturado a mano), fuentes, brecha. Sin día a día.
import { api } from '../api.js';
import { el, esc, fmtDate, dateMark, money, num, toast } from '../util.js';

const CURS = ['USD', 'EUR', 'GBP', 'CHF'];
export async function render(root, params, ctx) {
  const d = await api.get('/api/finanzas');
  root.innerHTML = '';
  const mxn = (v) => v == null ? '<span class="pending"></span>' : 'MX$' + num(v);
  root.appendChild(el(`<div class="view-head"><div><span class="eyebrow">Financiamiento del MBA</span><h1 style="margin-top:.5rem">Finanzas</h1></div>
    <span class="spacer"></span><span class="sub">solo el MBA: costo total, fuentes y brecha. Nada del día a día.</span></div>`));

  // ---------- tipo de cambio + brecha
  const ref = d.reference;
  root.appendChild(el(`<section class="bento">
    <div class="shell reveal b5 accent"><div class="core">
      <span class="eyebrow">Brecha</span>
      <div class="display l num ${d.gap_mxn == null ? 'zero' : ''}" style="margin-top:.75rem">${d.gap_mxn == null ? '—' : 'MX$' + num(d.gap_mxn)}</div>
      <p class="small muted" style="margin-top:.6rem">${ref ? `Costo total de <b>${esc(ref.school)}</b> (${mxn(ref.total_mxn)}) menos fuentes aprobadas o disponibles (${mxn(d.secured_mxn)}). Posibles, no contadas: ${mxn(d.possible_mxn)}.` : 'Captura una aplicación con prioridad y el tipo de cambio para ver la brecha de la escuela de referencia.'}</p>
    </div></div>
    <div class="shell reveal b7"><div class="core">
      <span class="eyebrow">Tipo de cambio (lo capturas tú)</span>
      <form class="form-row" id="fx-form" style="margin-top:.75rem">${CURS.map(c => `<label class="xs faint" style="display:flex;flex-direction:column;gap:.2rem">${c} → MXN<input type="number" step="0.01" name="${c}" value="${d.fx[c] == null ? '' : d.fx[c]}" placeholder="—" style="width:7rem"></label>`).join('')}<button class="btn sm" type="submit" style="align-self:flex-end">Guardar</button></form>
      <p class="xs faint" style="margin-top:.6rem">${d.fx_missing.length ? 'Sin tipo de cambio para ' + d.fx_missing.join(', ') + ': los montos en esa moneda se muestran sin convertir, no se inventa.' : 'Conversión a MXN activa en todas las monedas.'}</p>
    </div></div>
  </section>`));

  // ---------- costo por escuela
  root.appendChild(el(`<section class="bento"><div class="shell reveal b12"><div class="core">
    <span class="eyebrow">Costo total por escuela</span>
    <p class="small muted" style="margin:.5rem 0 .75rem">Tuition + vida por el programa completo (por año × años cuando la escuela publica por año). Los montos que no tenemos con fuente aparecen como <span class="pending"></span> y no se inventan.</p>
    <div class="table-wrap"><table class="cmp"><thead><tr><th>Escuela</th><th>Programa</th><th class="num">Tuition</th><th class="num">Vida</th><th class="num">Total</th><th class="num">Total MXN</th><th>Estado</th></tr></thead><tbody>
      ${d.costs.sort((a, b) => (b.total_mxn || 0) - (a.total_mxn || 0)).map(x => `<tr class="${x.captured ? '' : 'dim'}">
        <td><span class="school">${esc(x.school)}<small>${x.region === 'us' ? 'EE.UU.' : 'Europa'}</small></span></td>
        <td class="nowrap">${x.duration_months} m · ${x.years} ${x.years === 1 ? 'año' : 'años'}</td>
        <td class="num" title="${esc(x.tuition_note || '')}">${x.tuition_total != null ? money(x.tuition_total, x.currency) : '<span class="pending"></span>'}</td>
        <td class="num" title="${esc(x.living_note || '')}">${x.living_total != null ? money(x.living_total, x.currency) : '<span class="pending"></span>'}</td>
        <td class="num"><b>${x.total != null ? money(x.total, x.currency) : '<span class="pending"></span>'}</b>${x.living_pending && x.total != null ? '<br><span class="xs faint">sin vida</span>' : ''}</td>
        <td class="num">${mxn(x.total_mxn)}</td>
        <td>${x.captured ? `<span class="tag accent">${esc(x.app_status)}${x.priority ? ' · p' + x.priority : ''}</span>` : '<span class="xs faint">no capturada</span>'}</td></tr>`).join('')}
    </tbody></table></div>
  </div></div></section>`));

  // ---------- depósitos + hechos duros
  root.appendChild(el(`<section class="bento">
    <div class="shell reveal b6"><div class="core">
      <span class="eyebrow">Depósitos al aceptar oferta</span>
      <p class="small muted" style="margin:.5rem 0">Se pagan semanas después de la oferta, antes de que FIDERH/Funed resuelvan. Es la liquidez que hay que tener sí o sí.</p>
      <ul class="list">${d.deposits.map(x => `<li class="${x.captured ? '' : ''}"><span class="when">${esc(x.school_id)}</span><span class="what"><b>${money(x.amount, x.currency)}</b> ${x.amount_mxn != null ? `<span class="faint">≈ MX$${num(x.amount_mxn)}</span>` : ''}<br><span class="xs faint">${esc(x.note)}</span></span></li>`).join('')}</ul>
    </div></div>
    <div class="shell reveal b6"><div class="core">
      <span class="eyebrow">Hechos duros</span>
      <ul class="list" style="margin-top:.5rem">${d.hard_facts.map(f => `<li><span class="tag ${f.tag === 'doc' ? 'ok' : f.tag === 'dicho' ? 'accent' : ''}">${esc(f.tag)}</span><span class="what small">${esc(f.text)}${f.source_url ? ` <a class="xs" href="${esc(f.source_url)}" target="_blank" rel="noopener">fuente ↗</a>` : ''}</span></li>`).join('')}</ul>
    </div></div>
  </section>`));

  // ---------- fuentes (contenido + propias)
  const kinds = d.kinds, sts = d.statuses;
  root.appendChild(el(`<section class="bento"><div class="shell reveal b12"><div class="core">
    <span class="eyebrow">Fuentes de financiamiento</span>
    <div class="bento" style="margin-top:1rem;gap:.75rem">${d.content_sources.map(s => `<div class="b4" style="border-left:2px solid ${s.requires_admission ? 'var(--warn)' : 'var(--ink-4)'};padding-left:.9rem">
      <b>${esc(s.name)}</b> <span class="tag">${esc(s.kind)}</span>
      <div class="small muted" style="margin-top:.2rem">${s.amount != null ? money(s.amount, s.currency) + ' · ' : ''}${esc(s.amount_note || '')}</div>
      <div class="xs faint" style="margin-top:.25rem">${s.requires_admission ? 'requiere carta de admisión · ' : ''}${s.credit_check ? 'revisa Buró · ' : ''}${s.deadline ? dateMark(s.deadline, { year: false }) : ''}${s.source_url ? ` <a href="${esc(s.source_url)}" target="_blank" rel="noopener">↗</a>` : ''}</div>
      ${s.notes ? `<div class="xs muted" style="margin-top:.25rem">${esc(s.notes)}</div>` : ''}</div>`).join('')}</div>
    <hr>
    <span class="eyebrow">Tus montos</span>
    <p class="xs faint" style="margin:.4rem 0 .6rem">Captura aquí lo concreto (ahorro disponible, monto aprobado, beca ofrecida). Solo lo aprobado o disponible descuenta la brecha.</p>
    <div class="table-wrap"><table class="cmp"><thead><tr><th>Tipo</th><th>Nombre</th><th class="num">Monto</th><th>Moneda</th><th>Estado</th><th>Admisión</th><th class="num">≈ MXN</th><th></th></tr></thead><tbody>
      ${d.items.length ? d.items.map(it => `<tr>
        <td><select data-if="kind" data-iid="${it.id}">${kinds.map(k => `<option ${k === it.kind ? 'selected' : ''}>${k}</option>`).join('')}</select></td>
        <td><input type="text" data-if="name" data-iid="${it.id}" value="${esc(it.name)}" style="width:14rem"></td>
        <td class="num"><input type="number" data-if="amount" data-iid="${it.id}" value="${it.amount == null ? '' : it.amount}" style="width:8rem"></td>
        <td><select data-if="currency" data-iid="${it.id}">${['MXN', ...CURS].map(c => `<option ${c === it.currency ? 'selected' : ''}>${c}</option>`).join('')}</select></td>
        <td><select data-if="status" data-iid="${it.id}">${sts.map(s => `<option ${s === it.status ? 'selected' : ''}>${s}</option>`).join('')}</select></td>
        <td style="text-align:center"><input type="checkbox" class="check" data-if="requires_admission" data-iid="${it.id}" ${it.requires_admission ? 'checked' : ''}></td>
        <td class="num">${mxn(it.amount_mxn)}</td>
        <td><button class="btn danger xs" data-idel="${it.id}">×</button></td></tr>`).join('') : '<tr><td colspan="8" class="empty">Sin montos capturados.</td></tr>'}
    </tbody></table></div>
    <form class="form-row" id="i-form" style="margin-top:.9rem">
      <select name="kind">${kinds.map(k => `<option value="${k}">${k}</option>`).join('')}</select>
      <input type="text" name="name" placeholder="p. ej. Ahorro en cuenta de inversión" required style="width:16rem">
      <input type="number" name="amount" placeholder="monto" style="width:8rem">
      <select name="currency">${['MXN', ...CURS].map(c => `<option>${c}</option>`).join('')}</select>
      <select name="status">${sts.map(s => `<option value="${s}">${s}</option>`).join('')}</select>
      <button class="btn sm" type="submit">Agregar <span class="arr">↑</span></button>
    </form>
  </div></div></section>`));

  const rr = () => render(root, params, ctx).then(() => ctx.reveal && ctx.reveal());
  root.querySelector('#fx-form').addEventListener('submit', async (e) => { e.preventDefault(); const f = e.target; const b = {}; CURS.forEach(c => b[c] = f[c].value); try { await api.put('/api/finanzas/fx', b); toast('Tipo de cambio guardado'); rr(); } catch (err) { toast(err.message); } });
  root.querySelector('#i-form').addEventListener('submit', async (e) => { e.preventDefault(); const f = e.target; try { await api.post('/api/finanzas/items', { kind: f.kind.value, name: f.name.value, amount: f.amount.value ? Number(f.amount.value) : null, currency: f.currency.value, status: f.status.value }); toast('Agregado'); rr(); } catch (err) { toast(err.message); } });
  root.querySelectorAll('[data-if]').forEach(i => i.addEventListener('change', async (e) => { const f = e.target.dataset.if; let v = e.target.type === 'checkbox' ? e.target.checked : e.target.value; if (f === 'amount') v = v === '' ? null : Number(v); try { await api.put('/api/finanzas/items/' + e.target.dataset.iid, { [f]: v }); toast('Guardado'); if (f !== 'name') rr(); } catch (err) { toast(err.message); } }));
  root.querySelectorAll('[data-idel]').forEach(b => b.addEventListener('click', async (e) => { try { await api.del('/api/finanzas/items/' + e.currentTarget.dataset.idel); rr(); } catch (err) { toast(err.message); } }));
}
