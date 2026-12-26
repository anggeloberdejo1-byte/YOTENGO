/* YOTENGO — trabajador de la app: la deja abrir sin internet y sirve las canciones guardadas en el celular */
const SHELL = 'yotengo-shell-v110';
const DATOS = 'yotengo-datos-v100';
const AUDIO = 'yotengo-audio';            // las canciones descargadas; no se borra al actualizar la app
const BASICOS = ['/', '/manifest.json', '/icono-180.png', '/icono-192.png', '/icono-512.png',
  ...['vinilos.js', 'vinilos.css', 'brazo.webp', 'sombra.webp', 'boton.webp', 'chico.webp', 'lampara.webp', 'carton.webp'].map(x => '/vinilos/' + x), '/estudio/estudio.js', '/estudio/estudio.css'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(SHELL).then(c => c.addAll(BASICOS)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('yotengo-') && ![SHELL, DATOS, AUDIO].includes(k)).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

/* El iPhone pide el audio por pedazos (Range): se responde con el pedazo exacto desde lo guardado */
async function servirAudio(req) {
  const url = new URL(req.url); url.search = '';
  const guardado = await caches.open(AUDIO).then(c => c.match(url.href));
  if (!guardado) {
    try { return await fetch(req); } catch (_) { return new Response('', { status: 504 }); }
  }
  const rango = req.headers.get('range');
  if (!rango) return guardado;
  const blob = await guardado.blob(), total = blob.size;
  const m = /bytes=(\d*)-(\d*)/.exec(rango) || [];
  let ini = m[1] ? parseInt(m[1], 10) : 0, fin = m[2] ? parseInt(m[2], 10) : total - 1;
  if (!m[1] && m[2]) { ini = Math.max(0, total - parseInt(m[2], 10)); fin = total - 1; }
  fin = Math.min(fin, total - 1);
  return new Response(blob.slice(ini, fin + 1), {
    status: 206,
    headers: { 'Content-Type': 'audio/mp4', 'Content-Range': `bytes ${ini}-${fin}/${total}`, 'Content-Length': String(fin - ini + 1), 'Accept-Ranges': 'bytes' }
  });
}

/* Datos (playlists, estado): primero internet; si no hay, lo último guardado */
async function redPrimero(req, cache) {
  try {
    const r = await fetch(req);
    if (r.ok) { const copia = r.clone(); caches.open(cache).then(c => c.put(req, copia)); }
    return r;
  } catch (_) {
    const g = await caches.match(req);
    return g || new Response(JSON.stringify({ error: 'sin_conexion' }), { status: 503, headers: { 'Content-Type': 'application/json' } });
  }
}

self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin) return;
  if (url.pathname.startsWith('/api/offline/')) { e.respondWith(servirAudio(req)); return; }
  if (/^\/api\/(estado|vinilos|playlists(\/[^/]+)?|mio\/(likes|historial))$/.test(url.pathname)) { e.respondWith(redPrimero(req, DATOS)); return; }
  if (url.pathname.startsWith('/api/')) return;                       // el resto necesita a la Mac
  if (req.mode === 'navigate' || BASICOS.includes(url.pathname)) { e.respondWith(redPrimero(req, SHELL)); return; }
});
