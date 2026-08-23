/* Ruta MBA · hub-sync — empuja el estado de esta app al hub local (127.0.0.1:8120).
   Uso: etiqueta script con src=".../hub-sync.js" data-app="toefl-lab" data-keys="toefl-lab-v1"
   (o el mismo código inline con los data-attributes). No escribir la etiqueta de cierre aquí: rompe el inline.
   Silencioso: si el hub no está corriendo, no pasa nada. Nunca lee nada que no esté en data-keys.
   Sincroniza al cargar, al ocultar la pestaña y cada 5 minutos. */
(function () {
  var s = document.currentScript || {};
  var APP = (s.dataset && s.dataset.app) || 'app';
  var KEYS = ((s.dataset && s.dataset.keys) || '').split(',').map(function (k) { return k.trim(); }).filter(Boolean);
  var HUB = (s.dataset && s.dataset.hub) || 'http://127.0.0.1:8120';
  if (!KEYS.length || !window.fetch || !window.localStorage) return;
  var last = '';
  function sync() {
    var data = {}, sig = '';
    for (var i = 0; i < KEYS.length; i++) { var v = localStorage.getItem(KEYS[i]); if (v != null) { data[KEYS[i]] = v; sig += v.length + ':'; } }
    if (!sig || sig === last) return;
    last = sig;
    try {
      fetch(HUB + '/api/ingest/' + encodeURIComponent(APP), { method: 'POST', mode: 'cors', keepalive: true,
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ app: APP, data: data, at: Date.now() }) })
        .catch(function () { last = ''; });
    } catch (e) { last = ''; }
  }
  setTimeout(sync, 1500);
  document.addEventListener('visibilitychange', function () { if (document.hidden) sync(); });
  window.addEventListener('pagehide', sync);
  setInterval(sync, 5 * 60 * 1000);
  window.rutaMbaSync = sync;
})();
