// Micrositio por escuela: #escuela/<id>. Página larga, lenta, con aire. Contenido de content/schools/<id>.json.
// Las imágenes son huecos descritos (placeholder + query) salvo que el JSON traiga url.
import { api } from '../api.js';
import { el, esc, fmtDate, dateMark, money, num, viaLabel, tzShort, days } from '../util.js';

const CHAPTERS = [
  ['fama', 'La fama'], ['programa', 'El programa'], ['ia', 'Inteligencia artificial'], ['vida', 'La vida ahí'],
  ['familia', 'Tu familia'], ['entorno', 'La ciudad'], ['estudiantes', 'Quiénes son'], ['clubs', 'Clubs'], ['carreras', 'Después'],
  ['tu', 'Tú ahí'], ['explora', 'Explora'], ['galeria', 'Galería'],
];
const COUNTRY_NAMES = { US: 'Estados Unidos', UK: 'Reino Unido', FR: 'Francia', ES: 'España', CH: 'Suiza' };
const COUNTRY_NOTES = {
  US: '7 escuelas · Costa Este, Midwest y California', UK: '3 escuelas · Londres, Oxford y Cambridge',
  FR: '2 escuelas · área de París y Fontainebleau', ES: '2 escuelas · Madrid y Barcelona', CH: '1 escuela · Lausana'
};
const SCHOOL_GEO = {
  wharton: [39.9522, -75.1932, 'Costa Este · Philadelphia'], hbs: [42.3656, -71.1224, 'Nueva Inglaterra · Boston'],
  booth: [41.7897, -87.5997, 'Midwest · Chicago'], kellogg: [42.0565, -87.6753, 'Midwest · área de Chicago'],
  'mit-sloan': [42.3601, -71.0942, 'Nueva Inglaterra · Boston/Cambridge'], columbia: [40.8075, -73.9626, 'Costa Este · Nueva York'],
  'stanford-gsb': [37.4289, -122.1697, 'Costa Oeste · California'], lbs: [51.5261, -0.1607, 'Londres · Regent’s Park'],
  'oxford-said': [51.7534, -1.2700, 'Oxford · 90 km de Londres'], 'cambridge-judge': [52.2009, 0.1218, 'Cambridge · 80 km de Londres'],
  iese: [41.4125, 2.1310, 'Barcelona · Mediterráneo'], ie: [40.4380, -3.6870, 'Madrid · centro de España'],
  insead: [48.4050, 2.6850, 'Fontainebleau · 60 km de París'], 'hec-paris': [48.7580, 2.1690, 'Jouy-en-Josas · área de París'],
  imd: [46.5197, 6.6336, 'Lausana · lago Lemán']
};
const MAP_POS = {
  wharton: [88.0, 42.8], hbs: [91.5, 28.0], booth: [65.8, 39.0], kellogg: [65.8, 38.2],
  'mit-sloan': [91.2, 28.5], columbia: [89.8, 38.7], 'stanford-gsb': [9.0, 52.0],
  lbs: [22.3, 53.9], 'oxford-said': [21.1, 51.6], 'cambridge-judge': [23.0, 50.7],
  iese: [22.3, 74.9], ie: [12.9, 75.3], insead: [27.3, 61.2], 'hec-paris': [26.4, 59.8], imd: [34.8, 63.9]
};
const KIND_ES = { consulting: 'consultoría', tech: 'tech · IA', latam: 'LatAm', infra: 'infraestructura', entrepreneurship: 'emprendimiento', sports: 'deporte', other: 'otros',
  official: 'oficial', admissions: 'admisiones', blog: 'blog', video: 'vídeo', social: 'redes', podcast: 'podcast', student: 'estudiantes', report: 'reporte', tour: 'tour', press: 'prensa', club: 'club' };
const CHEV_L = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg>';
const CHEV_R = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 5l7 7-7 7"/></svg>';
const CHEV_D = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 9l7 7 7-7"/></svg>';

export async function render(root, params, ctx) {
  const sid = params && params[0];
  if (!sid) { return renderIndex(root, ctx); }
  let d;
  try { d = await api.get('/api/sitios/' + sid); } catch (e) { root.innerHTML = `<div class="note warn">${esc(e.message)}</div>`; return; }
  ctx.setVia(d.via);
  const s = d.school, site = d.site, t = d.target;
  root.innerHTML = '';
  const wrap = el('<article class="site"></article>');
  root.appendChild(wrap);

  if (!site) {
    wrap.appendChild(el(`<div class="hero"><div class="ph" style="aspect-ratio:21/9"><div class="desc">Portada de ${esc(s.short_name)} — aún sin investigar.</div></div>
      <div class="hero-text"><div><span class="eyebrow">${esc(s.city || '')} · ${esc(s.country)}</span><h1>${esc(s.short_name || s.name)}</h1><p class="tagline">El micrositio de esta escuela todavía no existe. Cuando se investigue, aparecerá aquí: <code>content/schools/${esc(s.id)}.json</code>.</p></div>
      ${facts(s, t)}</div></div>
      <p class="small muted" style="margin-top:2rem">${esc(s.fit_notes || '')}</p>
      <p style="margin-top:1rem"><a class="btn ghost sm" href="#escuelas/${esc(s.id)}">Ficha en Escuelas <span class="arr">→</span></a></p>`));
    return;
  }

  // ---------- hero
  const h = site.hero || {};
  // Navegación primero: tiene que ser visible desde que abre la ficha, no quedar escondida
  // debajo de una portada alta. El nombre también funciona como selector de escuela.
  wrap.appendChild(el('<div class="site-nav-sentinel" aria-hidden="true"></div>'));
  wrap.appendChild(el(`<nav class="site-nav"><a class="site-nav-school" href="#escuela" aria-haspopup="true" aria-expanded="false" title="Cambiar de escuela"><span class="n">${esc(s.short_name || s.name)}</span>${CHEV_D}</a><div class="site-nav-track">${CHAPTERS.map(([id, l]) => `<a href="#escuela/${esc(s.id)}/${id}" data-jump="${id}">${l}</a>`).join('')}</div><div class="site-nav-menu" hidden></div></nav>`));
  wrap.appendChild(el(`<div class="hero reveal">
    ${heroCarousel(heroImages(site), h.image, s.short_name || s.name)}
    <div class="hero-text">
      <div><span class="eyebrow">${esc(s.city || '')} · ${esc(s.country)} · ${s.duration_months} meses</span>
        <h1>${esc(s.short_name || s.name)}</h1>
        <p class="tagline">${esc(h.tagline || '')}</p>
        ${h.subtitle ? `<p class="small muted" style="margin-top:.6rem;max-width:52ch">${esc(h.subtitle)}</p>` : ''}</div>
      ${facts(s, t, site)}
    </div>
  </div>`));
  wrap.appendChild(el(locationMap(s)));
  const f = site.fame || {};
  let chN = 0;
  const chNum = () => String(++chN).padStart(2, '0');
  wrap.appendChild(chapter('fama', chNum(), 'La fama: qué es y qué no es', `
    <p>${esc(f.is || '')}</p>
    ${f.is_not ? `<span class="k">Lo que no es</span><p>${esc(f.is_not)}</p>` : ''}
    ${f.adjectives && f.adjectives.length ? `<p style="margin-top:1rem">${f.adjectives.map(a => `<span class="tag">${esc(a)}</span>`).join(' ')}</p>` : ''}
    ${f.notes ? `<p class="small muted" style="margin-top:1rem">${esc(f.notes)}</p>` : ''}`));

  const pr = site.program || {};
  wrap.appendChild(chapter('programa', chNum(), 'El programa por dentro', `
    <span class="k">Estructura</span><p>${esc(pr.structure || '')}</p>
    <span class="k">Método</span><p>${esc(pr.method || '')}</p>
    ${pr.grading ? `<span class="k">Calificaciones</span><p>${esc(pr.grading)}</p>` : ''}
    ${pr.cohorts ? `<span class="k">Cohortes</span><p>${esc(pr.cohorts)}</p>` : ''}`,
    pr.signature && pr.signature.length ? `<div class="sig">${pr.signature.map(x => `<div class="s"><b>${esc(x.name)}</b><p>${esc(x.what || '')}</p>${x.url ? `<a class="xs" href="${esc(x.url)}" target="_blank" rel="noopener">ver ↗</a>` : ''}</div>`).join('')}</div>` : ''));

  const ai = site.ai || {};
  wrap.appendChild(chapter('ia', chNum(), 'Inteligencia artificial aquí', `
    ${ai.verdict ? `<div class="verdict">${esc(ai.verdict)}</div>` : ''}
    ${ai.courses ? `<span class="k">Cursos y concentraciones</span><p>${esc(ai.courses)}</p>` : ''}
    ${ai.notes ? `<span class="k">Notas</span><p>${esc(ai.notes)}</p>` : ''}`,
    `${ai.centers && ai.centers.length ? `<span class="k">Centros e iniciativas</span><div class="sig">${ai.centers.map(x => `<div class="s"><b>${esc(x.name)}</b><p>${esc(x.what || '')}</p>${x.url ? `<a class="xs" href="${esc(x.url)}" target="_blank" rel="noopener">ver ↗</a>` : ''}</div>`).join('')}</div>` : ''}
     ${ai.faculty && ai.faculty.length ? `<span class="k" style="margin-top:1.5rem">Profesores visibles</span><div class="sig">${ai.faculty.map(x => `<div class="s"><b>${esc(x.name)}</b><p>${esc(x.why || '')}</p>${x.url ? `<a class="xs" href="${esc(x.url)}" target="_blank" rel="noopener">ver ↗</a>` : ''}</div>`).join('')}</div>` : ''}
     ${ai.clubs && ai.clubs.length ? `<p class="small" style="margin-top:1.25rem"><span class="k">Clubs de IA y tech</span>${ai.clubs.map(x => x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.name)} ↗</a>` : esc(x.name)).join(' · ')}</p>` : ''}`));

  const li = site.life || {};
  wrap.appendChild(chapter('vida', chNum(), 'La vida ahí', `
    <span class="k">Campus</span><p>${esc(li.campus || '')}</p>
    <span class="k">Ciudad</span><p>${esc(li.city || '')}</p>
    ${li.housing ? `<span class="k">Dónde viven</span><p>${esc(li.housing)}</p>` : ''}
    ${li.cost_feel ? `<span class="k">Costo de vida, en sensación</span><p>${esc(li.cost_feel)}</p>` : ''}
    ${li.weather ? `<span class="k">Clima</span><p>${esc(li.weather)}</p>` : ''}
    ${li.week_rhythm ? `<span class="k">Ritmo de la semana</span><p>${esc(li.week_rhythm)}</p>` : ''}
    ${!li.family && li.partners ? `<span class="k">Parejas y familia</span><p>${esc(li.partners)}</p>` : ''}`,
    `${li.traditions && li.traditions.length ? `<span class="k">Tradiciones</span><div class="sig">${li.traditions.map(x => `<div class="s"><b>${esc(x.name)}</b><p>${esc(x.what || '')}</p></div>`).join('')}</div>` : ''}
     ${galleryPick(site, 0, 2)}`));

  // Se muda con esposa e hija: vivienda, guardería, visa de la pareja y presupuesto pesan tanto
  // como el ranking. El bloque `partners` genérico se muestra solo si no hay `family` (lo supera).
  const fam = li.family;
  if (fam) wrap.appendChild(chapter('familia', chNum(), 'Con tu esposa y tu hija', `
    ${fam.housing ? `<span class="k">Vivienda para tres</span><p>${esc(fam.housing)}</p>` : ''}
    ${fam.childcare ? `<span class="k">Guardería</span><p>${esc(fam.childcare)}</p>` : ''}
    ${fam.partner_work ? `<span class="k">El trabajo de tu esposa</span><p>${esc(fam.partner_work)}</p>` : ''}
    ${fam.health ? `<span class="k">Salud y seguro</span><p>${esc(fam.health)}</p>` : ''}
    ${fam.budget_delta ? `<span class="k">Lo que suma al presupuesto</span><p>${esc(fam.budget_delta)}</p>` : ''}
    ${fam.community ? `<span class="k">Comunidad de parejas</span><p>${esc(fam.community)}</p>` : ''}
    ${fam.verdict ? `<div class="verdict">${esc(fam.verdict)}</div>` : ''}`));

  const hasEntorno = li.connectivity || li.plans_typical || li.plans_underground ||
    (li.day_trips && li.day_trips.length) || (li.farther_trips && li.farther_trips.length);
  if (hasEntorno) wrap.appendChild(chapter('entorno', chNum(), 'La ciudad y sus alrededores', `
    ${li.connectivity ? `<p>${esc(li.connectivity)}</p>` : ''}
    ${li.plans_typical ? `<span class="k">Los planes de siempre</span><p>${esc(li.plans_typical)}</p>` : ''}
    ${li.plans_underground ? `<div class="verdict">${esc(li.plans_underground)}</div>` : ''}`,
    `${li.day_trips && li.day_trips.length ? `<span class="k">Escapes cercanos</span><div class="sig">${li.day_trips.map(t => `<div class="s"><b>${esc(t.place)}</b><p>${t.time ? `<span class="trip-when">${esc(t.time)}</span> — ` : ''}${esc(t.what || '')}</p></div>`).join('')}</div>` : ''}
     ${li.farther_trips && li.farther_trips.length ? `<span class="k" style="margin-top:1.5rem">Más lejos, pero se puede</span><div class="sig">${li.farther_trips.map(t => `<div class="s"><b>${esc(t.place)}</b><p>${t.how ? `<span class="trip-when">${esc(t.how)}</span> — ` : ''}${esc(t.what || '')}</p></div>`).join('')}</div>` : ''}`));

  const st = site.students || {}, p = st.profile || {};
  const pv = (v, suf = '') => v == null ? '—' : (typeof v === 'number' ? num(v, Number.isInteger(v) ? 0 : 1) + suf : esc(String(v)));
  wrap.appendChild(chapter('estudiantes', chNum(), 'Quiénes son los estudiantes', `
    <div class="prof">
      <div class="p"><b>${pv(p.class_size)}</b><span>clase</span></div>
      <div class="p"><b>${pv(p.intl_pct, '%')}</b><span>internacionales</span></div>
      <div class="p"><b>${pv(p.women_pct, '%')}</b><span>mujeres</span></div>
      <div class="p"><b>${pv(p.avg_age)}</b><span>edad</span></div>
      <div class="p"><b>${pv(p.avg_work_years)}</b><span>años de trabajo</span></div>
      <div class="p"><b>${pv(p.avg_gmat)}</b><span>GMAT</span></div>
      <div class="p"><b>${pv(p.countries)}</b><span>países</span></div>
    </div>
    <p class="xs faint">${p.source_url ? `Class profile ${esc(p.year || '')} · <a href="${esc(p.source_url)}" target="_blank" rel="noopener">fuente ↗</a>` : '<span class="pending"></span> class profile sin fuente verificada'}</p>
    ${st.latam ? `<span class="k">Latinoamérica y México</span><p>${esc(st.latam)}</p>` : ''}
    ${st.culture ? `<span class="k">Cultura, en honesto</span><p>${esc(st.culture)}</p>` : ''}`));

  const clubs = site.clubs || [];
  wrap.appendChild(chapter('clubs', chNum(), 'Clubs y comunidades', `<p>Lo que harías fuera del aula. Cada tarjeta dice qué es y qué harías tú ahí.</p>`,
    `<div class="clubs">${clubs.map(c => `<div class="club"><span class="kind">${esc(KIND_ES[c.kind] || c.kind || '')}</span><b>${esc(c.name)}</b><p>${esc(c.what || '')}</p>${c.for_you ? `<div class="fy">${esc(c.for_you)}</div>` : ''}${c.url ? `<a class="btn ghost xs" href="${esc(c.url)}" target="_blank" rel="noopener">ir ↗</a>` : ''}</div>`).join('')}</div>`));

  const ca = site.careers || {};
  const xs = ca.exit_strategy || {};
  wrap.appendChild(chapter('carreras', chNum(), 'Después: carreras', `
    ${ca.industries ? `<span class="k">Industrias</span><p>${esc(ca.industries)}</p>` : ''}
    ${ca.employers ? `<span class="k">Empleadores</span><p>${esc(ca.employers)}</p>` : ''}
    ${ca.consulting_share ? `<span class="k">Consultoría · contexto, no objetivo</span><p>${esc(ca.consulting_share)}</p>` : ''}
    ${ca.exit_consulting ? `<span class="k">Salir de consultoría</span><p>${esc(ca.exit_consulting)}</p>` : ''}
    ${xs.best_bet ? `<div class="exit-plan"><span class="k">Tu apuesta principal</span><p>${esc(xs.best_bet)}</p>
      ${xs.target_roles?.length ? `<span class="k">Roles que sí deberías perseguir</span><ul>${xs.target_roles.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
      ${xs.focus?.length ? `<span class="k">En qué enfocar tu tiempo</span><ul>${xs.focus.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
      ${xs.first_90_days?.length ? `<span class="k">Primeros 90 días</span><ol>${xs.first_90_days.map(x => `<li>${esc(x)}</li>`).join('')}</ol>` : ''}
      ${xs.proof_project ? `<span class="k">La prueba que debes salir a construir</span><p>${esc(xs.proof_project)}</p>` : ''}
      ${xs.avoid ? `<span class="k">Cómo recaerías en consultoría</span><p>${esc(xs.avoid)}</p>` : ''}</div>` : ''}
    ${ca.salary ? `<span class="k">Salario</span><p>${esc(ca.salary)}</p>` : ''}
    ${ca.intl_recruiting ? `<span class="k">Recruiting para internacionales</span><p>${esc(ca.intl_recruiting)}</p>` : ''}
    ${ca.report_url ? `<p style="margin-top:1rem"><a class="btn ghost sm" href="${esc(ca.report_url)}" target="_blank" rel="noopener">Employment report <span class="arr">↗</span></a></p>` : ''}`));

  const fy = site.for_you || {};
  const essays = d.essays || [];
  wrap.appendChild(chapter('tu', chNum(), 'Tú ahí', `
    <p>${esc(fy.fit || '')}</p>
    ${fy.watch_outs && fy.watch_outs.length ? `<span class="k">Ojo con</span><ul style="margin:.25rem 0 0 1.1rem;padding:0">${fy.watch_outs.map(w => `<li style="margin-bottom:.35rem">${esc(w)}</li>`).join('')}</ul>` : ''}
    ${fy.essay_angles ? `<span class="k">Ángulos de ensayo con tus historias</span><p>${esc(fy.essay_angles)}</p>` : ''}
    ${fy.ask_an_alum && fy.ask_an_alum.length ? `<span class="k">Pregúntale a un alumni</span><ol style="margin:.25rem 0 0 1.1rem;padding:0">${fy.ask_an_alum.map(w => `<li style="margin-bottom:.35rem">${esc(w)}</li>`).join('')}</ol>` : ''}`,
    `${t ? `<div class="sig"><div class="s"><b>Tu deadline</b><p>${dateMark({ date: t.deadline, source: t.source, basis: t.basis }, { long: true })}${t.time ? ` · ${esc(t.time)} ${esc(tzShort(t.tz))}` : ''} · ${esc(t.label)} · ${esc(viaLabel(d.via))}</p></div>
       <div class="s"><b>Inglés</b><p>${esc((s.toefl || {}).policy || '—')}</p></div>
       <div class="s"><b>Costo</b><p>${s.tuition && s.tuition.amount != null ? money(s.tuition.amount, s.tuition.currency) + (s.tuition.period === 'year' ? ' / año' : ' programa') : '<span class="pending"></span>'} · detalle en <a href="#finanzas">Finanzas</a></p></div>
       <div class="s"><b>Aplicación</b><p>${d.app ? `capturada · ${esc(d.app.status)} · <a href="#aplicaciones">ver</a>` : `sin capturar · <a href="#aplicaciones">capturar</a>`}</p></div></div>` : ''}
     ${essays.length ? `<span class="k" style="margin-top:1.5rem">Los ensayos que pide</span><div class="prose" style="max-width:none">${essays.map(e => `<p style="margin-top:.6rem"><span class="xs faint" style="font-family:var(--sans)">${esc(e.title || e.kind)}${e.word_limit ? ' · ' + e.word_limit + ' palabras' : ''}</span><br><span class="q" style="font-style:italic;color:var(--ink-2)">${esc(e.prompt)}</span> <a class="xs" href="#ensayos/${esc(e.id)}">escribir →</a></p>`).join('')}</div>` : ''}`));

  const links = site.links || [], vids = site.videos || [];
  wrap.appendChild(chapter('explora', chNum(), 'Explora', `<p>Cada enlace dice qué vas a encontrar ahí, para que no abras diez pestañas a ciegas.</p>
    <ul class="links">${links.map(l => `<li><span class="kind">${esc(KIND_ES[l.kind] || l.kind || '')}</span><div><a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.label)} ↗</a><span class="guide">${esc(l.guide || '')}</span></div></li>`).join('')}</ul>`,
    vids.length ? `<span class="k" style="margin-top:2rem">Vídeos</span><div class="videos">${vids.map(v => videoCard(v)).join('')}</div>` : ''));

  const gal = site.gallery || [];
  wrap.appendChild(chapter('galeria', chNum(), 'Galería', `<p class="small muted">Huecos descritos: cada uno dice qué imagen iría y qué buscar. Cuando tengas la imagen, pon su ruta o URL en <code>url</code> dentro de <code>content/schools/${esc(s.id)}.json</code> y aparecerá aquí.</p>`,
    `<div class="gallery">${gal.map(g => `<div class="g">${img(g, 'sm')}</div>`).join('')}</div>`));

  wrap.appendChild(el(`<div class="site-end">Verificado el ${esc(site.checked_on || '')}. Fuentes: ${(site.sources || []).map(u => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(u.replace(/^https?:\/\//, '').slice(0, 48))}</a>`).join(' · ')}<br><br>
    <a class="btn ghost sm" href="#escuela">Todas las escuelas <span class="arr">→</span></a> <a class="btn ghost sm" href="#escuelas/${esc(s.id)}">Ficha comparativa <span class="arr">→</span></a></div>`));

  // saltos de capítulo; los que esta escuela no tiene (p.ej. sin "entorno") se quitan de la barra
  const nav = wrap.querySelector('.site-nav');
  nav.querySelectorAll('[data-jump]').forEach(a => { if (!wrap.querySelector('#ch-' + a.dataset.jump)) a.remove(); });
  const jumps = Array.from(nav.querySelectorAll('[data-jump]')).map(a => [a, wrap.querySelector('#ch-' + a.dataset.jump)]);
  jumps.forEach(([a, tgt]) => a.addEventListener('click', (e) => { e.preventDefault(); tgt.scrollIntoView({ behavior: 'smooth', block: 'start' }); }));
  if (params[1]) { setTimeout(() => { const tgt = wrap.querySelector('#ch-' + params[1]); if (tgt) tgt.scrollIntoView({ behavior: 'smooth', block: 'start' }); }, 300); }
  chapterSpy(wrap, nav, jumps);
  schoolMenu(wrap, nav, s.id);

  initCarousel(wrap);
  fallbackImgs(wrap);   // al final: antes wrap todavia estaba vacio y no habia imagenes que vigilar
}

// Marca en la barra pegajosa el capítulo que se está leyendo y, si la barra desborda en
// horizontal, lo trae a la vista. Mismo debounce de 120 ms que el carrusel: se marca al
// asentarse el scroll, sin parpadear a media lectura. El listener vive en window y se quita
// solo cuando el artículo ya no está montado (el router reemplaza la vista sin avisar).
// El telón (.stuck) se conmuta con un IntersectionObserver sobre el centinela para que
// aparezca en el instante del enganche, no 120 ms después; marca() lo corrige de respaldo.
function chapterSpy(wrap, nav, jumps) {
  if (!jumps.length) return;
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const track = nav.querySelector('.site-nav-track');
  const sentinel = wrap.querySelector('.site-nav-sentinel');
  const stickyTop = parseFloat(getComputedStyle(nav).top) || 0;
  const pegada = () => nav.classList.toggle('stuck', nav.getBoundingClientRect().top <= stickyTop + 1);
  const so = ('IntersectionObserver' in window && sentinel)
    ? new IntersectionObserver(pegada, { rootMargin: -(Math.round(stickyTop) + 26) + 'px 0px 0px 0px' })
    : null;
  if (so) so.observe(sentinel);
  let last = null, timer;
  const marca = () => {
    if (!wrap.isConnected) { window.removeEventListener('scroll', onScroll); if (so) so.disconnect(); return; }
    pegada();
    let cur = null;
    for (const [a, sec] of jumps) { if (sec.getBoundingClientRect().top <= 170) cur = a; else break; }
    if (cur === last) return;
    last = cur;
    jumps.forEach(([a]) => a.classList.toggle('on', a === cur));
    if (cur && track.scrollWidth > track.clientWidth) {
      const L = cur.offsetLeft, R = L + cur.offsetWidth;
      if (L < track.scrollLeft || R > track.scrollLeft + track.clientWidth)
        track.scrollTo({ left: L - (track.clientWidth - cur.offsetWidth) / 2, behavior: reduceMotion ? 'auto' : 'smooth' });
    }
  };
  const onScroll = () => { clearTimeout(timer); timer = setTimeout(marca, 120); };
  window.addEventListener('scroll', onScroll, { passive: true });
  marca();
}

// Menú colgado del nombre en la barra: saltar a otra escuela sin pasar por el índice de portadas.
// La lista se pide a /api/sitios una sola vez, al primer clic; navegar cierra solo (el router
// reemplaza la vista). Los listeners de documento se quitan cuando el artículo ya no está montado.
function schoolMenu(wrap, nav, sid) {
  const school = nav.querySelector('.site-nav-school');
  const menu = nav.querySelector('.site-nav-menu');
  if (!school || !menu) return;
  let loaded = false;
  const close = () => { menu.hidden = true; school.setAttribute('aria-expanded', 'false'); };
  school.addEventListener('click', async (e) => {
    e.preventDefault();
    if (!menu.hidden) { close(); return; }
    if (!loaded) {
      try {
        const d = await api.get('/api/sitios');
        menu.innerHTML = d.schools.map(x =>
          `<a href="#escuela/${esc(x.id)}"${x.id === sid ? ' class="cur"' : ''}><b>${esc(x.short_name || x.name)}</b><span>${esc(x.city || '')}</span></a>`).join('');
        loaded = true;
      } catch (err) {
        menu.innerHTML = `<span class="xs faint" style="display:block;padding:.45rem .65rem">${esc(err.message)}</span>`;
      }
    }
    menu.hidden = false; school.setAttribute('aria-expanded', 'true');
  });
  const onDoc = (e) => {
    if (!wrap.isConnected) { document.removeEventListener('click', onDoc); document.removeEventListener('keydown', onKey); return; }
    if (!nav.contains(e.target)) close();
  };
  const onKey = (e) => { if (e.key === 'Escape') close(); };
  document.addEventListener('click', onDoc);
  document.addEventListener('keydown', onKey);
}

// ---------- carrusel de portada: hero.image + galería con url, scroll horizontal infinito
function heroImages(site) {
  const seen = new Set(), list = [];
  const add = (b) => { if (b && b.url && !seen.has(b.url)) { seen.add(b.url); list.push(b); } };
  add((site.hero || {}).image);
  (site.gallery || []).forEach(add);
  return list;
}

// Imagen del carrusel con la misma red de seguridad que el resto: si no carga (sin internet, enlace
// caido), fallbackImgs la cambia por el hueco descrito en vez de dejar el icono roto en la portada.
function hcImg(im, alt, eager) {
  return `<img src="${esc(im.url)}" alt="${esc(im.placeholder || alt || '')}" loading="${eager ? 'eager' : 'lazy'}"`
    + ` draggable="false" data-ph="${esc(im.placeholder || alt || '')}" data-q="${esc(im.query || '')}"`
    + ` data-cls="hc-ph" data-st="width:100%;height:100%">`;
}

function heroCarousel(images, fallback, alt) {
  if (!images.length) return img(fallback, '', 'aspect-ratio:21/9');
  if (images.length === 1) {
    return `<div class="hc" data-count="1"><div class="hc-track"><div class="hc-slide">${hcImg(images[0], alt, true)}</div></div></div>`;
  }
  const n = images.length;
  const seq = [images[n - 1], ...images, images[0]];
  const slides = seq.map((im, i) => `<div class="hc-slide">${hcImg(im, alt, i === 1)}</div>`).join('');
  const dots = images.map((_, i) => `<button type="button" class="hc-dot${i === 0 ? ' on' : ''}" data-i="${i}" aria-label="Foto ${i + 1} de ${n}"></button>`).join('');
  return `<div class="hc" data-count="${n}" tabindex="0" role="group" aria-label="Fotos de ${esc(alt || '')}, ${n} en total, se puede navegar con las flechas del teclado">
    <div class="hc-track">${slides}</div>
    <button type="button" class="hc-arrow prev" aria-label="Foto anterior">${CHEV_L}</button>
    <button type="button" class="hc-arrow next" aria-label="Foto siguiente">${CHEV_R}</button>
    <div class="hc-dots">${dots}</div>
  </div>`;
}

function initCarousel(root) {
  const hc = root.querySelector('.hc');
  if (!hc) return;
  const track = hc.querySelector('.hc-track');
  const n = Number(hc.dataset.count) || 0;
  if (n < 2) return; // una sola foto (o ninguna): sin loop, sin flechas
  const dots = Array.from(hc.querySelectorAll('.hc-dot'));
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const width = () => track.clientWidth;
  const setPos = (idx, smooth) => {
    const left = idx * width();
    if (smooth && !reduceMotion) track.scrollTo({ left, behavior: 'smooth' });
    else track.scrollLeft = left; // asignación directa: más fiable que scrollTo(auto) justo tras montar
  };

  let current = 0;
  const updateDots = () => dots.forEach((d, i) => d.classList.toggle('on', i === current));
  setPos(1, false); // arranca en la primera foto real (índice 1: hay un clon antes)

  let scrollTimer;
  const onScrollSettled = () => {
    const idx = Math.round(track.scrollLeft / width());
    if (idx <= 0) { current = n - 1; setPos(n, false); }
    else if (idx >= n + 1) { current = 0; setPos(1, false); }
    else { current = idx - 1; }
    updateDots();
  };
  track.addEventListener('scroll', () => { clearTimeout(scrollTimer); scrollTimer = setTimeout(onScrollSettled, 120); }, { passive: true });

  const go = (dir) => setPos(Math.round(track.scrollLeft / width()) + dir, true);
  hc.querySelector('.hc-arrow.prev').addEventListener('click', () => go(-1));
  hc.querySelector('.hc-arrow.next').addEventListener('click', () => go(1));
  dots.forEach(d => d.addEventListener('click', () => setPos(Number(d.dataset.i) + 1, true)));
  hc.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowLeft') { e.preventDefault(); go(-1); }
    else if (e.key === 'ArrowRight') { e.preventDefault(); go(1); }
  });

  // arrastre con mouse (touch/trackpad ya funcionan nativos con overflow-x scroll)
  let dragging = false, startX = 0, startScroll = 0, moved = false;
  track.addEventListener('pointerdown', (e) => {
    if (e.pointerType === 'touch') return;
    dragging = true; moved = false; startX = e.clientX; startScroll = track.scrollLeft;
    track.setPointerCapture(e.pointerId); track.classList.add('dragging');
  });
  track.addEventListener('pointermove', (e) => {
    if (!dragging) return;
    const dx = e.clientX - startX;
    if (Math.abs(dx) > 4) moved = true;
    track.scrollLeft = startScroll - dx;
  });
  const endDrag = () => { if (dragging) { dragging = false; track.classList.remove('dragging'); } };
  track.addEventListener('pointerup', endDrag);
  track.addEventListener('pointerleave', endDrag);
  track.addEventListener('click', (e) => { if (moved) { e.preventDefault(); e.stopPropagation(); moved = false; } }, true);

  let resizeTimer;
  window.addEventListener('resize', () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(() => setPos(current + 1, false), 150); });
}

function facts(s, t, site) {
  const cs = site && site.program && site.program.class_size;
  return `<div class="facts">
    <div class="f"><b>${s.duration_months || '—'}</b><span>meses</span></div>
    <div class="f"><b>${cs || '—'}</b><span>por generación</span></div>
    <div class="f"><b>${t ? esc(fmtDate(t.deadline, { year: false })) : '—'}</b><span>${t ? esc(t.label) : 'deadline'}</span></div>
  </div>`;
}

function chapter(id, num, title, prose, extra) {
  return el(`<section class="chap reveal" id="ch-${id}"><div class="num">${num}</div><div><h2>${title}</h2><div class="prose">${prose || ''}</div>${extra || ''}</div></section>`);
}

function phHtml(block, cls = '', style = '') {
  return `<div class="ph ${cls}" style="${style}"><div class="desc">${esc(block.placeholder || 'Imagen pendiente')}</div>${block.query ? `<div class="qry">buscar: ${esc(block.query)}</div>` : ''}</div>`;
}

function img(block, cls = '', style = '') {
  block = block || {};
  if (!block.url) return phHtml(block, cls, style);
  // Parte de las imagenes son enlaces a servidores ajenos: sin internet no cargan. En vez de dejar el
  // icono roto, se guarda aqui la descripcion del hueco para reponerla si la carga falla (ver fallbackImgs).
  const meta = `data-ph="${esc(block.placeholder || '')}" data-q="${esc(block.query || '')}" data-cls="${esc(cls)}" data-st="${esc(style)}"`;
  return `<img src="${esc(block.url)}" alt="${esc(block.placeholder || '')}" loading="lazy" style="${style}" ${meta}>`;
}

// Repone el hueco descrito cuando una imagen no carga (sin red, enlace caido, imagen movida).
function fallbackImgs(root) {
  root.querySelectorAll('img[data-ph]').forEach(im => {
    im.addEventListener('error', () => {
      const rep = el(phHtml({ placeholder: im.dataset.ph || 'Imagen no disponible', query: im.dataset.q },
                            im.dataset.cls || '', im.dataset.st || ''));
      rep.classList.add('ph-fallo');
      im.replaceWith(rep);
    }, { once: true });
  });
}

function galleryPick(site, from, to) {
  const g = (site.gallery || []).slice(from, to);
  if (!g.length) return '';
  return `<div class="fig" style="display:grid;grid-template-columns:1fr 1fr;gap:1rem">${g.map(x => img(x, 'sm', 'aspect-ratio:4/3;width:100%')).join('')}</div>`;
}

function locationMap(s) {
  const g = SCHOOL_GEO[s.id];
  if (!g) return '';
  const [lat, lon, region] = g;
  const isUs = s.country === 'US';
  const [px, py] = MAP_POS[s.id];
  const mapUrl = `https://www.google.com/maps/search/?api=1&query=${lat},${lon}`;
  const mapFile = isUs ? '/static/img/maps/us-contiguous.png' : '/static/img/maps/europe.png';
  const credit = isUs ? 'National Atlas · dominio público' : 'Traselu · CC BY-SA 4.0';
  return `<section class="geo-card reveal" aria-label="Ubicación de ${esc(s.short_name || s.name)}">
    <div class="geo-copy"><span class="eyebrow">Dónde está</span><h2>${esc(s.city)}</h2>
      <p>${esc(COUNTRY_NAMES[s.country] || s.country)} · ${esc(region)}</p>
      <a href="${mapUrl}" target="_blank" rel="noopener">Abrir mapa detallado ↗</a></div>
    <div class="geo-map"><div class="map-sheet ${isUs ? 'us' : 'eu'}">
      <img src="${mapFile}" alt="Mapa de ${isUs ? 'Estados Unidos' : 'Europa'}" loading="lazy">
      <span class="map-pin" style="left:${px}%;top:${py}%"><i></i></span>
    </div><span class="map-caption">${esc(credit)}</span></div>
  </section>`;
}

function ytId(url) {
  try { const u = new URL(url); if (u.hostname.includes('youtu.be')) return u.pathname.slice(1); if (u.searchParams.get('v')) return u.searchParams.get('v'); const m = u.pathname.match(/\/(embed|shorts|live)\/([\w-]+)/); return m ? m[2] : null; } catch (e) { return null; }
}
function videoCard(v) {
  const id = ytId(v.url || '');
  const thumb = id ? `<img src="https://i.ytimg.com/vi/${esc(id)}/hqdefault.jpg" alt="" loading="lazy" onerror="this.style.display='none'">` : '';
  return `<a class="vid" href="${esc(v.url)}" target="_blank" rel="noopener"><div class="thumb">${thumb}</div><div class="t"><b>${esc(v.title)}</b><span>${esc(v.guide || '')}${v.minutes ? ' · ' + v.minutes + ' min' : ''}</span></div></a>`;
}

// ---------- índice: las 15 portadas
async function renderIndex(root, ctx) {
  const d = await api.get('/api/sitios');
  ctx.setVia(d.via);
  root.innerHTML = '';
  root.appendChild(el(`<div class="view-head"><div><span class="eyebrow">${d.schools.length} escuelas</span><h1 style="margin-top:.5rem">Las escuelas, por dentro</h1></div>
    <span class="spacer"></span><span class="sub">una página larga por escuela: fama, programa, IA, vida, gente, clubs, carreras, tú ahí</span></div>`));
  const order = ['US', 'UK', 'FR', 'ES', 'CH'];
  for (const country of order) {
    const schools = d.schools.filter(s => s.country === country);
    if (!schools.length) continue;
    const section = el(`<section class="country-group"><div class="country-head"><div><span class="eyebrow">${schools.length} ${schools.length === 1 ? 'escuela' : 'escuelas'}</span><h2>${esc(COUNTRY_NAMES[country] || country)}</h2></div><p>${esc(COUNTRY_NOTES[country] || '')}</p></div><div class="covers"></div></section>`);
    const grid = section.querySelector('.covers');
    for (const s of schools) {
      grid.appendChild(el(`<a class="cover reveal" href="#escuela/${esc(s.id)}">
        ${img(s.hero_image || { placeholder: `${s.short_name} — portada pendiente`, query: '' })}
        <h3>${esc(s.short_name || s.name)}</h3>
        <p>${esc(s.tagline || s.fame || (s.has_site ? '' : 'Micrositio pendiente de investigación.'))}</p>
        <div class="meta">${esc(s.city || '')} · ${s.duration_months} m${s.target ? ' · ' + esc(fmtDate(s.target.deadline, { year: false })) : ''}${s.has_site ? ` · ${s.links} enlaces · ${s.videos} vídeos · ${s.clubs} clubs` : ''}${s.app ? ' · ' + esc(s.app.status) : ''}</div>
      </a>`));
    }
    root.appendChild(section);
  }
}
