"""Revision automatica de la interfaz con un navegador de verdad. Sin dependencias.

    python app/server.py --port 8120        (en otra consola, o run.bat)
    python tools/uicheck.py                 revision completa
    python tools/uicheck.py --rapido        solo el recorrido de rutas
    python tools/uicheck.py --json          salida en JSON

Que revisa, y por que cada cosa esta aqui (cada una nacio de un defecto real):

  recorrido    Visita las 10 vistas y los 15 micrositios y reporta errores de JS, peticiones que
               fallan, vistas que quedan vacias y vistas lentas.
  desborde     Mide a 390 px si algo se sale de la pantalla, ignorando lo que vive dentro de un
               contenedor con scroll horizontal (el carrusel se sale a proposito).
  tabla        La tabla de Escuelas tiene 10 columnas y solia esconder dos sin avisar: mide cuanto
               queda fuera del marco.
  contraste    Texto pequenio contra su fondo real. AA pide 4.5:1; el tono de las etiquetas daba 2.77.
  sin_red      Corta los dominios externos y cuenta imagenes rotas visibles: la app promete funcionar
               sin internet, asi que ninguna debe quedar rota (deben caer al hueco descrito).

Sale con codigo != 0 si encuentra algo que romper el contrato: errores de JS, peticiones fallidas,
vistas vacias, desbordes reales o imagenes rotas sin reponer. El contraste y la tabla se reportan
pero no cortan: son juicio de disenio, no fallas duras.
"""
import base64
import hashlib
import json
import os
import socket
import struct
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.environ.get("RUTA_MBA_URL", "http://127.0.0.1:8120")
PUERTO_CDP = 9222
CHROMES = [
    os.environ.get("CHROME", ""),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/usr/bin/google-chrome", "/usr/bin/chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]

VISTAS = ["hoy", "calendario", "escuelas", "escuela", "aplicaciones", "patrocinio",
          "finanzas", "historias", "ensayos", "entrevista"]


# ---------------------------------------------------------------- WebSocket minimo (RFC 6455)
class WS:
    def __init__(self, url, timeout=300):
        u = url.split("://", 1)[1]
        hostport, path = u.split("/", 1)
        host, port = hostport.split(":")
        self.s = socket.create_connection((host, int(port)), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((
            "GET /%s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, hostport, key)).encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.s.recv(4096)
        if b"101" not in buf.split(b"\r\n")[0]:
            raise RuntimeError("el navegador no acepto la conexion de depuracion")
        self.rest = buf.split(b"\r\n\r\n", 1)[1]
        self._id = 0

    def _send_raw(self, data):
        hdr = bytearray([0x81])
        n, mask = len(data), os.urandom(4)
        if n < 126:
            hdr.append(0x80 | n)
        elif n < 65536:
            hdr.append(0x80 | 126); hdr += struct.pack(">H", n)
        else:
            hdr.append(0x80 | 127); hdr += struct.pack(">Q", n)
        hdr += mask
        self.s.sendall(bytes(hdr) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _read(self, n):
        while len(self.rest) < n:
            chunk = self.s.recv(65536)
            if not chunk:
                raise EOFError
            self.rest += chunk
        out, self.rest = self.rest[:n], self.rest[n:]
        return out

    def _recv(self):
        while True:
            b0, b1 = self._read(2)
            op, n = b0 & 0x0F, b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            payload = self._read(n)
            if op == 1:
                return json.loads(payload.decode())
            if op == 8:
                raise EOFError("el navegador cerro la conexion")

    def cmd(self, method, params=None):
        self._id += 1
        mine = self._id
        self._send_raw(json.dumps({"id": mine, "method": method, "params": params or {}}).encode())
        while True:
            m = self._recv()
            if m.get("id") == mine:
                return m.get("result", {})

    def js(self, expr):
        r = self.cmd("Runtime.evaluate",
                     {"expression": expr, "returnByValue": True, "awaitPromise": True})
        if r.get("exceptionDetails"):
            raise RuntimeError(json.dumps(r["exceptionDetails"], ensure_ascii=False)[:400])
        return r.get("result", {}).get("value")


# ---------------------------------------------------------------- navegador
def buscar_chrome():
    for c in CHROMES:
        if c and os.path.isfile(c):
            return c
    return None


class Navegador:
    def __init__(self, ancho, alto, perfil):
        exe = buscar_chrome()
        if not exe:
            raise SystemExit("No encontre Chrome ni Edge. Pon la ruta en la variable CHROME.")
        self.p = subprocess.Popen(
            [exe, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
             "--remote-debugging-port=%d" % PUERTO_CDP, "--user-data-dir=" + perfil,
             "--window-size=%d,%d" % (ancho, alto),
             "--blink-settings=preferredColorScheme=1", BASE + "/#hoy"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        tgt = None
        for _ in range(80):
            try:
                data = json.loads(urllib.request.urlopen(
                    "http://127.0.0.1:%d/json" % PUERTO_CDP, timeout=2).read())
                tgt = next((t for t in data if t.get("type") == "page" and t.get("webSocketDebuggerUrl")), None)
                if tgt:
                    break
            except Exception:
                pass
            time.sleep(0.4)
        if not tgt:
            self.cerrar()
            raise SystemExit("El navegador no expuso la pagina en el puerto de depuracion.")
        self.ws = WS(tgt["webSocketDebuggerUrl"])
        self.ws.cmd("Emulation.setDeviceMetricsOverride",
                    {"width": ancho, "height": alto, "deviceScaleFactor": 1, "mobile": ancho < 600})
        time.sleep(2.5)

    def sin_red(self, patrones):
        self.ws.cmd("Network.enable")
        self.ws.cmd("Network.setBlockedURLs", {"urls": patrones})

    def cerrar(self):
        try:
            self.p.terminate()
        except Exception:
            pass


# ---------------------------------------------------------------- sondas (JS que corre en la pagina)
JS_RECORRIDO = r"""
(async () => {
  const errores = [], red = [];
  window.addEventListener('error', e => errores.push({ ruta: location.hash, msg: String(e.message) }));
  window.addEventListener('unhandledrejection', e => errores.push({ ruta: location.hash,
      msg: 'promesa: ' + String((e.reason && e.reason.message) || e.reason) }));
  const of = window.fetch;
  window.fetch = async (...a) => { const r = await of(...a);
    if (!r.ok) red.push({ ruta: location.hash, url: String(a[0]), status: r.status }); return r; };
  const rutas = __RUTAS__;
  const vacias = [], lentas = [];
  for (const r of rutas) {
    const t0 = performance.now();
    location.hash = '#' + r;
    await new Promise(res => setTimeout(res, 850));
    const main = document.querySelector('main');
    const txt = (main ? main.innerText : '').trim();
    const ms = Math.round(performance.now() - t0);
    if (txt.length < 120) vacias.push({ ruta: r, chars: txt.length });
    if (ms > 1400) lentas.push({ ruta: r, ms });
  }
  return { rutas: rutas.length, errores, peticiones_fallidas: red, vistas_vacias: vacias, lentas };
})()
"""

JS_DESBORDE = r"""
(async () => {
  location.hash = '#__RUTA__';
  await new Promise(r => setTimeout(r, 1400));
  document.querySelectorAll('.reveal').forEach(n => n.classList.add('in'));
  const vw = document.documentElement.clientWidth;
  const fuera = [...document.querySelectorAll('main *')].filter(n => {
    const r = n.getBoundingClientRect();
    if (r.width === 0 || r.right <= vw + 2) return false;
    for (let p = n.parentElement; p; p = p.parentElement)
      if (/auto|scroll/.test(getComputedStyle(p).overflowX)) return false;
    return true;
  }).map(n => ({ tag: n.tagName, cls: String(n.className).slice(0, 40) }));
  return { viewport: vw, desbordes: fuera.length, ejemplos: fuera.slice(0, 5) };
})()
"""

JS_TABLA = r"""
(async () => {
  location.hash = '#escuelas';
  await new Promise(r => setTimeout(r, 1600));
  const w = document.querySelector('.table-wrap');
  if (!w) return null;
  return { columnas: document.querySelectorAll('table.cmp thead th').length,
           oculto_px: Math.round(w.scrollWidth - w.clientWidth) };
})()
"""

JS_CONTRASTE = r"""
(async () => {
  location.hash = '#escuela/booth';
  await new Promise(r => setTimeout(r, 2200));
  const rgb = s => (s.match(/[\d.]+/g) || []).slice(0, 3).map(Number);
  const lum = c => { const [r,g,b] = c.map(v => { v/=255;
    return v <= .03928 ? v/12.92 : Math.pow((v+.055)/1.055, 2.4); });
    return .2126*r + .7152*g + .0722*b; };
  const paper = getComputedStyle(document.body).backgroundColor;
  const out = [];
  for (const sel of ['.eyebrow', '.chap .k', '.xs.faint', '.small.muted', '.prose', '.sig .s p',
                     '.sig .s .trip-when', '.tl-item .r', '.list .who']) {
    const n = document.querySelector(sel);
    if (!n) continue;
    const cs = getComputedStyle(n);
    let bg = cs.backgroundColor, p = n;
    while (/, 0\)$/.test(bg) && p.parentElement) { p = p.parentElement; bg = getComputedStyle(p).backgroundColor; }
    const l1 = lum(rgb(cs.color)), l2 = lum(rgb(bg));
    const ratio = (Math.max(l1,l2) + .05) / (Math.min(l1,l2) + .05);
    const px = parseFloat(cs.fontSize);
    const grande = px >= 24 || (px >= 18.66 && Number(cs.fontWeight) >= 700);
    out.push({ sel, px: +px.toFixed(1), ratio: +ratio.toFixed(2), minimo: grande ? 3 : 4.5,
               pasa: ratio >= (grande ? 3 : 4.5) });
  }
  return out;
})()
"""

JS_SIN_RED = r"""
(async () => {
  const escuelas = __ESCUELAS__;
  const out = [];
  for (const s of escuelas) {
    location.hash = '#escuela/' + s;
    await new Promise(r => setTimeout(r, 1100));
    document.querySelectorAll('img').forEach(i => { i.loading = 'eager'; });
    window.scrollTo(0, document.body.scrollHeight);
    await new Promise(r => setTimeout(r, 1500));
    window.scrollTo(0, 0);
    await new Promise(r => setTimeout(r, 1100));
    const rotas = [...document.querySelectorAll('img')].filter(i =>
      i.complete && i.naturalWidth === 0 && getComputedStyle(i).display !== 'none'
      && i.getBoundingClientRect().width > 0);
    out.push({ escuela: s, capitulos: document.querySelectorAll('.chap').length,
               rotas: rotas.length, repuestos: document.querySelectorAll('.ph-fallo').length });
  }
  return out;
})()
"""


# ---------------------------------------------------------------- utilidades
def escuelas_de_contenido():
    d = os.path.join(ROOT, "content", "schools")
    return sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json") and not f.startswith("_"))


def dominios_externos():
    """Los servidores ajenos de los que cuelga alguna imagen; son los que se cortan para simular sin red."""
    hosts = {"i.ytimg.com"}
    d = os.path.join(ROOT, "content", "schools")
    for fn in os.listdir(d):
        if not fn.endswith(".json") or fn.startswith("_"):
            continue
        with open(os.path.join(d, fn), encoding="utf-8") as f:
            doc = json.load(f)
        urls = []
        im = (doc.get("hero") or {}).get("image") or {}
        if im.get("url"):
            urls.append(im["url"])
        for g in doc.get("gallery") or []:
            if g.get("url"):
                urls.append(g["url"])
        for u in urls:
            if u.startswith("http"):
                hosts.add(u.split("/")[2])
    return ["*%s*" % h for h in sorted(hosts)]


def servidor_vivo():
    try:
        urllib.request.urlopen(BASE + "/api/health", timeout=3).read()
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- informe
def main():
    args = sys.argv[1:]
    rapido, como_json = "--rapido" in args, "--json" in args
    if not servidor_vivo():
        raise SystemExit("No responde %s. Levanta la app primero:  python app/server.py --port 8120" % BASE)

    perfil = os.path.join(os.environ.get("TEMP") or "/tmp", "ruta-mba-uicheck")
    escuelas = escuelas_de_contenido()
    rutas = VISTAS + ["escuela/" + s for s in escuelas]
    r = {}

    nav = Navegador(1400, 1200, perfil)
    try:
        r["recorrido"] = nav.ws.js(JS_RECORRIDO.replace("__RUTAS__", json.dumps(rutas)))
        if not rapido:
            r["tabla"] = nav.ws.js(JS_TABLA)
            r["contraste"] = nav.ws.js(JS_CONTRASTE)
    finally:
        nav.cerrar()

    if not rapido:
        nav = Navegador(390, 1400, perfil + "-movil")
        try:
            r["movil"] = nav.ws.js(JS_DESBORDE.replace("__RUTA__", "hoy"))
        finally:
            nav.cerrar()

        nav = Navegador(1400, 1000, perfil + "-sinred")
        try:
            nav.sin_red(dominios_externos())
            r["sin_red"] = nav.ws.js(JS_SIN_RED.replace("__ESCUELAS__", json.dumps(escuelas)))
        finally:
            nav.cerrar()

    if como_json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0

    duros = 0
    rec = r["recorrido"]
    print("Revision de interfaz — %s" % BASE)
    print("=" * 78)
    print("RECORRIDO  %d rutas (%d vistas + %d micrositios)" % (rec["rutas"], len(VISTAS), len(escuelas)))
    for k, etiqueta in (("errores", "errores de JS"), ("peticiones_fallidas", "peticiones fallidas"),
                        ("vistas_vacias", "vistas vacias"), ("lentas", "vistas lentas (>1.4 s)")):
        n = len(rec[k])
        duros += n if k != "lentas" else 0
        print("  %-26s %3d %s" % (etiqueta, n, "" if not n else "<-- " + json.dumps(rec[k][:3], ensure_ascii=False)[:120]))

    if not rapido:
        m = r["movil"]
        duros += m["desbordes"]
        print("\nMOVIL (%d px)" % m["viewport"])
        print("  %-26s %3d %s" % ("desbordes horizontales", m["desbordes"],
                                  "" if not m["desbordes"] else json.dumps(m["ejemplos"][:2], ensure_ascii=False)[:110]))

        t = r.get("tabla")
        if t:
            print("\nTABLA DE ESCUELAS")
            print("  %-26s %3d columnas, %d px fuera del marco%s" % (
                "ancho", t["columnas"], t["oculto_px"],
                "" if t["oculto_px"] <= 10 else "  <-- se esconden columnas"))

        print("\nCONTRASTE DE TEXTO (WCAG AA)")
        for c in r["contraste"]:
            print("  %-22s %5.1f px  %5.2f:1  minimo %.1f  %s" % (
                c["sel"], c["px"], c["ratio"], c["minimo"], "ok" if c["pasa"] else "BAJO"))

        sr = r["sin_red"]
        rotas = sum(x["rotas"] for x in sr)
        duros += rotas
        print("\nSIN INTERNET (dominios externos bloqueados)")
        print("  %-26s %3d escuelas, %d huecos repuestos" % (
            "paginas completas", sum(1 for x in sr if x["capitulos"] >= 10), sum(x["repuestos"] for x in sr)))
        print("  %-26s %3d %s" % ("imagenes rotas visibles", rotas,
                                  "" if not rotas else json.dumps([x for x in sr if x["rotas"]][:3], ensure_ascii=False)[:120]))

    print("\n%s" % ("TODO EN VERDE" if duros == 0 else "%d PROBLEMAS DUROS" % duros))
    return 1 if duros else 0


if __name__ == "__main__":
    sys.exit(main())
