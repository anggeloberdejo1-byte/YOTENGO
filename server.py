"""
YOTENGO — servidor local (privado, corre solo en tu computadora: Mac o Windows)
Inicio con recomendaciones propias, Me gusta, Seguir canales, historial y descargas MP3/MP4.
Abre http://127.0.0.1:5055
"""
import base64
import hashlib
import html as html_mod
import difflib
import statistics
import json
import math
import os
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import defaultdict
from pathlib import Path

from flask import Flask, Response, jsonify, redirect, request, send_file, send_from_directory
import shutil
import sys
import subprocess
import yt_dlp

# ffmpeg portátil si no hay uno instalado (para convertir a MP3 y unir video+audio)
if not shutil.which("ffmpeg"):
    try:
        import static_ffmpeg
        static_ffmpeg.add_paths()
    except Exception as _e:
        print("Aviso: no se encontró ffmpeg:", _e)

BASE = Path(__file__).resolve().parent
ES_WIN = sys.platform == "win32"

# Carpeta de datos de cada navegador (en Mac: ~/Library/Application Support/...; en Windows: AppData\Local\...\User Data)
_NAV_WIN = {"Google/Chrome": "Google/Chrome/User Data", "BraveSoftware/Brave-Browser": "BraveSoftware/Brave-Browser/User Data",
            "Microsoft Edge": "Microsoft/Edge/User Data", "Chromium": "Chromium/User Data", "Vivaldi": "Vivaldi/User Data"}


def raiz_nav(carpeta):
    if ES_WIN:
        local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return local / _NAV_WIN.get(carpeta, carpeta or "")
    return Path.home() / "Library/Application Support" / (carpeta or "")


def abrir_en_sistema(destino):
    """Abre una carpeta o una dirección web con el programa de la computadora (Finder, Explorador, navegador)."""
    destino = str(destino)
    if ES_WIN:
        os.startfile(destino)
    else:
        subprocess.Popen(["open", destino], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def python_de(entorno):
    """El Python de un entorno: bin/python en Mac, Scripts\\python.exe en Windows."""
    return Path(entorno) / ("Scripts/python.exe" if ES_WIN else "bin/python")


DATA_FILE = BASE / "perfil.json"
DOWNLOAD_DIR = Path.home() / "Downloads" / "YOTENGO"
_ANTERIOR = Path.home() / "Downloads" / "Descarga Pro"
if _ANTERIOR.exists() and not DOWNLOAD_DIR.exists():   # conserva lo descargado con el nombre anterior
    try:
        _ANTERIOR.rename(DOWNLOAD_DIR)
    except Exception:
        DOWNLOAD_DIR = _ANTERIOR
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

VERSION = "2026.12.29.36-salta"   # debe coincidir con la de la página

app = Flask(__name__, static_folder=str(BASE / "static"), static_url_path="")
lock = threading.Lock()

SEMILLAS = [
    "salsa dura en vivo", "latin jazz", "afro house mix", "deep house set",
    "hard techno set", "salsa brava clásica", "boogaloo", "timba cubana",
    "congas solo", "bossa nova", "afro cuban jazz", "melodic techno",
]
PALABRAS_VACIAS = set("""
de la el los las y en del con por para un una al lo que se su sus a o mix
official video audio oficial lyric lyrics letra hd 4k full feat ft vs the
and of in to on live en vivo remix version
""".split())

# ------------------------------------------------------------------ perfil
VACIO = {"eventos": [], "descargados": [], "ocultos": [], "likes": [], "siguiendo": [],
         "historial": [], "playlists": [],
         "config": {"cuenta": False, "navegador": "chrome", "paleta": "atardecer", "modo": "auto",
                    "idioma": "es", "automix": True, "cuidado": True, "tope": 0.5}}


def cargar():
    p = {}
    if DATA_FILE.exists():
        try:
            p = json.loads(DATA_FILE.read_text("utf-8"))
        except Exception:
            p = {}
    for k, v in VACIO.items():
        if k in ("likes", "playlists", "eventos", "historial", "ocultos", "siguiendo") and "cuentas" in p:
            continue
        p.setdefault(k, json.loads(json.dumps(v)))
    for k, v in VACIO["config"].items():
        p["config"].setdefault(k, v)
    if p.get("favoritos"):  # migrar favoritos de la versión anterior a Me gusta
        for f in p.pop("favoritos"):
            if not any(l["id"] == f["id"] for l in p.setdefault("likes", [])):
                p["likes"].append(f)
    return p


def guardar():
    DATA_FILE.write_text(json.dumps(perfil, ensure_ascii=False, indent=1), "utf-8")


perfil = cargar()


# ------------------------------------------------------------------ cada cuenta de YouTube con lo suyo
# Cada perfil de Chrome (= cuenta de YouTube) tiene sus propios Me gusta, playlists, historial, búsquedas y lo que sigue.
# Cada perfil de Chrome guarda en una cookie quién es ("yt_perfil"), así dos ventanas abiertas a la vez no se mezclan.
POR_CUENTA = ("likes", "playlists", "eventos", "historial", "ocultos", "siguiendo", "vistos", "recibidos")
_hilo = threading.local()
_ultima_cuenta = [None]
_temporales = {}               # datos de pestañas que aún no se sabe de quién son (no se guardan)


def cuenta_de_hilo():
    return getattr(_hilo, "cuenta", None) or _ultima_cuenta[0] or perfil_base.get("cuenta_activa") or "local"


class Perfil(dict):
    """El perfil de siempre, pero likes/playlists/historial/eventos/ocultos/siguiendo salen de la cuenta de quien pregunta."""
    def _datos(self):
        clave = cuenta_de_hilo()
        if clave.startswith("identificando:"):
            c = _temporales.setdefault(clave, {})
            for k in POR_CUENTA:
                c.setdefault(k, {} if k == "vistos" else [])
            return c
        cuentas = dict.setdefault(self, "cuentas", {})
        c = cuentas.setdefault(clave, {})
        for k in POR_CUENTA:
            c.setdefault(k, {} if k == "vistos" else [])
        return c

    def __getitem__(self, k):
        return self._datos()[k] if k in POR_CUENTA else dict.__getitem__(self, k)

    def __setitem__(self, k, v):
        if k in POR_CUENTA:
            self._datos()[k] = v
        else:
            dict.__setitem__(self, k, v)

    def get(self, k, d=None):
        return self._datos().get(k, d) if k in POR_CUENTA else dict.get(self, k, d)

    def setdefault(self, k, d=None):
        return self._datos().setdefault(k, d) if k in POR_CUENTA else dict.setdefault(self, k, d)


def _juntar(viejo, nuevo):
    """Une dos listas sin repetir (no pisa nada)."""
    out = list(viejo)
    for x in nuevo:
        if x not in out:
            out.append(x)
    return out


def _a_cuentas(p):
    """Pasa el formato anterior (cuenta_activa + por_cuenta, o todo suelto) al de cuentas separadas, sin perder nada."""
    cuentas = p.setdefault("cuentas", {})
    activa = p.get("cuenta_activa") or "local"
    for clave, datos in (p.pop("por_cuenta", None) or {}).items():
        c = cuentas.setdefault(clave, {})
        for k, v in datos.items():
            c[k] = {**v, **c.get(k, {})} if isinstance(v, dict) else _juntar(c.get(k, []), v)
    for k in POR_CUENTA:
        if k in p:
            v = p.pop(k)
            if v:
                c = cuentas.setdefault(activa, {})
                c[k] = {**v, **c.get(k, {})} if isinstance(v, dict) else _juntar(c.get(k, []), v)
    for c in cuentas.values():
        if c.get("eventos"):
            c["eventos"].sort(key=lambda e: e.get("t", 0))
        if c.get("historial"):
            c["historial"].sort(key=lambda e: -e.get("t", 0))
            vistos, h = set(), []
            for e in c["historial"]:
                if e.get("id") not in vistos:
                    vistos.add(e.get("id")); h.append(e)
            c["historial"] = h
    return p


class HiloConCuenta(threading.Thread):
    """Un hilo que trabaja para la misma cuenta que lo lanzó."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._cuenta = (getattr(_hilo, "cuenta", None), getattr(_hilo, "dir", None), getattr(_hilo, "identificando", False))

    def run(self):
        _hilo.cuenta, _hilo.dir, _hilo.identificando = self._cuenta
        super().run()


perfil_base = _a_cuentas(perfil)
perfil = Perfil(perfil_base)


def perfiles_nav():
    nav = dict.get(perfil, "config", {}).get("navegador", "chrome")
    carpeta = CARPETAS_NAV.get(nav)
    try:
        estado = json.loads((raiz_nav(carpeta) / "Local State").read_text("utf-8"))
        prof = estado.get("profile") or {}
        return nav, prof.get("last_used"), prof.get("info_cache") or {}
    except Exception:
        return nav, None, {}


# ---- ¿De qué perfil de Chrome viene esta pestaña?
# Cada perfil de Chrome guarda sus propias cookies. YOTENGO le deja a cada uno una cookie con un nombre único
# ("yt_<marca>") y luego la busca dentro de las cookies de cada perfil de Chrome en el disco: el perfil que la
# tenga es el dueño de esa pestaña. No depende de "el último perfil que abriste", que Chrome anota tarde.
import secrets
import sqlite3

_marcas_pendientes = {}          # marca -> momento en que se creó


def _buscar_marca(marca):
    """Devuelve la carpeta del perfil de Chrome que tiene la cookie de esta marca, o None si todavía no aparece."""
    nav, _, info = perfiles_nav()
    base = raiz_nav(CARPETAS_NAV.get(nav))
    nombre = "yt_" + marca
    for carpeta in info:
        for db in (base / carpeta / "Network" / "Cookies", base / carpeta / "Cookies"):
            if not db.exists():
                continue
            try:
                con = sqlite3.connect(f"file:{db}?immutable=1", uri=True)
                fila = con.execute("SELECT 1 FROM cookies WHERE name=? LIMIT 1", (nombre,)).fetchone()
                con.close()
                if fila:
                    return carpeta
            except Exception:
                pass
    return None


def _dueno_de(marca):
    marcas = dict.setdefault(perfil, "config", {}).setdefault("marcas", {})
    if marca in marcas:
        return marcas[marca]
    carpeta = _buscar_marca(marca)
    if carpeta:
        with lock:
            marcas[marca] = carpeta
            _marcas_pendientes.pop(marca, None)
            guardar()
        cache_inicio.clear(); ultimo_inicio.clear()
    return carpeta


@app.before_request
def _antes():
    _hilo.cuenta = None
    _hilo.dir = None
    _hilo.marca_nueva = None
    _hilo.identificando = False
    _hilo.elegir = False
    if not request.path.startswith("/api/"):
        return
    nav = dict.get(perfil, "config", {}).get("navegador", "chrome")
    marca = request.cookies.get("yt_marca")
    if not marca or not re.fullmatch(r"[a-f0-9]{16}", marca):
        marca = secrets.token_hex(8)
        _hilo.marca_nueva = marca
        _marcas_pendientes[marca] = time.time()
    _hilo.marca = marca
    # Desde otro aparato (celular u otra compu por Tailscale/red) la cookie no está en el Chrome de esta Mac:
    # ahí no se busca, se le pregunta a la persona quién es (una sola vez).
    host = (request.host or "").split(":")[0]
    remoto = host not in ("127.0.0.1", "localhost", "::1", "[::1]")
    marcas = dict.setdefault(perfil, "config", {}).setdefault("marcas", {})
    carpeta = marcas.get(marca) if remoto else _dueno_de(marca)
    if carpeta:
        _hilo.dir = carpeta
        _hilo.cuenta = f"{nav}:{carpeta}"
    else:
        # Chrome todavía no guardó la cookie en el disco (tarda unos segundos): mientras tanto, nada de nadie.
        _hilo.identificando = True
        _hilo.cuenta = "identificando:" + marca
        primero = _marcas_pendientes.setdefault(marca, time.time())
        _hilo.elegir = remoto or time.time() - primero > 45
    _ultima_cuenta[0] = _hilo.cuenta if carpeta else _ultima_cuenta[0]


@app.after_request
def _despues(resp):
    m = getattr(_hilo, "marca_nueva", None)
    if m:
        diez_anos = 10 * 365 * 24 * 3600
        resp.set_cookie("yt_marca", m, max_age=diez_anos, samesite="Lax")
        resp.set_cookie("yt_" + m, "1", max_age=diez_anos, samesite="Lax")
    return resp


@app.post("/api/cuenta/perfil")
def api_cuenta_perfil():
    """Elegir a mano de quién es este perfil de Chrome (o '' para que se vuelva a detectar solo)."""
    d = request.get_json(force=True) or {}
    marca = getattr(_hilo, "marca", None)
    marcas = dict.setdefault(perfil, "config", {}).setdefault("marcas", {})
    with lock:
        if d.get("dir"):
            marcas[marca] = d["dir"]
        else:
            marcas.pop(marca, None)
        guardar()
    cache.clear(); cache_inicio.clear(); ultimo_inicio.clear()
    return jsonify(ok=True)


def registrar(tipo, **datos):
    with lock:
        perfil["eventos"].append({"t": time.time(), "tipo": tipo, **datos})
        perfil["eventos"] = perfil["eventos"][-1000:]
        guardar()
    cache_inicio.clear()


def ficha(d):
    """Datos mínimos de un video para guardar."""
    return {k: d.get(k) for k in ("id", "titulo", "canal", "canal_url", "duracion", "vistas", "miniatura")}


def tokens(texto):
    texto = re.sub(r"[\(\)\[\]\|\-–—:!¡¿?.,\"'#/]", " ", (texto or "").lower())
    return [w for w in texto.split() if len(w) > 2 and w not in PALABRAS_VACIAS]


PESOS = {"busqueda": 3.0, "descarga": 5.0, "like": 6.0, "playlist": 4.0, "reproducir": 1.5, "ocultar": -4.0}
VIDA_MEDIA = 14 * 86400


def intereses():
    """(consultas, canales, palabras) ordenados por peso, con decaimiento en el tiempo."""
    ahora = time.time()
    consultas, canales, palabras = defaultdict(float), defaultdict(float), defaultdict(float)
    for e in perfil["eventos"]:
        w = PESOS.get(e["tipo"], 1) * math.pow(0.5, (ahora - e["t"]) / VIDA_MEDIA)
        if e["tipo"] == "busqueda":
            consultas[e["q"].strip().lower()] += w
            for tk in tokens(e["q"]):
                palabras[tk] += w
        else:
            if e.get("canal"):
                canales[e["canal"]] += w
            for tk in tokens(e.get("titulo")):
                palabras[tk] += w * 0.6
    for s in perfil["siguiendo"]:  # seguir pesa siempre, sin caducar
        canales[s["nombre"]] += 10
    orden = lambda d: [k for k, v in sorted(d.items(), key=lambda x: -x[1]) if v > 0]
    return orden(consultas), orden(canales), orden(palabras)


# ------------------------------------------------------------------ yt-dlp
CARPETAS_NAV = {"chrome": "Google/Chrome", "brave": "BraveSoftware/Brave-Browser", "edge": "Microsoft Edge",
                "chromium": "Chromium", "vivaldi": "Vivaldi", "opera": "com.operasoftware.Opera"}


def perfil_navegador(nav):
    """Perfil de Chrome de quien está usando YOTENGO (o el último que usaste)."""
    if getattr(_hilo, "dir", None):
        return _hilo.dir
    carpeta = CARPETAS_NAV.get(nav)
    if not carpeta:
        return None
    try:
        estado = json.loads((raiz_nav(carpeta) / "Local State").read_text("utf-8"))
        ult = (estado.get("profile") or {}).get("last_used")
        return ult or None
    except Exception:
        return None


def opciones_base(con_cuenta=False):
    o = {"quiet": True, "no_warnings": True}
    if con_cuenta and perfil["config"].get("cuenta") and not getattr(_hilo, "identificando", False):
        nav = perfil["config"].get("navegador", "chrome")
        pf = perfil_navegador(nav)
        o["cookiesfrombrowser"] = (nav, pf) if pf else (nav,)
        o["mark_watched"] = True          # no avisa nada: solo guarda los enlaces de la vista (ver _guardar_seguimiento)
    return o


def normalizar(info):
    out = []
    for e in (info or {}).get("entries") or []:
        vid = e.get("id")
        if not vid or len(vid) != 11:
            continue
        out.append({
            "id": vid,
            "titulo": e.get("title") or "",
            "canal": e.get("channel") or e.get("uploader") or (info.get("channel") or ""),
            "canal_url": e.get("channel_url") or e.get("uploader_url") or info.get("channel_url"),
            "duracion": e.get("duration"),
            "vistas": e.get("view_count"),
            "miniatura": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
        })
    return out


def extraer(url, con_cuenta=False, n=None):
    opts = opciones_base(con_cuenta)
    opts.update({"skip_download": True, "extract_flat": "in_playlist", "noplaylist": True})
    if n:
        opts["playlistend"] = n
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(url, download=False)
    return completar_duraciones(normalizar(info))


# Algunos feeds (sobre todo "Nuevo en tus suscripciones") llegan sin la duración de los videos recién
# subidos, los en vivo y los estrenos. Se le pregunta a YouTube por cada uno (unos 16 KB y 0,2 s) y se recuerda.
_duraciones = {}   # id -> (segundos o None, "vivo" / "estreno" / "")
_lock_dur = threading.Lock()


def duracion_yt(vid):
    with _lock_dur:
        if vid in _duraciones:
            return _duraciones[vid]
    cuerpo = json.dumps({"videoId": vid, "context": {"client": {
        "clientName": "WEB", "clientVersion": "2.20250101.00.00", "hl": "es"}}}).encode()
    pedido = urllib.request.Request("https://www.youtube.com/youtubei/v1/player", cuerpo,
                                    {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(pedido, timeout=6) as r:
            d = json.load(r).get("videoDetails") or {}
    except Exception:
        return None, ""            # sin respuesta: no se guarda, se vuelve a intentar la próxima vez
    seg = int(d.get("lengthSeconds") or 0) or None
    estado = "vivo" if d.get("isLive") else "estreno" if d.get("isUpcoming") else ""
    if not d:
        return None, ""
    with _lock_dur:
        _duraciones[vid] = (seg, estado)
    return seg, estado


def completar_duraciones(videos):
    faltan = [v for v in videos if not v.get("duracion")]
    if faltan:
        with ThreadPoolExecutor(max_workers=8) as ex:
            for v, (seg, estado) in zip(faltan, ex.map(lambda v: duracion_yt(v["id"]), faltan)):
                v["duracion"] = seg
                if estado:
                    v["estado"] = estado
    return videos


class CachePorCuenta(dict):
    """Cada cuenta ve su propio inicio y sus feeds."""
    def get(self, k, d=None):
        return dict.get(self, (cuenta_de_hilo(), k), d)

    def __getitem__(self, k):
        return dict.__getitem__(self, (cuenta_de_hilo(), k))

    def __setitem__(self, k, v):
        dict.__setitem__(self, (cuenta_de_hilo(), k), v)


cache = CachePorCuenta()


def con_cache(clave, fn, ttl=1800):
    hit = cache.get(clave)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    res = fn()
    if res:                       # una búsqueda vacía (YouTube ocupado) no se guarda: se vuelve a intentar
        cache[clave] = (time.time(), res)
    return res


def buscar(q, n=24, cuenta=False):
    cuenta = cuenta and bool(perfil["config"].get("cuenta"))
    def f():
        try:
            r = extraer(f"ytsearch{n}:{q}", con_cuenta=cuenta)
        except Exception:
            if cuenta:            # si las cookies fallan, igual busca
                return extraer(f"ytsearch{n}:{q}")
            raise
        if not r and cuenta:      # con la cuenta vino vacío: se prueba sin ella
            r = extraer(f"ytsearch{n}:{q}")
        return r
    return con_cache(("b", q.lower(), n, cuenta), f)


def sc_usuario(url, n=30):
    """Las canciones de un usuario de SoundCloud (solo las que suenan completas, sin DRM)."""
    llave = json.loads((Path.home() / ".cache/yt-dlp/soundcloud/client_id.json").read_text())["data"]
    def pedir(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": NAV_UA}), timeout=10) as r:
            return json.loads(r.read().decode("utf-8", "ignore"))
    usuario = pedir("https://api-v2.soundcloud.com/resolve?" + urllib.parse.urlencode({"url": url, "client_id": llave}))
    uid = usuario.get("id") if usuario.get("kind") == "user" else (usuario.get("user") or {}).get("id")
    d = pedir(f"https://api-v2.soundcloud.com/users/{uid}/tracks?" + urllib.parse.urlencode({"client_id": llave, "limit": 50}))
    out = []
    for e in d.get("collection") or []:
        if not e.get("id") or not _sc_se_puede(e):
            continue
        img = (e.get("artwork_url") or (e.get("user") or {}).get("avatar_url") or "").replace("-large.", "-t500x500.")
        out.append({"id": f"sc:{e['id']}", "titulo": e.get("title") or "", "canal": (e.get("user") or {}).get("username") or "",
                    "canal_url": (e.get("user") or {}).get("permalink_url"), "fuente": "sc", "miniatura": img,
                    "duracion": (e.get("duration") or 0) / 1000 or None, "vistas": e.get("playback_count")})
    return out[:n]


def _nombres_canal(nombre):
    """'Modd - Topic', 'Modd' y 'Modd - Topic' cuentan como el mismo canal."""
    base = re.sub(r"\s*-\s*topic$", "", nombre, flags=re.I).strip().lower()
    return {nombre.lower(), base, base + " - topic"}


def _url_de_video(vid, nombre):
    """El enlace del canal sacado del propio video (cuando la canción llegó sin él).
    Solo si ese video es de verdad de ese canal (un disco puede usar el video de otro)."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid or ""):
        return None
    try:
        info = info_video(vid)
    except Exception:
        return None
    if (info.get("channel") or info.get("uploader") or "").lower() not in _nombres_canal(nombre):
        return None
    return info.get("channel_url") or info.get("uploader_url")


def videos_canal(nombre, url=None, n=12):
    def f():
        if url and "soundcloud.com" in url:
            return sc_usuario(url, max(n, 30))
        if re.search(r"\s-\s*topic$", nombre, re.I):
            # Los canales «Topic» de YouTube no tienen pestañas: sus canciones se encuentran
            # buscando lo que YouTube publicó a nombre del artista, y solo de ese canal
            base = re.sub(r"\s*-\s*topic$", "", nombre, flags=re.I).strip()
            r = [v for v in extraer(f'ytsearch{max(n * 2, 200)}:"{base}" Provided to YouTube')
                 if (v["canal"] or "").lower() == nombre.lower()]
            for v in r:
                v["canal_url"] = v["canal_url"] or url
            if r:
                return r[:n]
        if url:
            try:
                r = extraer(url.rstrip("/") + "/videos", n=n)
                for v in r:
                    v["canal"] = v["canal"] or nombre
                    v["canal_url"] = v["canal_url"] or url
                if r:
                    return r
            except Exception:
                pass
        base = re.sub(r"\s*-\s*topic$", "", nombre, flags=re.I).strip() or nombre
        todos = extraer(f"ytsearch{n * 2}:{base}")
        r = [v for v in todos if (v["canal"] or "").lower() in _nombres_canal(nombre)]
        if r and r[0].get("canal_url"):                  # se encontró el canal: se muestran sus videos
            try:
                propios = extraer(r[0]["canal_url"].rstrip("/") + "/videos", n=n)
                if propios:
                    return propios
            except Exception:
                pass
        if not r:                                        # artista sin canal propio: lo que hay de él, si de verdad lo nombra
            b = base.lower()
            r = [v for v in todos if b in (v["titulo"] or "").lower() or b in (v["canal"] or "").lower()]
        return r[:n]
    return con_cache(("c", nombre.lower(), url or "", n), f, ttl=3600)


FEEDS = {"suscripciones": ":ytsubs", "historial": ":ythis", "ver_mas_tarde": ":ytwatchlater",
         "me_gusta": ":ytfav", "inicio": ":ytrec"}


def feed_cuenta(nombre, n=36):
    return con_cache(("f", nombre, n), lambda: extraer(FEEDS[nombre], con_cuenta=True, n=n), ttl=900)


# ------------------------------------------------------------------ inicio por estantes
cache_inicio = CachePorCuenta()
ultimo_inicio = CachePorCuenta()          # el último que se armó: se muestra enseguida mientras se hace uno nuevo


NO_MUSICA = re.compile(r"\b(noticias?|noticiero|news|televisi[oó]n|cnn|espn|ufc\w*|nba|nfl|mlb|f[oó]rmula ?[1e]|conferencia|ma[ñn]anera|gobernador|elecciones|"
                       r"congresista|pol[ií]tica|goles|highlights|podcast|cartoon|animated|full episodes?|cap[ií]tulos?|tr[aá]iler|gameplay)\b", re.I)


def _musica_primero(lista):
    """La música adelante y, al final, noticias, deportes y programas. No quita nada."""
    limpio = lambda s: re.sub(r"[^\w\s]", " ", s or "")
    propio = lambda v: re.search(r"(\s-\s*topic|vevo)$", v.get("canal") or "", re.I)
    otros = {v["canal"] for v in lista if v.get("canal") and not propio(v) and (NO_MUSICA.search(limpio(v["canal"])) or NO_MUSICA.search(limpio(v.get("titulo"))))}
    return sorted(lista, key=lambda v: v.get("canal") in otros)


def _busquedas_suyas(consultas, n=6):
    """Sus búsquedas para los estantes: las dos que más pesan y otras al azar entre las demás, sin repetir la misma idea."""
    buenas, ya = [], []
    for q in consultas:
        tk = set(tokens(q))
        if not tk or len(q) > 45 or "http" in q or "www." in q:
            continue
        if any(tk <= o or o <= tk for o in ya):          # «bob marley» y «bob marley live» son la misma idea
            continue
        ya.append(tk); buenas.append(q)
    # las que nombran a alguien de su música van antes que las demás (películas, programas...)
    nombres = {tk for l in [perfil["historial"], perfil["likes"]] + [pl["videos"] for pl in perfil["playlists"]] for v in l for tk in tokens(v.get("canal")) if len(tk) > 3}
    cine = re.compile(r"\b(19|20)\d\d\b|\b(full|movie|film|mosfilm|pel[ií]culas?|trailer|tr[aá]iler|cap[ií]tulos?|episodios?|episode|temporada|entry|serie|gameplay)\b", re.I)
    musica = [q for q in buenas if not cine.search(q) and any(tk in nombres for tk in tokens(q))]
    otras = [q for q in buenas if q not in musica]
    fijas, resto = (musica or buenas)[:2], musica[2:45]
    k = max(0, n - 2)
    varias = random.sample(resto, min(k, len(resto))) if k else []
    faltan = [q for q in otras if q not in fijas and not cine.search(q)]
    return fijas + varias + random.sample(faltan, min(max(0, n - len(fijas) - len(varias)), len(faltan)))


def _lo_suyo():
    """Todas sus canciones (historial, Me gusta, playlists y lo que ha puesto), sin repetir: (fichas, veces, peso, oidas, sirve)."""
    ocultos, fichas = set(perfil["ocultos"]), {}
    malos = ("[deleted", "[private", "video eliminado", "video privado", "deleted video", "private video")
    sirve = lambda v: v.get("id") and v["id"] not in ocultos and v.get("miniatura") and not (v.get("titulo") or "").lower().startswith(malos)
    for l in [perfil["historial"], perfil["likes"]] + [pl["videos"] for pl in perfil["playlists"]]:
        for v in l:
            if sirve(v) and (v["id"] not in fichas or not fichas[v["id"]].get("canal")):
                fichas[v["id"]] = ficha(v)
    ahora, peso, oidas = time.time(), defaultdict(float), {h["id"] for h in perfil["historial"]}
    veces = defaultdict(int)
    for e in perfil["eventos"]:
        vid = e.get("id")
        if e["tipo"] not in ("reproducir", "like", "descarga", "playlist") or not vid:
            continue
        oidas.add(vid)
        veces[vid] += 1
        peso[vid] += {"reproducir": 1, "like": 1.5}.get(e["tipo"], .8) * math.pow(.5, (ahora - e["t"]) / VIDA_MEDIA)
        if vid not in fichas and re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) and e.get("titulo"):
            v = {"id": vid, "titulo": e["titulo"], "canal": e.get("canal") or "", "canal_url": None, "vistas": None,
                 "duracion": (perfil["vistos"].get(vid) or [0, None])[1], "miniatura": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"}
            if sirve(v):
                fichas[vid] = v
    return fichas, veces, peso, oidas, sirve


_sin_topic = lambda c: re.sub(r"\s*-\s*topic$", "", c or "", flags=re.I).strip()


def _estantes_propios(canales, suyo):
    """Estantes hechos solo con lo suyo (lo que escucha, Me gusta y playlists): salen al instante, sin preguntarle a YouTube."""
    ocultos, (fichas, veces, peso, oidas, sirve) = set(perfil["ocultos"]), suyo
    azar = lambda l, n: random.sample(l, min(n, len(l)))
    out = {}
    out["masoidas"] = [("", [fichas[k] for k in sorted(veces, key=lambda k: -peso[k]) if veces[k] > 1 and k in fichas][:30])]
    out["historial"] = [("", [h for h in perfil["historial"] if h["id"] not in ocultos])]
    out["gusta"] = [("", azar([v for v in perfil["likes"] if sirve(v)], 60))]
    por_canal = defaultdict(list)
    for v in fichas.values():
        if v.get("canal"):
            por_canal[_sin_topic(v["canal"])].append(v)
    suyos = [c for c in dict.fromkeys(map(_sin_topic, canales)) if len(por_canal.get(c, ())) >= 8]
    out["canal"] = [(c, azar(por_canal[c], 24)) for c in suyos[:1] + azar(suyos[1:16], 2)]
    # canciones de sus playlists que hace rato no pone; primero las de artistas que sí escucha
    conocidos = set(list(canales)[:120])
    lejos = [v for v in fichas.values() if v["id"] not in oidas and v.get("canal")]
    cerca = [v for v in lejos if v["canal"] in conocidos]
    out["olvidadas"] = [("", azar(cerca, 18) + azar([v for v in lejos if v["canal"] not in conocidos], 12))]
    listas = [pl for pl in perfil["playlists"] if sum(1 for v in pl["videos"] if v.get("canal")) >= max(8, len(pl["videos"]) * .6)]
    listas = [pl for pl in listas if len(pl["videos"]) >= 12] or listas
    out["lista"] = [(pl["nombre"], azar([v for v in pl["videos"] if sirve(v)], 24)) for pl in azar(listas, 2)]
    return out


def _mas_portadas(canales, suyo, ya):
    """Más portadas para pasar en la primera página del Inicio: unas de cada playlist, de cada artista que escucha, lo que bajó,
    lo que repite, lo que oyó y lo que hace rato no suena. Todo suyo y al instante; «ya» son las que están en los estantes."""
    fichas, veces, peso, oidas, sirve = suyo
    ya, grupos = set(ya), []
    revuelto = lambda l: random.sample(l, len(l))

    def grupo(clave, param, lista, n):
        vs = []
        for v in lista:
            if len(vs) >= n:
                break
            if v["id"] not in ya and v["id"] in fichas:
                ya.add(v["id"]); vs.append(fichas[v["id"]])
        if vs:
            grupos.append({"clave": clave, "param": param, "videos": vs})

    grupo("masoidas", "", [fichas[k] for k in sorted(veces, key=lambda k: -peso[k]) if veces[k] > 1 and k in fichas], 30)
    por_canal = defaultdict(list)
    for v in fichas.values():
        if v.get("canal"):
            por_canal[_sin_topic(v["canal"])].append(v)
    # un afiche por artista, con la foto de lo que más le ha puesto; primero los que más escucha
    enlaces = {s["nombre"]: s.get("canal_url") for s in perfil["siguiendo"]}
    artistas = []
    for c in dict.fromkeys(map(_sin_topic, canales)):
        vs = por_canal.get(c, ())
        if len(vs) < 4 or NO_MUSICA.search(c):
            continue
        orden = sorted(revuelto(vs), key=lambda v: -peso.get(v["id"], 0))
        artistas.append({"nombre": c, "url": enlaces.get(c) or next((v["canal_url"] for v in orden if v.get("canal_url")), None),
                         "vid": orden[0]["id"], "total": len(vs), "fotos": [v["miniatura"] for v in orden[:3]]})
        if len(artistas) <= 24:
            grupo("canal", c, orden, 5)
        if len(artistas) >= 36:
            break
    grupo("descargas", "", revuelto([fichas[i] for i in dict.fromkeys(e.get("id") for e in reversed(perfil["eventos"]) if e["tipo"] == "descarga") if i in fichas][:160]), 40)
    grupo("historial", "", revuelto(perfil["historial"]), 40)
    for pl in revuelto(perfil["playlists"]):
        grupo("lista", pl["nombre"], revuelto([v for v in pl["videos"] if sirve(v)]), 5)
    grupo("olvidadas", "", revuelto([v for v in fichas.values() if v["id"] not in oidas and v.get("canal")]), 40)
    return {"grupos": grupos, "artistas": artistas}


def armar_inicio():
    consultas, canales, palabras = intereses()
    excluir = set(perfil["descargados"]) | set(perfil["ocultos"])
    suyo = _lo_suyo()
    propios = _estantes_propios(canales, suyo)
    tareas = []  # (clave_titulo, parametro, funcion)

    seguidos = perfil["siguiendo"][:6]
    for s in seguidos:
        tareas.append(("seguidos", s["nombre"], lambda s=s: videos_canal(s["nombre"], s.get("canal_url"), 8)))
    if perfil["config"].get("cuenta"):
        tareas.insert(0, ("youtube", "", lambda: feed_cuenta("inicio", 48)))
        tareas.append(("subs_yt", "", lambda: feed_cuenta("suscripciones", 30)))
    likes = perfil["likes"][:1] + random.sample(perfil["likes"][1:25], min(1, len(perfil["likes"][1:25])))
    for l in likes:
        tareas.append(("like", l["titulo"], lambda l=l: buscar(f"{l['canal']} {' '.join(tokens(l['titulo'])[:3])}", 20)))
    for q in _busquedas_suyas(consultas):
        tareas.append(("busqueda", q, lambda q=q: buscar(q, 20)))
    if not propios["canal"]:
        for c in [c for c in canales if c not in {s["nombre"] for s in seguidos}][:1]:
            tareas.append(("canal", c, lambda c=c: buscar(c, 20)))
    if len(palabras) >= 3:
        a, b = random.sample(palabras[:10], 2)
        tareas.append(("descubre", f"{a} {b}", lambda q=f"{a} {b}": buscar(q, 20)))
    for s in random.sample(SEMILLAS, 1 if len(tareas) > 6 else 4):
        tareas.append(("semilla", s, lambda s=s: buscar(s, 20)))

    res = {}

    def correr(i, fn):
        try:
            res[i] = fn()
        except Exception:
            res[i] = []

    hilos = [HiloConCuenta(target=correr, args=(i, t[2]), daemon=True) for i, t in enumerate(tareas)]
    [h.start() for h in hilos]
    limite = time.time() + (14 if sum(len(v) for l in propios.values() for _, v in l) > 40 else 45)   # con lo suyo ya hay de sobra: no se espera a lo que tarde
    [h.join(timeout=max(.05, limite - time.time())) for h in hilos]

    monton = defaultdict(list)          # clave -> [(parámetro, videos)]
    for clave, l in propios.items():
        monton[clave] += l
    nuevos_seguidos = []
    for i, (clave, param, _) in enumerate(tareas):
        lista = [v for v in (res.get(i) or []) if v["id"] not in excluir]
        if clave == "seguidos":  # se juntan en un solo estante intercalado
            nuevos_seguidos.append(lista)
        else:
            monton[clave].append((param, _musica_primero(lista) if clave in ("youtube", "subs_yt") else lista))
    mezcla = []
    while any(nuevos_seguidos):
        for l in nuevos_seguidos:
            if l:
                mezcla.append(l.pop(0))
    monton["seguidos"].append(("", _musica_primero(mezcla)))

    # lo suyo primero, alternado con lo que sale de sus búsquedas
    orden = ("gusta", "historial", "youtube", "masoidas", "busqueda", "seguidos", "like", "canal", "busqueda", "lista", "olvidadas", "busqueda",
             "subs_yt", "canal", "busqueda", "lista", "busqueda", "descubre", "canal", "like", "busqueda", "semilla", "semilla", "semilla", "semilla")
    vistos, puestos = set(), {}
    # nada se repite entre estantes: los que tienen menos de donde escoger eligen primero
    for lugar, clave in sorted(enumerate(orden), key=lambda x: {"gusta": 0, "masoidas": 1, "historial": 2}.get(x[1], 3)):
        if not monton[clave]:
            continue
        param, lista = monton[clave].pop(0)
        unicos = []
        for v in lista:
            if v["id"] not in vistos and len(unicos) < (40 if clave in ("gusta", "historial", "youtube") else 30):
                vistos.add(v["id"]); unicos.append(v)
        if len(unicos) >= 3:
            puestos[lugar] = {"clave": clave, "param": param, "videos": unicos}
        else:
            vistos -= {v["id"] for v in unicos}
    estantes = [puestos[k] for k in sorted(puestos)]

    destacado = None
    for e in estantes:
        if e["videos"]:
            destacado = dict(e["videos"].pop(0), clave=e["clave"], param=e["param"])
            break

    chips = list(dict.fromkeys(_busquedas_suyas(consultas, 9) + [s["nombre"] for s in seguidos[:3]] + random.sample(SEMILLAS, 4)))[:14]
    try:
        mas = _mas_portadas(canales, suyo, vistos)
    except Exception:                    # son un extra: si algo raro hay en el perfil, el Inicio sale igual
        mas = {"grupos": [], "artistas": []}
    return {"destacado": destacado, "estantes": estantes, "chips": chips, "mas": mas}


# ------------------------------------------------------------------ descargas
trabajos = {}


def descargar(job_id, d):
    job, vid, formato, calidad = trabajos[job_id], d["id"], d.get("formato", "mp3"), d.get("calidad")

    def gancho(x):
        if x["status"] == "downloading":
            tot = x.get("total_bytes") or x.get("total_bytes_estimate") or 0
            job["progreso"] = round(x.get("downloaded_bytes", 0) * 100 / tot, 1) if tot else 0
            job["estado"] = "descargando"
        elif x["status"] == "finished":
            job["estado"] = "convirtiendo"

    plantilla = str(DOWNLOAD_DIR / "%(title)s.%(ext)s")
    if not vid:
        job.update(estado="error", error="No encontré esta canción")
        return
    disco = d.get("disco_info")          # canción de un disco: va a la carpeta del disco con su portada y su número
    if disco and formato == "mp3":
        plantilla = str(Path(disco["carpeta"]) / (disco["archivo"].replace("%", "%%") + ".%(ext)s"))
    if vid.startswith("sc:"):
        _bajar_sc(job, d, plantilla, gancho)
        return
    if disco and formato == "mp3":
        opts = {"format": "bestaudio/best", "outtmpl": plantilla,
                "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                                    "preferredquality": str(calidad or "320")}]}
    elif formato == "mp3":
        opts = {"format": "bestaudio/best", "outtmpl": plantilla, "writethumbnail": True,
                "postprocessors": [
                    {"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                     "preferredquality": str(calidad or "320")},
                    {"key": "FFmpegMetadata"}, {"key": "EmbedThumbnail"}]}
    else:
        alto = int(calidad or 1080)
        if alto <= 1080:  # H.264: se abre en cualquier programa (QuickTime, Premiere, iPhone)
            fmt = (f"bv*[height<={alto}][vcodec^=avc1]+ba[ext=m4a]/bv*[height<={alto}]+ba/b[height<={alto}]/b")
        else:             # 1440p / 4K: YouTube solo lo ofrece en VP9 o AV1
            fmt = f"bv*[height<={alto}]+ba/b[height<={alto}]/b"
        opts = {"format": fmt, "merge_output_format": "mp4", "outtmpl": plantilla,
                "format_sort": [f"res:{alto}", "fps", "vbr", "abr"]}
    opts.update(opciones_base(con_cuenta=not cuenta_bloqueada()))
    opts.update({"noplaylist": True, "progress_hooks": [gancho]})
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            y.download([f"https://www.youtube.com/watch?v={vid}"])
        if disco and formato == "mp3":
            _etiquetar_disco(Path(disco["carpeta"]) / (disco["archivo"] + ".mp3"), d, disco)
        job.update(estado="listo", progreso=100)
        with lock:
            if vid not in perfil["descargados"]:
                perfil["descargados"].append(vid)
            guardar()
        registrar("descarga", id=vid, titulo=d.get("titulo"), canal=d.get("canal"))
    except Exception as e:
        job.update(estado="error", error=str(e)[:200])


def _nombre_seguro(x):
    x = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "-", (x or "").strip()).strip(" .")
    return x[:120] or "Sin nombre"


def _etiquetar_disco(mp3, d, disco):
    """Le pone al MP3 la portada del disco, el número de pista y los datos del álbum (sin volver a comprimir)."""
    tmp = mp3.with_name(mp3.stem + ".tmp.mp3")
    orden = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(mp3)]
    tapa = Path(disco["tapa"]) if disco.get("tapa") else Path(disco["carpeta"]) / "cover.jpg"
    if tapa.exists():
        orden += ["-i", str(tapa), "-map", "0:a", "-map", "1:v", "-c", "copy", "-disposition:v", "attached_pic",
                  "-metadata:s:v", "title=Album cover", "-metadata:s:v", "comment=Cover (front)"]
    else:
        orden += ["-map", "0:a", "-c", "copy"]
    datos = {"title": d.get("titulo") or "", "artist": d.get("artista") or d.get("canal") or "",
             "album": disco.get("album") or "", "album_artist": disco.get("artista") or "",
             "track": f'{disco["n"]}/{disco["total"]}', "disc": str(disco.get("disco") or 1),
             "date": disco.get("anio") or "", "genre": disco.get("genero") or ""}
    for k, v in datos.items():
        if v:
            orden += ["-metadata", f"{k}={v}"]
    orden += ["-map_metadata", "-1", "-id3v2_version", "3", str(tmp)]
    r = subprocess.run(orden, capture_output=True, text=True)
    if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 0:
        tmp.replace(mp3)
    else:
        tmp.unlink(missing_ok=True)


def bajar_disco(cid, alb, jobs):
    """Baja un disco entero, una canción detrás de otra (suave con YouTube), en su carpeta y en orden."""
    try:
        _bajar_disco(cid, alb, jobs)
        _cola_discos(quitar=cid)
        _a_apple_music(alb)
    finally:
        _discos_activos.discard(cid)


# Al terminar un disco (o una playlist), lo pasa a la app Música del Mac: lo agrega a la biblioteca
# (sale como disco, con su portada y en orden) y arma una playlist "Disco - Artista" con sus canciones.
# Si ya estaba, no duplica nada. Solo en Mac; se apaga con YOTENGO_SIN_APPLE_MUSIC=1.
_SCRIPT_APPLE_MUSIC = """
on run argv
    set nombre to item 1 of argv
    set archivos to {}
    repeat with i from 2 to count of argv
        set end of archivos to (POSIX file (item i of argv))
    end repeat
    set nuevas to 0
    tell application "Music"
        if exists (user playlist nombre) then
            set pl to user playlist nombre
        else
            set pl to make new user playlist with properties {name:nombre}
        end if
        repeat with f in archivos
            try
                set t to add (contents of f)
                set pid to persistent ID of t
                if not (exists (some track of pl whose persistent ID is pid)) then
                    duplicate t to pl
                    set nuevas to nuevas + 1
                end if
            end try
        end repeat
    end tell
    return nuevas
end run
"""


def _a_apple_music(alb):
    if sys.platform != "darwin" or os.environ.get("YOTENGO_SIN_APPLE_MUSIC"):
        return
    if not Path("/System/Applications/Music.app").exists():
        return
    carpeta = _carpeta_de(alb)
    archivos = sorted(str(p) for p in carpeta.glob("*.mp3") if not p.name.endswith(".tmp.mp3"))
    if not archivos:
        return
    if alb.get("es_playlist"):
        nombre = alb.get("titulo") or carpeta.name
    else:
        nombre = f'{alb.get("titulo")} - {alb.get("artista")}' if alb.get("titulo") else carpeta.name
    try:
        r = subprocess.run(["osascript", "-", nombre, *archivos], input=_SCRIPT_APPLE_MUSIC,
                           capture_output=True, text=True, timeout=900)
        if r.returncode:
            print("Apple Music: no pude pasar", nombre, "-", r.stderr.strip()[:300])
        else:
            print(f"Apple Music: {nombre} ({r.stdout.strip()} canciones nuevas en la playlist)")
            registrar("apple_music", titulo=nombre, canciones=len(archivos))
    except Exception as e:
        print("Apple Music: no pude pasar", nombre, "-", e)


def _carpeta_de(alb):
    return DOWNLOAD_DIR / _nombre_seguro(alb.get("carpeta") or f'{alb.get("artista")} - {alb.get("titulo")}')


def _nombre_pista(pistas, k):
    """Número y nombre de archivo de una canción dentro de su disco: ('03', '03 - Título')."""
    p_ = pistas[k]
    varios = any((x.get("disco") or 1) > 1 for x in pistas)
    nn = (f'{p_.get("disco") or 1}-' if varios else "") + f'{p_.get("n") or k + 1:02d}'
    return nn, _nombre_seguro(f'{nn} - {p_.get("titulo")}')


def _estado_disco(cid, alb):
    """¿El disco ya está en Descargas? Mira los archivos de verdad: si borras o mueves la carpeta, se puede bajar otra vez.
    Las canciones que no están en YouTube (id vacío) no cuentan."""
    pistas, carpeta = alb.get("canciones") or [], _carpeta_de(alb)
    toca = [k for k, p_ in enumerate(pistas) if p_.get("id") != "" or (carpeta / (_nombre_pista(pistas, k)[1] + ".mp3")).exists()]
    tiene = sum((carpeta / (_nombre_pista(pistas, k)[1] + ".mp3")).exists() for k in toca)
    estado = "bajando" if cid in _discos_activos else "listo" if toca and tiene == len(toca) else "parte" if tiene else "no"
    return {"estado": estado, "tiene": tiene, "total": len(toca)}


def _bajar_disco(cid, alb, jobs):
    carpeta = _carpeta_de(alb)
    carpeta.mkdir(parents=True, exist_ok=True)
    tapa = carpeta / "cover.jpg"
    if not alb.get("es_playlist") and not tapa.exists():
        url = alb.get("portada") or ""
        url = re.sub(r"/\d+x\d+(bb)?\.(jpg|png)$", "/1200x1200bb.jpg", url)      # Apple: la portada grande
        url = re.sub(r"(coverartarchive\.org/release/[^/]+/front)-\d+$", r"\1-1200", url)   # MusicBrainz: también
        if url:
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": NAV_UA}), timeout=20) as r:
                    tapa.write_bytes(r.read())
            except Exception:
                pass
    if not alb.get("es_playlist"):
        with candados_alb[cid]:          # si todavía se están buscando las canciones en YouTube, se espera a que acabe
            pass
    pistas = alb["canciones"]
    for k, (p_, job_id) in enumerate(zip(pistas, jobs)):
        if p_.get("id") is None:
            resolver_pista(alb, p_)
        n = p_.get("n") or k + 1
        nn, archivo = _nombre_pista(pistas, k)
        info = {"carpeta": str(carpeta), "archivo": archivo,
                "album": alb.get("titulo"), "artista": alb.get("artista"), "anio": alb.get("anio"),
                "genero": alb.get("genero"), "n": n, "total": len(pistas), "disco": p_.get("disco") or 1}
        if (carpeta / (info["archivo"] + ".mp3")).exists():
            trabajos[job_id].update(estado="listo", progreso=100)
            continue
        if alb.get("es_playlist") and p_.get("id"):     # playlist: cada canción con la foto de su propio disco
            propia = carpeta / ".portadas" / f"{nn}.jpg"
            if propia.exists() or _bajar_tapa(p_["id"], p_.get("miniatura"), propia, p_.get("titulo"), p_.get("artista")):
                info["tapa"] = str(propia)
        descargar(job_id, {**p_, "id": p_.get("id") or "", "formato": "mp3", "calidad": 320, "disco_info": info})
        _a_mp3_del_disco(carpeta, info, p_)
    if alb.get("es_playlist"):
        shutil.rmtree(carpeta / ".portadas", ignore_errors=True)


def _a_mp3_del_disco(carpeta, info, d):
    """SoundCloud baja en .m4a: dentro de un disco o playlist se pasa a MP3 320 con la portada y el número,
    para que todas las canciones queden iguales."""
    mp3 = carpeta / (info["archivo"] + ".mp3")
    m4a = carpeta / (info["archivo"] + ".m4a")
    if mp3.exists() or not m4a.exists():
        return
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(m4a), "-map", "0:a",
                        "-c:a", "libmp3lame", "-b:a", "320k", str(mp3)], capture_output=True)
    if r.returncode == 0 and mp3.exists() and mp3.stat().st_size > 0:
        m4a.unlink(missing_ok=True)
        _etiquetar_disco(mp3, d, info)
    else:
        mp3.unlink(missing_ok=True)


def _bajar_tapa(vid, mini, destino, titulo="", artista=""):
    """La foto de una canción: la portada oficial de su disco (Apple Music o Deezer) y, si no la hay,
    la de SoundCloud o la de YouTube recortada al centro. Grande y cuadrada. True si quedó guardada."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    mini = mini or ""
    oficial = _tapa_oficial(titulo, artista) if titulo else None
    if vid.startswith("sc:"):
        urls = [oficial, re.sub(r"-t\d+x\d+\.", "-t1080x1080.", mini), mini]
    else:
        urls = [oficial, f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg", f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", mini]
    bruta = destino.with_suffix(".orig")
    for u in urls:
        if not u:
            continue
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": NAV_UA}), timeout=20) as r:
                bruta.write_bytes(r.read())
            break
        except Exception:
            continue
    if not bruta.exists():
        return False
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(bruta), "-vf",
                        "crop='min(iw,ih)':'min(iw,ih)',scale=1200:1200", "-frames:v", "1", "-q:v", "2", str(destino)],
                       capture_output=True)
    if r.returncode != 0 or not destino.exists():
        bruta.replace(destino)
    else:
        bruta.unlink(missing_ok=True)
    return destino.exists()


# Discos que se están bajando, guardados en disco: si YOTENGO se reinicia (por un cambio o al cerrarlo),
# al abrir sigue con los que quedaron a medias. Lo ya bajado se salta, así que no se repite nada.
COLA_DISCOS = BASE / "descargas_discos.json"
_candado_cola = threading.Lock()
_discos_activos = set()


def _cola_discos(poner=None, quitar=None, alb=None):
    with _candado_cola:
        try:
            cola = json.loads(COLA_DISCOS.read_text(encoding="utf-8"))
        except Exception:
            cola = []
        if poner and not any(x.get("cid") == poner for x in cola):
            cuenta = getattr(_hilo, "cuenta", None)
            if cuenta and cuenta.startswith("identificando:"):
                cuenta = None                 # todavía no se sabía de quién era: al retomarlo va sin cuenta
            x = {"cid": poner, "cuenta": cuenta, "dir": getattr(_hilo, "dir", None) if cuenta else None}
            if alb and alb.get("es_playlist"):
                x["alb"] = alb                # la playlist se guarda tal cual estaba al pedir la descarga
            cola.append(x)
        if quitar:
            cola = [x for x in cola if x.get("cid") != quitar]
        if poner or quitar:
            tmp = COLA_DISCOS.with_suffix(".tmp")
            tmp.write_text(json.dumps(cola, ensure_ascii=False), encoding="utf-8")
            tmp.replace(COLA_DISCOS)
        return cola


def _encolar_disco(cid, alb=None):
    """Pone el disco (o la playlist, que llega en alb) en la cola de trabajos y arranca la bajada.
    Devuelve el disco, o None si no hay canciones."""
    if alb is not None:
        return _encolar(cid, alb) if alb.get("canciones") else None
    if cid not in cache_album:
        antes = (getattr(_hilo, "cuenta", None), getattr(_hilo, "dir", None), getattr(_hilo, "identificando", False))
        with app.test_client() as c:
            c.get(f"/api/album/{cid}")
        _hilo.cuenta, _hilo.dir, _hilo.identificando = antes      # la consulta interna borra la cuenta del hilo
    hit = cache_album.get(cid)
    if not hit or not hit[1].get("canciones"):
        return None
    return _encolar(cid, hit[1])


def _encolar(cid, alb):
    with _candado_cola:
        if cid in _discos_activos:            # ya se está bajando: no lo pongas dos veces
            return alb
        _discos_activos.add(cid)
    jobs = []
    for p_ in alb["canciones"]:
        job_id = uuid.uuid4().hex[:8]
        trabajos[job_id] = {"id": job_id, "video": p_.get("id") or "", "titulo": f'{p_.get("n") or ""} · {p_.get("titulo") or ""}',
                            "formato": "mp3", "estado": "en cola", "progreso": 0}
        jobs.append(job_id)
    _cola_discos(poner=cid, alb=alb)
    HiloConCuenta(target=bajar_disco, args=(cid, alb, jobs), daemon=True).start()
    return alb


def _seguir_discos():
    """Al abrir YOTENGO, retoma los discos que quedaron a medias, cada uno con la cuenta que lo pidió."""
    time.sleep(8)
    for x in _cola_discos():
        _hilo.cuenta, _hilo.dir = x.get("cuenta"), x.get("dir")
        try:
            if _encolar_disco(x["cid"], x.get("alb")) is None:
                _cola_discos(quitar=x["cid"])
        except Exception as e:
            print("No pude retomar el disco", x.get("cid"), e)
    _hilo.cuenta = _hilo.dir = None


def _bajar_sc(job, d, plantilla, gancho):
    """SoundCloud: si el artista dejó la descarga oficial, se baja el archivo original (WAV, AIFF o MP3
    tal cual lo subió; SoundCloud pide tu sesión iniciada en Chrome). Si no, el audio que suena en
    SoundCloud (AAC de 160 kbps) guardado en .m4a sin volver a comprimirlo, para no perder nada."""
    vid = d["id"]
    pista = _sc_pista(vid[3:]) or {}
    original = bool(pista.get("downloadable") and pista.get("has_downloads_left"))
    base = {"outtmpl": plantilla, "noplaylist": True, "progress_hooks": [gancho], "quiet": True, "no_warnings": True}
    intentos = []
    if original:
        intentos.append(({**base, **opciones_base(con_cuenta=True), "format": "download"}, "original"))
    intentos.append(({**base, "format": "bestaudio/best", "writethumbnail": True,
                      "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "m4a"},
                                         {"key": "FFmpegMetadata"}, {"key": "EmbedThumbnail"}]}, "soundcloud"))
    err = None
    for opts, cual in intentos:
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                y.download([url_web(vid)])
            job.update(estado="listo", progreso=100, formato="original" if cual == "original" else "m4a",
                       aviso="" if cual == "original" or not original else "sin_sesion_sc")
            with lock:
                if vid not in perfil["descargados"]:
                    perfil["descargados"].append(vid)
                guardar()
            registrar("descarga", id=vid, titulo=d.get("titulo"), canal=d.get("canal"))
            return
        except Exception as e:
            err = e
            job.update(estado="descargando", progreso=0)
    job.update(estado="error", error=str(err)[:200])


_sc_pistas = {}
_GATES = re.compile(r"hypeddit|toneden|droploud|fangate|gaterush|artistengine|theartistunion|pumpyoursound|"
                    r"bandcamp|mediafire|drive\.google|dropbox|payhip|wetransfer|zippyshare|edmdisc|gate", re.I)


def _sc_pista(tid):
    """Datos de la canción en SoundCloud: si trae descarga oficial y si el artista puso un enlace de descarga gratis."""
    hit = _sc_pistas.get(tid)
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    try:
        llave = json.loads((Path.home() / ".cache/yt-dlp/soundcloud/client_id.json").read_text())["data"]
        u = f"https://api-v2.soundcloud.com/tracks/{tid}?client_id={llave}"
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": NAV_UA}), timeout=10) as r:
            e = json.loads(r.read().decode("utf-8", "ignore"))
    except Exception:
        return None
    _sc_pistas[tid] = (time.time(), e)
    return e


def sc_descarga(ident):
    """Qué opciones de descarga tiene una canción de SoundCloud, para mostrarlas en el reproductor."""
    e = _sc_pista(ident[3:]) or {}
    r = {"original": bool(e.get("downloadable") and e.get("has_downloads_left")),
         "permalink": e.get("permalink_url") or ""}
    url, tit = e.get("purchase_url") or "", (e.get("purchase_title") or "").strip()
    gratis = re.search(r"free|gratis|descarga|download|\bdl\b", tit + " " + (e.get("title") or ""), re.I)
    if url.startswith(("http://", "https://")) and not re.search(r"youtube\.com|youtu\.be|spotify|apple\.com|beatport|itunes|amazon", url) and (_GATES.search(url) or gratis):
        r["gratis_url"] = url
        r["gratis_titulo"] = tit or "Free Download"
    return r


# ------------------------------------------------------------------ rutas
@app.get("/api/sc/descarga/<tid>")
def api_sc_descarga(tid):
    """Para Descarga Pro: si una canción de SoundCloud tiene descarga oficial o un enlace de regalo."""
    if not tid.isdigit():
        return jsonify({"error": "id"}), 400
    return jsonify(sc_descarga("sc:" + tid))


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/estado")
def api_estado():
    return jsonify({"config": perfil["config"], "likes": [l["id"] for l in perfil["likes"]],
                    "siguiendo": perfil["siguiendo"], "playlists": resumen_playlists(), "cuenta_activa": cuenta_de_hilo(), "identificando": getattr(_hilo, "identificando", False), "elegir_perfil": getattr(_hilo, "elegir", False), "vistos": resumen_vistos(), "recibidos_nuevos": sum(1 for r in perfil["recibidos"] if r.get("nuevo"))})


@app.get("/api/buscar")
def api_buscar():
    q = (request.args.get("q") or "").strip()
    if not q:
        return jsonify([])
    try:
        n = max(10, min(int(request.args.get("n") or 24), 150))
    except ValueError:
        n = 24
    if n <= 24:
        registrar("busqueda", q=q)
    try:
        return jsonify(buscar(q, n, cuenta=True))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


cache_fuentes = {}
PREF_VCODEC = {"vp09": 0, "vp9": 0, "avc1": 1, "av01": 2}


candados_info = defaultdict(threading.Lock)


def info_video(vid, nuevo=False):
    """Lee todos los formatos del video (con reintentos) y los guarda 20 min.
    Un candado por video evita consultas dobles (precarga + clic)."""
    with candados_info[vid]:
        nd = _no_disponible.get(vid)
        if nd and time.time() - nd[0] < 600:
            raise VideoIdo(nd[1])                          # ya se vio que no existe: no se vuelve a preguntar
        es = _estrenos_pend.get(vid)
        if es and time.time() - es < 600:
            raise Exception("is upcoming: estreno")        # estreno que todavía no empieza: no se reintenta
        hit = cache_fuentes.get(vid)
        if hit and time.time() - hit[0] < (15 if nuevo else _vigencia(hit[1], hit[0])):
            return hit[1]
        ultimo, avisos, sin_cuenta = None, _Avisos(), _Avisos()
        # Si YouTube bloqueó la cuenta hace poco, no se pierde tiempo: se va directo al respaldo
        for intento in range(0 if cuenta_bloqueada() else 4):
            try:
                opts = opciones_base(con_cuenta=True)
                opts.update({"noplaylist": True, "skip_download": True, "ignore_no_formats_error": True, "logger": avisos})
                with yt_dlp.YoutubeDL(opts) as y:
                    info = y.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
                if _tiene_media(info):
                    cache_fuentes[vid] = (time.time(), info)
                    return info
                # Estreno o en vivo programado: YouTube no da formatos hasta que empiece. Se avisa enseguida.
                if (info or {}).get("live_status") == "is_upcoming":
                    _estrenos_pend[vid] = time.time()
                    raise Exception("is upcoming: estreno")
                # YouTube respondió, pero a la cuenta no le dio ni audio ni video (solo miniaturas).
                # Puede ser la cuenta limitada... o que ESE video no está disponible. Se prueba sin cuenta:
                # si tampoco trae nada, es el video y NO se pasa toda la app al respaldo por su culpa.
                ultimo = Exception("la cuenta no recibe formatos")
                try:
                    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noplaylist": True,
                                           "skip_download": True, "ignore_no_formats_error": True, "logger": sin_cuenta}) as y:
                        libre = y.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
                except Exception as e:
                    libre, ultimo = None, e
                if _tiene_media(libre):
                    marcar_bloqueo()
                    libre["_respaldo"] = True
                    cache_fuentes[vid] = (time.time(), libre)
                    return libre
                if not es_bloqueo_err(str(ultimo)):
                    # sin cuenta a veces solo contesta "no soy un robot": entonces vale lo que le dijo a la cuenta
                    motivo = _motivo_ido(vid, sin_cuenta.lista + [str(ultimo)]) or _motivo_ido(vid, avisos.lista)
                    _no_disponible[vid] = (time.time(), motivo)
                    raise VideoIdo(motivo)
                marcar_bloqueo()
                break
            except VideoIdo:
                raise                                          # no está: repetir la pregunta solo demora
            except Exception as e:
                ultimo = e
                if es_estreno_err(str(e)):
                    break
                if es_bloqueo_err(str(e)) or "requested format is not available" in str(e).lower():
                    marcar_bloqueo()
                    break                                      # insistir con la cuenta empeora el bloqueo
            time.sleep(0.6 * (intento + 1))
        # Respaldo: si YouTube limitó la cuenta o pide "no soy un robot", se pide como celular y sin cuenta
        # (menos calidad, pero suena). Se guarda menos tiempo para volver a la calidad normal pronto.
        if cuenta_bloqueada() or (ultimo is not None and es_bloqueo_err(str(ultimo))):
            # primero sin cuenta y con los clientes normales (calidad completa); después, los de celular (360p)
            for cliente in (None, ["mweb"], ["android_vr"], ["web_embedded"]):
                try:
                    opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "skip_download": True,
                            "ignore_no_formats_error": True, "logger": avisos}
                    if cliente:
                        opts["extractor_args"] = {"youtube": {"player_client": cliente}}
                    with yt_dlp.YoutubeDL(opts) as y:
                        info = y.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
                    if _tiene_media(info):
                        if cliente is None:
                            cache_fuentes[vid] = (time.time(), info)       # calidad normal: se guarda como siempre
                            return info
                        info["_respaldo"] = True
                        cache_fuentes[vid] = (time.time(), info)          # vale 5 minutos (ver _vigencia)
                        return info
                except Exception as e:
                    ultimo = e
                if cliente is None:
                    dicho = avisos.lista + [str(ultimo or "")]      # los otros clientes contestan cosas que no son del video
            motivo = _motivo_ido(vid, dicho)
            if motivo:
                _no_disponible[vid] = (time.time(), motivo)
                raise VideoIdo(motivo)
        raise Exception(str(ultimo or "sin formatos")[:200])


class VideoIdo(Exception):
    """El video no se puede ver, ni con cuenta ni sin ella. "motivo" dice por qué, o viene vacío si no es seguro."""
    def __init__(self, motivo=""):
        super().__init__("video no disponible")
        self.motivo = motivo


class _Avisos:
    """Junta lo que YouTube contesta cuando no entrega el video."""
    def __init__(self):
        self.lista = []

    def debug(self, m):
        pass

    info = debug

    def warning(self, m):
        self.lista.append(str(m))

    error = warning


def _motivo_ido(vid, mensajes):
    """Por qué un video ya no se puede ver: "pais", "derechos", "privado" o "quitado".
    Vacío si pudo ser una falla pasajera: ahí sí vale la pena reintentar."""
    m = " ".join(mensajes).lower()
    if es_bloqueo_err(m) or es_estreno_err(m):
        return ""
    if "private video" in m or "video is private" in m:
        return "privado"
    if not re.search(r"video unavailable|has been removed|no longer available|in your country|copyright|claimed content", m):
        return ""
    # La página del video dice en qué países se deja ver. Si no son todos, es un bloqueo por país.
    try:
        pedido = urllib.request.Request(f"https://www.youtube.com/watch?v={vid}", headers={"User-Agent": NAV_UA, "Accept-Language": "en"})
        with urllib.request.urlopen(pedido, timeout=6) as r:
            paises = re.search(r'"availableCountries":\[([^\]]+)\]', r.read().decode("utf-8", "replace"))
        if paises and paises[1].count(",") < 240:
            return "pais"
    except Exception:
        pass
    if "in your country" in m:
        return "pais"
    return "derechos" if "copyright" in m or "claimed content" in m else "quitado"


def _vence_url(u):
    m = re.search(r"[?&]expire=(\d+)", u or "")
    return int(m.group(1)) if m else 0


def _vigencia(info, t):
    """Cuánto sirven los formatos guardados: hasta poco antes de que venzan los enlaces de YouTube
    (unas 6 h). Antes era 20 min y a mitad de película se pedían enlaces nuevos, que cortaban el video."""
    if info.get("_respaldo"):
        return 300                                  # respaldo sin cuenta: se vuelve pronto a la calidad normal
    vence = max((_vence_url(f.get("url")) for f in info.get("formats", [])[:40]), default=0)
    if not vence:
        return 1200
    return max(1200, min(5 * 3600, vence - t - 1800))


def _tiene_media(info):
    """¿Trae algún formato con audio o video? (si solo trae miniaturas/storyboards, no sirve)."""
    return any((f.get("acodec") not in (None, "none") or f.get("vcodec") not in (None, "none"))
               and (f.get("format_note") or "") != "storyboard" and f.get("url")
               for f in (info or {}).get("formats") or [])


_bloqueo = {"hasta": 0.0}
_estrenos_pend = {}          # estrenos que todavía no empiezan (se recuerdan 10 min)
_no_disponible = {}          # videos que YouTube no entrega ni con cuenta ni sin ella (se recuerdan 10 min)


def cuenta_bloqueada():
    return time.time() < _bloqueo["hasta"]


def marcar_bloqueo():
    """YouTube limitó la cuenta: durante 15 min se usa el respaldo sin cuenta y no se insiste."""
    if not cuenta_bloqueada():
        print("  [YOTENGO] YouTube limitó la cuenta: uso el respaldo por 15 minutos", flush=True)
    _bloqueo["hasta"] = time.time() + 900


def es_bloqueo_err(msg):
    m = (msg or "").lower()
    return any(x in m for x in ("rate-limited", "not a bot", "try again later", "page needs to be reloaded"))


def es_estreno_err(msg):
    """YouTube avisa así cuando el video es un estreno o un en vivo que todavía no empieza."""
    m = (msg or "").lower()
    return any(x in m for x in ("will begin", "premieres in", "premiere will", "this live event", "is upcoming"))


def elegir_fuentes(info, calidad, compat=False):
    fmts = [f for f in info.get("formats", []) if f.get("url") and f.get("protocol", "https").startswith("http")]
    solo_video = [f for f in fmts if f.get("vcodec") not in (None, "none") and f.get("acodec") in (None, "none") and f.get("height")]
    solo_audio = [f for f in fmts if f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none")]
    combinados = [f for f in fmts if f.get("acodec") not in (None, "none") and f.get("vcodec") not in (None, "none")]
    alturas = sorted({f["height"] for f in solo_video}, reverse=True)
    tope = 99999 if calidad in (None, "", "max") else int(calidad)
    if compat:  # modo compatible: H.264 + AAC hasta 1080p, lo reproduce cualquier navegador
        tope = min(tope, 1080)
        solo_video = [f for f in solo_video if (f.get("vcodec") or "").startswith("avc1")] or solo_video
        solo_audio = [f for f in solo_audio if (f.get("acodec") or "").startswith("mp4a")] or solo_audio
    candidatos = [f for f in solo_video if f["height"] <= tope] or solo_video

    # Audio: siempre la pista ORIGINAL (no doblajes automáticos) y sin compresión DRC
    if solo_audio:
        mejor_idioma = max((f.get("language_preference") or -1) for f in solo_audio)
        orig = [f for f in solo_audio if (f.get("language_preference") or -1) == mejor_idioma]
        sin_drc = [f for f in orig if "drc" not in (f.get("format_id") or "").lower()]
        solo_audio = sin_drc or orig

    def clave_v(f):
        cod = (f.get("vcodec") or "")[:4]
        return (f["height"], f.get("fps") or 0, -PREF_VCODEC.get(cod, 3), f.get("tbr") or 0)

    def clave_a(f):
        return (f.get("abr") or f.get("tbr") or 0, 1 if (f.get("acodec") or "").startswith("opus") else 0)

    v = max(candidatos, key=clave_v) if candidatos else None
    a = max(solo_audio, key=clave_a) if solo_audio else None
    if v and a:
        return {"video": v["url"], "audio": a["url"], "altura": v["height"], "fps": v.get("fps"),
                "vcodec": v.get("vcodec"), "abr": a.get("abr"), "alturas": alturas, "separado": True,
                "_cab": a.get("http_headers"), "_cab_v": v.get("http_headers")}
    c = max(combinados, key=lambda f: f.get("height") or 0) if combinados else None
    if c:
        return {"video": c["url"], "audio": None, "altura": c.get("height"), "alturas": alturas, "separado": False,
                "_cab": c.get("http_headers")}
    raise Exception("No hay formatos reproducibles")


@app.get("/api/fuentes/<vid>")
def api_fuentes(vid):
    """Enlaces directos de máxima calidad: video y audio por separado (como hace YouTube en HD/4K)."""
    try:
        info = info_video(vid, nuevo=bool(request.args.get("nuevo")))
        modo = request.args.get("modo")
        if es_vivo(info):
            return jsonify({"vivo": True, "hls": f"/api/vivo/{vid}.m3u8", "video": None, "audio": None,
                            "altura": None, "alturas": [], "separado": False})
        r = elegir_fuentes(info, request.args.get("calidad"), compat=bool(request.args.get("compat")))
        r.pop("_cab", None)
        if modo == "audio":
            r = {"video": r["audio"] or r["video"], "audio": None, "altura": None,
                 "alturas": r["alturas"], "separado": False, "abr": r.get("abr")}
        return jsonify(r)
    except Exception as e:
        motivo = getattr(e, "motivo", "")          # no está y no va a estar: la página pasa al siguiente sin reintentar
        return jsonify({"error": str(e)[:200], "estreno": es_estreno_err(str(e)), "no_esta": bool(motivo), "motivo": motivo}), 502


# ------------------------------------------------------------------ transmisiones EN VIVO (HLS)
def es_vivo(info):
    return bool(info.get("is_live")) or info.get("live_status") == "is_live"


def _lista_maestra(info):
    """La lista maestra de YouTube (todas las calidades, video y audio) que trae cada formato en vivo."""
    for f in info.get("formats", []):
        if (f.get("protocol") or "").startswith("m3u8") and f.get("manifest_url"):
            return f["manifest_url"], f.get("http_headers") or {}
    raise Exception("sin lista en vivo")


def _pedir(url, cab, timeout=20):
    cab = dict(cab or {})
    cab.setdefault("User-Agent", "Mozilla/5.0")
    cab.pop("Accept-Encoding", None)
    return urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=timeout)


_cab_vivo = {}


def _reescribir_lista(texto, vid):
    """Cada enlace de la lista pasa por la app: así el navegador y el celular siempre los reciben."""
    def por_app(u):
        return f"/api/hls/{vid}?u=" + base64.urlsafe_b64encode(u.encode()).decode()
    salida = []
    for linea in texto.splitlines():
        if linea.startswith("http"):
            linea = por_app(linea.strip())
        elif 'URI="http' in linea:
            linea = re.sub(r'URI="(http[^"]+)"', lambda m: f'URI="{por_app(m.group(1))}"', linea)
        salida.append(linea)
    return "\n".join(salida) + "\n"


def _mejor_primero(texto):
    """El reproductor empieza por la primera calidad de la lista: se ordenan de la mejor a la peor."""
    lineas = texto.splitlines()
    cabeza, variantes, i = [], [], 0
    while i < len(lineas):
        if lineas[i].startswith("#EXT-X-STREAM-INF") and i + 1 < len(lineas):
            m = re.search(r"BANDWIDTH=(\d+)", lineas[i])
            variantes.append((int(m.group(1)) if m else 0, lineas[i], lineas[i + 1]))
            i += 2
        else:
            cabeza.append(lineas[i])
            i += 1
    variantes.sort(key=lambda x: -x[0])
    return "\n".join(cabeza + [l for _, a, b in variantes for l in (a, b)])


def _host_youtube(u):
    h = urllib.parse.urlparse(u).hostname or ""
    return h.endswith(".googlevideo.com") or h.endswith(".youtube.com")


@app.get("/api/vivo/<vid>.m3u8")
def api_vivo(vid):
    for intento in range(2):
        try:
            info = info_video(vid, nuevo=intento > 0)
            url, cab = _lista_maestra(info)
            _cab_vivo[vid] = cab
            with _pedir(url, cab) as r:
                texto = r.read().decode("utf-8", "ignore")
            return Response(_reescribir_lista(_mejor_primero(texto), vid), mimetype="application/vnd.apple.mpegurl",
                            headers={"Cache-Control": "no-store"})
        except Exception as e:
            ultimo = e
    return jsonify({"error": str(ultimo)[:200]}), 502


@app.get("/api/hls/<vid>")
def api_hls(vid):
    try:
        u = base64.urlsafe_b64decode(request.args.get("u", "").encode()).decode()
    except Exception:
        return jsonify(error="enlace"), 400
    if not _host_youtube(u):
        return jsonify(error="enlace"), 400
    cab = _cab_vivo.get(vid) or {}
    try:
        origen = _pedir(u, cab)
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502
    tipo = origen.headers.get("Content-Type") or ""
    if "mpegurl" in tipo.lower() or "/api/manifest/" in u:
        with origen:
            texto = origen.read().decode("utf-8", "ignore")
        return Response(_reescribir_lista(texto, vid), mimetype="application/vnd.apple.mpegurl",
                        headers={"Cache-Control": "no-store"})

    def trozos():
        try:
            while True:
                b_ = origen.read(64 * 1024)
                if not b_:
                    break
                yield b_
        finally:
            origen.close()
    salida = {"Cache-Control": "no-store"}
    for k in ("Content-Type", "Content-Length"):
        if origen.headers.get(k):
            salida[k] = origen.headers[k]
    return Response(trozos(), status=200, headers=salida)


# ------------------------------------------------------------------ espectro (forma de onda) y vistas previas
ONDAS_DIR = BASE / "ondas"
ONDAS_DIR.mkdir(exist_ok=True)
_ondas_en_curso = set()
BARRAS = 600


def _calcular_onda(vid):
    """Baja el audio más liviano del video (con yt-dlp, como las descargas) y saca 600 picos (0-1) para el espectro."""
    import array
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="onda_"))
    try:
        archivo = _archivo_local(vid)
        info = {} if archivo else info_video(vid)
        if not archivo and (es_vivo(info) or info.get("live_status") in ("is_upcoming", "post_live")):
            raise ValueError("en_vivo")
        base = ({"quiet": True, "no_warnings": True, "extractor_args": {"youtube": {"player_client": ["mweb"]}}}
                if cuenta_bloqueada() else opciones_base(con_cuenta=True))
        opc = base | {
            "format": "worstaudio[acodec!=none]/worstaudio/bestaudio/worst",
            "outtmpl": str(tmp / "a.%(ext)s"), "noplaylist": True, "quiet": True, "no_warnings": True,
        }
        if not archivo:
            with yt_dlp.YoutubeDL(opc) as ydl:
                ydl.download([f"https://www.youtube.com/watch?v={vid}"])
            archivo = next((p for p in tmp.iterdir() if p.is_file()), None)
        if not archivo:
            raise ValueError("no se bajó el audio")
        # 3 bandas como Rekordbox: bajos (<200 Hz), medios (200 Hz–2,5 kHz) y agudos (>2,5 kHz).
        # ffmpeg separa cada banda y saca su "envolvente" (qué tan fuerte suena) 200 veces por segundo.
        env = "aeval='abs(val(0))',lowpass=f=12,aresample=200"
        fc = (f"[0:a]aformat=channel_layouts=mono,aresample=11025,asplit=3[x][y][z];"
              f"[x]lowpass=f=200,lowpass=f=200,{env}[b];"
              f"[y]highpass=f=200,lowpass=f=2500,{env}[m];"
              f"[z]highpass=f=2500,highpass=f=2500,{env}[a]")
        salidas = {k: tmp / f"{k}.raw" for k in "bma"}
        orden = ["ffmpeg", "-v", "error", "-i", str(archivo), "-filter_complex", fc]
        for k in "bma":
            orden += ["-map", f"[{k}]", "-f", "f32le", str(salidas[k])]
        proc = subprocess.run(orden, capture_output=True, timeout=900)
        bandas = {}
        for k in "bma":
            crudo = salidas[k].read_bytes() if salidas[k].exists() else b""
            a = array.array("f", crudo[: len(crudo) // 4 * 4])
            if len(a) < BARRAS:
                raise ValueError("audio muy corto: " + proc.stderr.decode(errors="ignore")[:150])
            paso = len(a) / BARRAS
            bandas[k] = [max(a[int(i * paso): max(int(i * paso) + 1, int((i + 1) * paso))]) for i in range(BARRAS)]
        # cada banda pesa distinto al oído: se ajustan para que se vean como en el software de DJ
        peso = {"b": 1.0, "m": 1.6, "a": 4.0}
        for k in "bma":
            bandas[k] = [x * peso[k] for x in bandas[k]]
        total = [bandas["b"][i] + bandas["m"][i] + bandas["a"][i] for i in range(BARRAS)]
        tope = sorted(total)[int(BARRAS * 0.99)] or 1
        res = {k: [round(min(1.0, x / tope), 3) for x in bandas[k]] for k in "bma"}
        (ONDAS_DIR / f"{vid}.3b.json").write_text(json.dumps(res))
        (ONDAS_DIR / f"{vid}.err").unlink(missing_ok=True)
    except Exception as e:
        (ONDAS_DIR / f"{vid}.err").write_text(str(e)[:300])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        _ondas_en_curso.discard(vid)


@app.get("/api/onda/<vid>")
def api_onda(vid):
    vid = vid.replace(":", "-")
    if not re.fullmatch(r"[\w-]{6,20}", vid):
        return jsonify(error="id"), 400
    hecho = ONDAS_DIR / f"{vid}.3b.json"
    if hecho.exists():
        return jsonify(bandas=json.loads(hecho.read_text()))
    err = ONDAS_DIR / f"{vid}.err"
    if err.exists() and time.time() - err.stat().st_mtime < 120:
        return jsonify(error="no_disponible")
    if vid not in _ondas_en_curso:
        _ondas_en_curso.add(vid)
        HiloConCuenta(target=_calcular_onda, args=(vid,), daemon=True).start()
    return jsonify(calculando=True)


@app.get("/api/vistaprevia/<vid>")
def api_vistaprevia(vid):
    """Las 'pantallitas' de YouTube (storyboard): hojas con muchos cuadritos del video, uno cada pocos segundos."""
    try:
        info = info_video(vid)
        sbs = [f for f in info.get("formats", []) if (f.get("format_note") == "storyboard" or str(f.get("format_id", "")).startswith("sb"))
               and f.get("fragments") and f.get("rows") and f.get("columns")]
        if not sbs:
            return jsonify(error="sin_vistaprevia")
        sb = max((f for f in sbs if (f.get("width") or 0) <= 200), key=lambda f: f.get("width") or 0, default=None) \
            or max(sbs, key=lambda f: f.get("width") or 0)
        hojas = [{"url": fr.get("url"), "dur": fr.get("duration")} for fr in sb["fragments"]]
        return jsonify(ancho=sb.get("width"), alto=sb.get("height"), filas=sb["rows"], columnas=sb["columns"],
                       hojas=hojas, duracion=info.get("duration"))
    except Exception as e:
        return jsonify(error=str(e)[:200]), 502


PEDAZO = 4 * 1024 * 1024        # YouTube entrega rápido en pedazos chicos; el navegador pide el siguiente solo


_fijos = {}     # (vid, tipo, calidad, compat) -> enlace que está sonando; así no cambia a mitad de película


def _itag(u):
    m = re.search(r"[?&]itag=(\d+)", u or "")
    return m.group(1) if m else None


def _fuente_fija(vid, tipo, calidad, compat, nuevo=False):
    k = (vid, tipo, calidad or "", compat)
    f = _fijos.get(k)
    if f and not nuevo and time.time() < f["vence"]:
        return f
    info = info_video(vid, nuevo=nuevo)
    r = elegir_fuentes(info, calidad, compat=compat)
    if tipo == "video":
        url, cab = r["video"], (r.get("_cab_v") if r.get("separado") else r.get("_cab"))
    else:
        url, cab = (r["audio"] or r["video"]), r.get("_cab")
    if f and _itag(url) != f["itag"]:
        # enlaces nuevos: se busca EL MISMO formato, si no los pedazos no calzan con lo que ya sonó
        mismo = next((x for x in info.get("formats", []) if x.get("url") and _itag(x["url"]) == f["itag"]), None)
        if mismo:
            url, cab = mismo["url"], mismo.get("http_headers") or cab
    vence = _vence_url(url) - 300 if _vence_url(url) else time.time() + 1200
    f = {"url": url, "cab": cab, "itag": _itag(url), "vence": vence, "t": time.time()}
    if len(_fijos) > 300:
        for x in [x for x, y in _fijos.items() if time.time() > y["vence"]]:
            _fijos.pop(x, None)
    _fijos[k] = f
    return f


def _abrir_origen(vid, tipo, calidad, compat, rango, nuevo=False):
    f = _fuente_fija(vid, tipo, calidad, compat, nuevo=nuevo)
    url, cab = f["url"], f["cab"]
    cab = dict(cab or {})
    cab.setdefault("User-Agent", "Mozilla/5.0")
    cab.pop("Accept-Encoding", None)
    cab["Range"] = rango
    return urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=20)


@app.get("/api/flujo/<vid>")
def api_flujo(vid):
    """El video o el audio pasan por la propia app: YouTube recibe el pedido con los datos correctos
    y Chrome lo reproduce siempre (además, el ecualizador lo necesita)."""
    tipo = "video" if request.args.get("tipo") == "video" else "audio"
    calidad, compat = request.args.get("calidad"), bool(request.args.get("compat"))
    m = re.match(r"bytes=(\d+)-(\d*)", request.headers.get("Range", "") or "")
    ini = int(m.group(1)) if m else 0
    fin = int(m.group(2)) if m and m.group(2) else ini + PEDAZO - 1
    fin = min(fin, ini + PEDAZO - 1)
    rango = f"bytes={ini}-{fin}"
    origen, err = None, None
    # YouTube rechaza (403) los enlaces recién hechos durante 2-4 s: se espera y se insiste con el mismo.
    # Solo si sigue rechazando se pide uno nuevo (y se vuelve a esperar a que despierte).
    for intento in range(8):
        try:
            origen = _abrir_origen(vid, tipo, calidad, compat, rango, nuevo=intento == 5)
            break
        except urllib.error.HTTPError as e:
            if e.code == 416:                       # pidió más allá del final
                return Response(status=416)
            err = e
        except Exception as e:
            err = e
        time.sleep((0.7, 1, 1.5, 2, 2.5, 1.5, 2, 3)[intento])
    if origen is None:
        print(f"  [YOTENGO] flujo {vid} {tipo} {rango}: {repr(err)[:200]}", flush=True)
        return jsonify({"error": "No llegó el archivo"}), 502

    # El motor de Safari (el de todos los navegadores del iPhone) pide la canción una sola vez y se queda con lo que
    # le llegue: con un solo pedazo la cortaba a los 4 minutos. A él se le entrega seguida, pedazo tras pedazo.
    nav, tam = request.headers.get("User-Agent", ""), re.search(r"/(\d+)$", origen.headers.get("Content-Range") or "")
    safari = "AppleWebKit" in nav and not re.search(r"Chrom|Android", nav)
    seguida = int(tam.group(1)) if safari and tam and not (m and m.group(2)) else 0

    def trozos():
        o, pos, desde = origen, ini, ini
        try:
            while True:
                b_ = o.read(64 * 1024)
                if b_:
                    pos += len(b_)
                    yield b_
                elif desde < pos < seguida:         # se acabó el pedazo, pero no la canción
                    o.close()
                    desde = pos
                    o = _abrir_origen(vid, tipo, calidad, compat, f"bytes={pos}-{min(pos + PEDAZO, seguida) - 1}")
                else:
                    break
        except Exception:
            pass
        finally:
            o.close()

    salida = {"Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    for k in ("Content-Type", "Content-Length", "Content-Range"):
        if origen.headers.get(k):
            salida[k] = origen.headers[k]
    if seguida:
        salida["Content-Length"], salida["Content-Range"] = str(seguida - ini), f"bytes {ini}-{seguida - 1}/{seguida}"
    estado = origen.status
    if estado == 200 and not salida.get("Content-Range") and salida.get("Content-Length"):
        total = int(salida["Content-Length"])
        estado = 206
        salida["Content-Range"] = f"bytes 0-{total - 1}/{total}"
    return Response(trozos(), status=estado, headers=salida)


# ------------------------------------------------------------------ álbumes (como Spotify)
import unicodedata
from concurrent.futures import ThreadPoolExecutor

PAIS_CATALOGO = "US"   # catálogo más amplio, incluye música latina


def itunes(ruta, **params):
    if not params.get("country"):
        params["country"] = PAIS_CATALOGO
    url = "https://itunes.apple.com/" + ruta + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode("utf-8", "ignore")).get("results", [])


def deezer(ruta, **params):
    """Catálogo de Deezer (abierto, sin cuenta): segunda fuente oficial de discos y sus canciones."""
    url = "https://api.deezer.com/" + ruta + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        d = json.loads(r.read().decode("utf-8", "ignore"))
    if isinstance(d, dict) and d.get("error"):
        raise ValueError(str(d["error"])[:120])
    return d


def _plano(x):
    x = unicodedata.normalize("NFKD", (x or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in x if not unicodedata.combining(c))).strip()


_TIPOS_MEZCLA = re.compile(r"^(original|extended|radio|club|album|vocal|instrumental|dub)?\s*(mix|edit|version)?$|^remaster", re.I)


def _partes_cancion(titulo, artista):
    """De 'WTHI039 - Artista & Otro - Tema (Remix X)' saca (artistas, tema, versión)."""
    t = re.sub(r"\[[^\]]*\]", "", (titulo or "").split(" | ")[0])
    t = re.sub(r"\((?:official|oficial|video|audio|visuali[sz]er|lyrics?|letra|hd|4k)[^)]*\)", "", t, flags=re.I)
    trozos = [x.strip() for x in t.split(" - ") if x.strip()]
    trozos = [x for x in trozos if not re.fullmatch(r"[A-Z]{2,6}\d{2,5}", x)]      # código del sello (WTHI039)
    if len(trozos) >= 2:
        arts, tema = " - ".join(trozos[:-1]), trozos[-1]
    else:
        arts, tema = artista or "", trozos[0] if trozos else ""
    version = " ".join(re.findall(r"\(([^)]*)\)", tema))
    tema = re.sub(r"\([^)]*\)", "", tema).strip()
    version = "" if _TIPOS_MEZCLA.match(version.strip()) else version
    return arts, tema, version


def _tapa_oficial(titulo, artista):
    """La portada del disco de la canción en Apple Music (o Deezer), en grande. None si no la encuentro segura."""
    arts, tema, version = _partes_cancion(titulo, artista)
    if not tema:
        return None
    pt, pv = _plano(tema), _plano(version)
    claves = {w for w in _plano(re.split(r"\s*(?:,|&| x | feat\.? | ft\.? | and )\s*", arts, flags=re.I)[0]).split() if len(w) > 2}
    def sirve(nombre, artista_):
        n = _plano(re.sub(r"\(feat[^)]*\)", "", nombre, flags=re.I))
        base = _plano(re.sub(r"\([^)]*\)|\[[^\]]*\]", "", nombre))
        if base != pt:
            return 0
        junto = _plano(artista_ + " " + nombre)
        if claves and not claves & set(junto.split()) and not any(c in junto.replace(" ", "") for c in claves):
            return 0                  # otro artista (también acepta nombres pegados, como «OscarDLeon»)
        if pv and not all(w in n.split() for w in pv.split()):
            return 0
        if not pv and "remix" in n.split():
            return 0
        return 2 if "extended" in n.split() else 1
    q = f"{arts} {tema} {version}".strip()
    try:
        cand = [(sirve(r.get("trackName", ""), r.get("artistName", "")), r.get("artworkUrl100"), r.get("releaseDate") or "9999")
                for r in itunes("search", term=q, entity="song", limit=25, media="music")]
        cand = [c for c in cand if c[0] and c[1]]
        if cand:               # la versión que mejor coincide y, entre iguales, el disco original (el más antiguo)
            return re.sub(r"/\d+x\d+(bb)?\.(jpg|png)$", "/1200x1200bb.jpg", min(cand, key=lambda c: (-c[0], c[2]))[1])
    except Exception:
        pass
    try:
        cand = [(sirve(r.get("title", ""), (r.get("artist") or {}).get("name", "")), (r.get("album") or {}).get("cover_xl"))
                for r in deezer("search", q=q).get("data", [])[:25]]
        cand = [c for c in cand if c[0] and c[1]]
        if cand:
            return max(cand, key=lambda c: c[0])[1]
    except Exception:
        pass
    return None


def ficha_deezer(a):
    tipo = {"album": "album", "ep": "ep", "single": "single"}.get(a.get("record_type") or "album", "album")
    return {"id": "dz-" + str(a.get("id")), "titulo": a.get("title") or "", "artista": (a.get("artist") or {}).get("name", ""),
            "anio": (a.get("release_date") or "")[:4], "portada": a.get("cover_xl") or a.get("cover_big") or a.get("cover_medium"),
            "pistas": a.get("nb_tracks") or 0, "genero": "", "explicito": bool(a.get("explicit_lyrics")), "pais": "",
            "tipo": tipo, "fecha": a.get("release_date") or ""}


def pistas_deezer(dz_id):
    d = deezer(f"album/{dz_id}/tracks", limit=300)
    return [{"n": t.get("track_position") or k + 1, "disco": t.get("disk_number") or 1, "titulo": t.get("title") or "",
             "artista": (t.get("artist") or {}).get("name", ""), "duracion": t.get("duration") or None, "video": None}
            for k, t in enumerate(d.get("data") or [])]


# ---- MusicBrainz: tercera fuente oficial, para los discos que no están ni en Apple ni en Deezer
# (ediciones de sellos chicos, world music, discos viejos). Trae la lista oficial de canciones con su
# duración, y la portada sale del Cover Art Archive. El audio se busca en YouTube igual que siempre.
_candado_mb = threading.Lock()
_ultimo_mb = [0.0]


def musicbrainz(ruta, **params):
    """MusicBrainz pide no más de una consulta por segundo; si está ocupado, se espera y se reintenta."""
    params["fmt"] = "json"
    url = "https://musicbrainz.org/ws/2/" + ruta + "?" + urllib.parse.urlencode(params)
    ultimo_error = None
    for intento in range(4):
        with _candado_mb:
            espera = _ultimo_mb[0] + 1.1 - time.time()
            if espera > 0:
                time.sleep(espera)
            _ultimo_mb[0] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "YOTENGO/1.0 (reproductor personal)", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as r:
                d = json.loads(r.read().decode("utf-8", "ignore"))
            if isinstance(d, dict) and d.get("error"):
                raise ValueError(str(d["error"])[:120])
            return d
        except Exception as e:                  # 503 / "busy": se reintenta con más calma
            ultimo_error = e
            time.sleep(1.5 * (intento + 1))
    raise ultimo_error


def _artista_mb(creditos):
    return "".join((c.get("name") or (c.get("artist") or {}).get("name", "")) + (c.get("joinphrase") or "")
                   for c in creditos or []).strip()


def _tapa_mb(mbid, tam=500):
    return f"https://coverartarchive.org/release/{mbid}/front-{tam}"


def albumes_musicbrainz(q):
    """Discos de MusicBrainz que coinciden con la búsqueda (todas o casi todas las palabras en el disco + artista)."""
    palabras = [w for w in normal(q).split() if len(w) > 1]
    if not palabras:
        return []
    texto = " ".join(palabras)
    d = musicbrainz("release/", query=f"release:({texto})^2 OR artist:({texto})", limit=40)
    out, vistos = [], set()
    for r in d.get("releases") or []:
        if not r.get("track-count") or (r.get("score") or 0) < 40:
            continue
        artista = _artista_mb(r.get("artist-credit"))
        junto = set(normal(f'{r.get("title")} {artista}').split())
        if sum(w in junto for w in palabras) < max(1, round(len(palabras) * 0.8)):
            continue
        clave = (normal(r.get("title")), normal(artista)[:20])
        if clave in vistos:                 # otras ediciones del mismo disco: basta con la primera
            continue
        vistos.add(clave)
        grupo = r.get("release-group") or {}
        tipo = {"Album": "album", "EP": "ep", "Single": "single"}.get(grupo.get("primary-type"), "album")
        out.append({"id": "mb-" + r["id"], "titulo": r.get("title") or "", "artista": artista,
                    "anio": (r.get("date") or "")[:4], "portada": _tapa_mb(r["id"]), "pistas": r.get("track-count") or 0,
                    "genero": "", "explicito": False, "pais": r.get("country") or "", "tipo": tipo,
                    "fecha": r.get("date") or "", "fuente": "musicbrainz"})
    return out[:20]


def album_musicbrainz(mbid):
    """El disco con su lista oficial de canciones (todas las caras/CDs, en orden)."""
    r = musicbrainz("release/" + mbid, inc="recordings artist-credits release-groups")
    artista = _artista_mb(r.get("artist-credit"))
    hay_tapa = (r.get("cover-art-archive") or {}).get("front")
    pistas = []
    for m in r.get("media") or []:
        for t in m.get("tracks") or []:
            pistas.append({"n": t.get("position") or len(pistas) + 1, "disco": m.get("position") or 1,
                           "titulo": t.get("title") or (t.get("recording") or {}).get("title") or "",
                           "artista": _artista_mb(t.get("artist-credit")) or artista,
                           "duracion": round((t.get("length") or (t.get("recording") or {}).get("length") or 0) / 1000) or None,
                           "video": None})
    grupo = r.get("release-group") or {}
    alb = {"id": "mb-" + mbid, "titulo": r.get("title") or "", "artista": artista,
           "anio": (r.get("date") or grupo.get("first-release-date") or "")[:4],
           "portada": _tapa_mb(mbid) if hay_tapa else None, "pistas": len(pistas), "genero": "", "explicito": False,
           "pais": r.get("country") or "", "tipo": {"EP": "ep", "Single": "single"}.get(grupo.get("primary-type"), "album"),
           "fecha": r.get("date") or "", "fuente": "musicbrainz"}
    return alb, pistas


def album_deezer(artista, titulo):
    """El mismo disco en Deezer (mismo nombre y mismo artista), o None."""
    for q in (f'artist:"{artista}" album:"{titulo}"', f"{artista} {titulo}"):
        try:
            res = deezer("search/album", q=q, limit=15).get("data") or []
        except Exception:
            continue
        for a in res:
            if sim(a.get("title"), titulo) >= 0.8 and sim((a.get("artist") or {}).get("name", ""), artista) >= 0.6:
                return a
    return None


def portada(url, tam=600):
    return re.sub(r"/\d+x\d+(bb)?\.(jpg|png)$", f"/{tam}x{tam}bb.jpg", url or "") or None


def ficha_album(r):
    return {"id": str(r.get("collectionId")), "titulo": r.get("collectionName") or "",
            "artista": r.get("artistName") or "", "anio": (r.get("releaseDate") or "")[:4],
            "portada": portada(r.get("artworkUrl100")), "pistas": r.get("trackCount") or 0,
            "genero": r.get("primaryGenreName") or "", "explicito": r.get("collectionExplicitness") == "explicit",
            "pais": r.get("_pais") or PAIS_CATALOGO}


def _ytm_albumes(q, n=20):
    """Discos de YouTube Music para una búsqueda, con la API de YouTube Music (la que usa su propia web).
    yt-dlp ya no trae el nombre de los discos en las búsquedas y no abre las páginas MPREb_; aquí sale todo:
    nombre, artista, año, portada y la lista OLAK5uy_ del disco (esa sí la abre yt-dlp)."""
    d = _ytm("search", {"query": q, "params": "EgWKAQIYAWoKEAkQBRAKEAMQBA%3D%3D"})      # filtro: solo álbumes
    out = []
    for r_ in _claves(d, "musicResponsiveListItemRenderer"):
        cols = [[x.get("text", "") for x in ((c.get("musicResponsiveListItemFlexColumnRenderer") or {}).get("text") or {}).get("runs") or []]
                for c in r_.get("flexColumns") or []]
        if not cols or not cols[0]:
            continue
        pl = re.search(r'"playlistId":\s*"(OLAK5uy_[A-Za-z0-9_-]+)"', json.dumps(r_))
        if not pl:
            continue
        partes = [x.strip() for x in "".join(cols[1] if len(cols) > 1 else []).split("•") if x.strip()]
        tipo = partes.pop(0) if partes else ""
        anio = partes.pop() if partes and re.fullmatch(r"\d{4}", partes[-1]) else ""
        fotos = [x for x in _claves(r_.get("thumbnail") or {}, "thumbnails")]
        fotos = [x for x in (fotos[0] if fotos else []) if x.get("url")]
        foto = max(fotos, key=lambda x: x.get("width") or 0)["url"] if fotos else None
        if foto:
            foto = re.sub(r"=w\d+-h\d+", "=w544-h544", foto)
        out.append({"titulo": "".join(cols[0]), "artista": ", ".join(partes), "anio": anio, "tipo_ytm": tipo,
                    "portada": foto, "url": "https://music.youtube.com/playlist?list=" + pl.group(1)})
        if len(out) >= n:
            break
    return out


def _ytm_fichas(q, n=10):
    """Canciones oficiales de YouTube Music con su ficha completa: artista, disco y duración, todo en UNA consulta.
    Así no hay que preguntarle a cada video de quién es (y si no contesta, no se cuela la copia de un desconocido)."""
    d = _ytm("search", {"query": q, "params": "EgWKAQIIAWoKEAkQBRAKEAMQBA%3D%3D"})      # filtro: solo canciones
    out = []
    for r_ in _claves(d, "musicResponsiveListItemRenderer"):
        cols = [[x.get("text", "") for x in ((c.get("musicResponsiveListItemFlexColumnRenderer") or {}).get("text") or {}).get("runs") or []]
                for c in r_.get("flexColumns") or []]
        vid = re.search(r'"videoId":\s*"([\w-]{11})"', json.dumps(r_))
        if len(cols) < 2 or not cols[0] or not vid:
            continue
        partes, dur = [[]], None                       # [artistas] • [disco] • [duración]
        for x in cols[1]:
            if x.strip() == "•":
                partes.append([])
            elif x.strip() not in ("", ",", "&", "y", "and", "e"):
                partes[-1].append(x.strip())
        if partes and partes[-1] and re.fullmatch(r"\d+(:\d\d)+", partes[-1][0]):
            dur = 0
            for x in partes.pop()[0].split(":"):
                dur = dur * 60 + int(x)
        if len(partes) < 2 or not dur:
            continue
        artistas = ", ".join(partes[-2])
        out.append({"id": vid.group(1), "titulo": "".join(cols[0]), "canal": artistas, "canal_url": None, "duracion": dur,
                    "vistas": None, "miniatura": f"https://i.ytimg.com/vi/{vid.group(1)}/hqdefault.jpg",
                    "artista": artistas, "album_yt": "".join(partes[-1]), "_ytm": True, "_ficha": True})
        if len(out) >= n:
            break
    return out


def albumes_youtube(q):
    """Plan B: álbumes que solo están en YouTube Music (música latina antigua, ediciones locales)."""
    out = []
    for e in _ytm_albumes(q, 20):
        out.append({"id": "yt-" + base64.urlsafe_b64encode(e["url"].encode()).decode().rstrip("="),
                    "titulo": e["titulo"], "artista": e["artista"], "anio": e["anio"], "portada": e["portada"],
                    "pistas": 0, "genero": "", "explicito": False, "fuente": "youtube"})
    return out


CATALOGOS = ("US", "PE")   # Estados Unidos (el más amplio) y Perú (más música peruana y latina)
RUIDO = re.compile(r"\b(full\s+album|album\s+completo|álbum\s+completo|disco\s+completo|full\s+ep|discograf[ií]a|"
                   r"discography|album|álbum|disco|completo|full|lyrics?|letra|audio|oficial|official|mix|hd)\b", re.I)


def limpiar(q):
    return " ".join(RUIDO.sub(" ", q).split()) or q


def tipo_coleccion(r):
    n = (r.get("collectionName") or "")
    if re.search(r"\s-\sSingle$", n) or (r.get("trackCount") or 0) <= 3:
        return "single"
    if re.search(r"\s-\sEP$", n) or (r.get("trackCount") or 0) <= 6:
        return "ep"
    return "album"


def similitud(a, b):
    return difflib.SequenceMatcher(None, normal(a), normal(b)).ratio()


def nombre_dentro(nombre, frase):
    """Todas las palabras del artista aparecen en la frase (tolerando un error de escritura)."""
    pf = normal(frase).split()
    pa = normal(nombre).split()
    return bool(pa) and all(any(difflib.SequenceMatcher(None, x, y).ratio() >= 0.8 for y in pf) for x in pa)


def buscar_artista(q, pais):
    """Encuentra al artista completo ('charlie xcx' → Charli XCX; 'bad bunny full album' → Bad Bunny),
    nunca por una sola palabra suelta."""
    palabras = q.split()
    # 1) la frase entera, con tolerancia a errores de escritura
    arts = itunes("search", term=q, entity="musicArtist", limit=5, country=pais)
    for ar in arts:
        if ar.get("artistId") and (similitud(ar.get("artistName", ""), q) >= 0.75 or nombre_dentro(ar.get("artistName", ""), q)):
            return ar
    # 2) frases más cortas, pero solo si el nombre COMPLETO del artista está en lo que escribiste
    for k in range(len(palabras) - 1, 0, -1):
        c = " ".join(palabras[:k])
        if len(c) < 3:
            continue
        for ar in itunes("search", term=c, entity="musicArtist", limit=5, country=pais):
            nombre = ar.get("artistName", "")
            if ar.get("artistId") and nombre_dentro(nombre, c) and len(normal(nombre).split()) == len(normal(c).split()):
                return ar
    return None


def discografia(q, pais):
    ar = buscar_artista(q, pais)
    if not ar:
        return []
    return [r for r in itunes("lookup", id=ar["artistId"], entity="album", limit=200, sort="recent", country=pais)
            if r.get("wrapperType") == "collection"]


@app.get("/api/albumes")
def api_albumes():
    q0 = (request.args.get("q") or "").strip()
    if not q0:
        return jsonify([])
    q = limpiar(q0)

    if request.args.get("fuente") == "yt":          # YouTube Music y MusicBrainz llegan después, por separado
        def de_yt():
            try:
                return [dict(a, tipo="album", fecha="") for a in con_cache(("alby2", q.lower()), lambda: albumes_youtube(q), ttl=6 * 3600)]
            except Exception:
                return []

        def de_mb():                  # los discos que no están ni en Apple ni en Deezer
            try:
                return con_cache(("albmb", q.lower()), lambda: albumes_musicbrainz(q), ttl=24 * 3600)
            except Exception as e:
                print("MusicBrainz:", e)
                return []

        with ThreadPoolExecutor(max_workers=2) as ex:
            f_yt, f_mb = ex.submit(de_yt), ex.submit(de_mb)
            extra = f_yt.result() + f_mb.result()
        return jsonify([dict(a, del_artista=False) for a in extra])

    def todo():
        tareas = [("disc", pais) for pais in CATALOGOS] + [("busq", pais) for pais in CATALOGOS] + [("dz", "")]

        def correr(t_):
            tipo, pais = t_
            try:
                if tipo == "disc":
                    return [dict(r, _pais=pais) for r in discografia(q, pais)]
                if tipo == "busq":
                    return [dict(r, _pais=pais) for r in itunes("search", term=q, entity="album", limit=60, media="music", country=pais)]
                if tipo == "dz":
                    return [{"_dz": a} for a in (deezer("search/album", q=q, limit=50).get("data") or [])]
                return [{"_yt": a} for a in albumes_youtube(q)]
            except Exception:
                return []

        with ThreadPoolExecutor(max_workers=4) as ex:
            return list(ex.map(correr, tareas))

    disc_us, disc_pe, bus_us, bus_pe, dz = con_cache(("alb6", q.lower()), todo, ttl=6 * 3600)
    yt = []
    vistos, out = set(), []

    def sumar(r, de_artista=False):
        if "_yt" in r:
            a = dict(r["_yt"], tipo="album", fecha="")
        elif "_dz" in r:
            a = ficha_deezer(r["_dz"])
        elif r.get("wrapperType") != "collection" or not r.get("collectionId"):
            return
        else:
            a = ficha_album(r)
            a["tipo"] = tipo_coleccion(r)
            a["fecha"] = r.get("releaseDate") or ""
            a["titulo"] = re.sub(r"\s-\s(Single|EP)$", "", a["titulo"])
        a["del_artista"] = de_artista
        clave = (normal(a["titulo"]), normal(a["artista"])[:20])
        if clave in vistos or not a["titulo"]:      # el mismo disco en otro catálogo o versión
            return
        vistos.add(clave)
        out.append(a)

    # 1) discografía del artista: álbumes (del más nuevo al más viejo), luego EP, luego sencillos
    disc = sorted(disc_us + disc_pe, key=lambda r: r.get("releaseDate") or "", reverse=True)
    orden = {"album": 0, "ep": 1, "single": 2}
    for r in sorted(disc, key=lambda r: orden[tipo_coleccion(r)]):
        sumar(r, True)
    # 2) otros discos que coinciden con la búsqueda  3) lo que solo está en YouTube Music
    for r in bus_us + bus_pe + dz + yt:          # Deezer suma los discos que Apple no tiene
        sumar(r)
    return jsonify(out[:150])


_LETRAS = str.maketrans({"ı": "i", "İ": "i", "ł": "l", "Ł": "l", "ø": "o", "Ø": "o", "æ": "ae", "Æ": "ae",
                         "œ": "oe", "Œ": "oe", "ß": "ss", "đ": "d", "Đ": "d", "þ": "th", "ð": "d", "ħ": "h"})


def normal(t):
    t = unicodedata.normalize("NFKD", (t or "").translate(_LETRAS).lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"\((?:[^)]*(?:remaster|version|versión|live|en vivo|mono|stereo|feat|ft\.)[^)]*)\)", " ", t)
    t = re.sub(r"\[[^\]]*\]", " ", t)
    t = re.sub(r"[^a-z0-9ñ ]+", " ", t)
    return " ".join(t.split())


def parecido(a, b):
    A, B = set(normal(a).split()), set(normal(b).split())
    if not A or not B:
        return 0
    return len(A & B) / min(len(A), len(B))


# ---- Emparejar cada canción del disco con SU audio (no uno parecido de otro disco)
VACIAS = {"la", "el", "los", "las", "lo", "de", "del", "y", "e", "a", "al", "en", "un", "una", "unos", "unas", "mi", "tu", "su",
          "que", "con", "por", "para", "the", "of", "and", "a", "an", "to", "in", "on", "my", "your", "o"}
VERSION_RE = re.compile(r"\b(en vivo|live|directo|cover|karaoke|remix|mix|instrumental|acustic[ao]|acoustic|sped up|slowed|"
                     r"version|versi[oó]n|tribut[eo]|homenaje|8d|reverb|edit|demo|ensayo|rehearsal)\b", re.I)


_ROMANOS = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10,
            "xi": 11, "xii": 12, "xiii": 13, "xiv": 14, "xv": 15, "xvi": 16, "xvii": 17, "xviii": 18, "xix": 19, "xx": 20}
_PARTE_RE = re.compile(r"\b(?:part|pt|parte|teil|partie|movement|mvt|mov|bölüm|bolum)\.?\s*(\d+|[ivx]+)\b", re.I)


def _parte(t):
    """'(Part I)', 'Pt. 1', 'Parte 1' → 1. Así Parte 1 y Parte 2 nunca se confunden."""
    m = _PARTE_RE.search((t or "").translate(_LETRAS))
    if not m:
        return None
    n = m.group(1).lower()
    return int(n) if n.isdigit() else _ROMANOS.get(n)


_PEGADO_RE = re.compile(r"\(([^\W\d_]{1,3})\)(?=[^\W\d_])|(?<=[^\W\d_])\(([^\W\d_]{1,2})\)")
_FEAT_RE = re.compile(r"\s*[\(\[]\s*(?:feat|ft|featuring|with|con)\b[^\)\]]*[\)\]]", re.I)


def _despega(t):
    """'(S)Hell' → 'SHell', 'Amor(es)' → 'Amores': esos paréntesis son letras de la palabra, no un aparte."""
    return _PEGADO_RE.sub(lambda m: m.group(1) or m.group(2), t or "")


def _palabras(t):
    t = _despega(t)
    t = _PARTE_RE.sub(" ", (t or "").translate(_LETRAS))     # el número de parte se compara aparte
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[\(\[][^)\]]*[\)\]]", " ", t)             # fuera lo que va entre paréntesis
    t = re.sub(r"[^a-z0-9ñ ]+", " ", t)
    return [w for w in t.split() if w]


def sim(a, b):
    """Qué tanto se parecen dos títulos (0 a 1), sin contar 'la', 'el', 'de'... ni lo que va entre paréntesis."""
    pa, pb = _parte(a), _parte(b)
    if pa is not None and pb is not None and pa != pb:
        return 0.0                                          # Parte 1 no es Parte 2
    A, B = _palabras(a), _palabras(b)
    if not A and not B and pa is not None and pa == pb:
        return 1.0                                          # 'Part I' y 'Pt. 1'
    if not A or not B:
        return 0.0
    if A == B:
        return 1.0
    a2, b2 = [w for w in A if w not in VACIAS] or A, [w for w in B if w not in VACIAS] or B
    sa, sb = set(a2), set(b2)
    igual = len(sa & sb)
    # Una letra mal escrita en la tienda ('Cieto' por 'Cielo') sigue siendo la misma palabra.
    resto_b = sb - sa
    for w in sa - sb:
        par = next((x for x in resto_b if len(w) >= 5 and len(x) >= 5
                    and difflib.SequenceMatcher(None, w, x).ratio() >= 0.8), None)
        if par:
            igual += 1
            resto_b.discard(par)
    return 2 * igual / (len(sa) + len(sb))


_REMASTER_RE = re.compile(r"\b(\d{4}\s+)?(digital(ly)?\s+)?remaster(ed|izad[oa])?(\s+\d{4})?(\s+versi[oó]n)?\b", re.I)


def _versiones(t):
    t = _REMASTER_RE.sub(" ", t or "")      # un remasterizado es la misma grabación, no otra versión
    v = {m.lower().replace("ó", "o") for m in VERSION_RE.findall(t)}
    v |= {"take " + n for n in re.findall(r"\btake\s*(\d+)", t or "", re.I)}   # Take 1 no es Take 2
    return v


def _quitar_artista(titulo, artista):
    """'Chabuca Granda - Landó' -> 'Landó'."""
    t = titulo or ""
    for sep in (" - ", " – ", " — ", " | ", ": "):
        if sep in t:
            izq, der = t.split(sep, 1)
            if sim(izq, artista) >= 0.6:
                return der
            if sim(der, artista) >= 0.6:
                return izq
    return t


def _con_prefijo(titulo, artista):
    """'Istanbul Oriental Ensemble Paşa Selim' (el artista pegado al título, sin guion) → 'pasa selim'.
    None si el título no empieza con el nombre del artista (de al menos dos palabras o 6 letras)."""
    pt, pa = normal(titulo).split(), normal(artista).split()
    if not pa or len(pt) <= len(pa) or (len(pa) < 2 and len(pa[0]) < 6):
        return None
    if all(difflib.SequenceMatcher(None, x, y).ratio() >= 0.8 for x, y in zip(pa, pt)):
        return " ".join(pt[len(pa):])
    return None


def _sin_disco(v_titulo, album):
    """'Sultan's Secret Door 4) Roman II (...)' → 'roman ii': fuera el nombre del disco y el número de pista."""
    pt = normal(re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", v_titulo or "")).split()     # sin '(Artista)' del final
    pa = normal(album).split()
    if not pa or len(pt) <= len(pa) or len(" ".join(pa)) < 5:
        return None
    if not all(difflib.SequenceMatcher(None, x, y).ratio() >= 0.8 for x, y in zip(pa, pt)):
        return None
    resto = pt[len(pa):]
    if resto and resto[0].isdigit() and len(resto[0]) <= 2:
        resto = resto[1:]
    return " ".join(resto) or None


def _sim_titulo(v_titulo, titulo, artista, guion=True, album=""):
    """Parecido del título de un video con la canción, probando también sin el artista pegado delante,
    con lo que va después del guion ('Otro Artista - Canción') y, en discos con el título traducido
    entre paréntesis ('Kapalı Çarşı (Grand Bazaar)'), con la traducción."""
    formas = [titulo]
    for dentro in re.findall(r"[\(\[]([^\)\]]+)[\)\]]", titulo or ""):
        if len(_palabras(dentro)) >= 2 and not VERSION_RE.search(dentro) and not _PARTE_RE.search(dentro) \
                and not re.search(r"\b(feat|ft|with|con|remaster\w*|mono|stereo|from|de la|del film\w*|soundtrack|bso|theme|tema de)\b", dentro, re.I):
            formas.append(dentro)
    if re.search(r" / | - ", titulo or ""):          # popurrí: 'Ke Jati Den Ma To Les - Ta Lefta / Indim Havuz Basina'
        primera = re.split(r" / | - ", titulo)[0]
        if len(_palabras(primera)) >= 2:
            formas.append(primera)
    def mejor(x):
        return max(sim(x, f) for f in formas) if x else 0.0
    s_ = mejor(_quitar_artista(v_titulo, artista))
    if s_ < 0.8:
        s_ = max(s_, mejor(_con_prefijo(v_titulo, artista)))
    if s_ < 0.8 and album:
        s_ = max(s_, mejor(_sin_disco(v_titulo, album)))
    if guion and s_ < 0.8 and " - " in (v_titulo or ""):
        s_ = max(s_, mejor(v_titulo.split(" - ", 1)[1]))
    return s_


def _es_del_artista(v, artista):
    canal = re.sub(r"\s*-\s*Topic$|VEVO$", "", v.get("canal") or "", flags=re.I)
    if sim(canal, artista) >= 0.6 or (" - " in (v.get("titulo") or "") and sim(v["titulo"].split(" - ")[0], artista) >= 0.6):
        return True
    if v.get("artista") and nombre_dentro(artista, v["artista"]):
        return True                                    # los datos de música del video dicen que es de él
    if _con_prefijo(v.get("titulo") or "", artista):
        return True                                    # 'Istanbul Oriental Ensemble Paşa Selim': como 'Artista - Canción'
    if (len(normal(artista).split()) >= 2 or len(normal(artista)) >= 6) and re.search(r"[\(\[]", v.get("titulo") or "") \
            and any(nombre_dentro(artista, x) for x in re.findall(r"[\(\[]([^\)\]]+)[\)\]]", v.get("titulo") or "")):
        return True                                    # 'Roman II (Burhan Öçal & Istanbul Oriental Ensemble)'
    # 'Orquesta Zaperoko La Resistencia Salsera del Callao' es el canal de Zaperoko; un canal de fans o de un DJ no.
    if re.search(r"\b(fans?|tribut\w*|cover\w*|karaoke|dj\w*|remix\w*|lyrics?|letra)\b", canal, re.I):
        return False
    return len(normal(artista)) >= 4 and nombre_dentro(artista, canal)


def _dur_ok(a, b, holgura=None):
    if not a or not b:
        return None
    return abs(a - b) <= (holgura if holgura is not None else max(6, 0.04 * max(a, b)))


def album_en_youtube(artista, titulo, pistas_apple=None):
    """Busca en YouTube Music EL disco (mismo nombre, mismo artista) y devuelve sus canciones en orden.
    Si hay lista de Apple, se queda con la edición que más canciones coincide."""
    try:
        encontrados = _ytm_albumes(f"{artista} {titulo}", 10)
    except Exception as e:
        print("YouTube Music (discos):", e)
        encontrados = []
    mejor, puntos_mejor = [], 0
    revisados = 0
    for e in encontrados:
        nombre = re.sub(r"^(Album|EP|Single)\s*-\s*", "", e.get("titulo") or "")
        url = e.get("url") or ""
        # A veces YouTube Music manda el disco SIN nombre en la búsqueda: se abre igual y se mira por dentro.
        if not url or (nombre and sim(nombre, titulo) < 0.8) or revisados >= 4:
            continue
        revisados += 1
        opts2 = opciones_base(con_cuenta=True)
        opts2.update({"skip_download": True, "extract_flat": "in_playlist"})
        try:
            with yt_dlp.YoutubeDL(opts2) as y:
                lista = y.extract_info(url, download=False)
        except Exception:
            continue
        pistas = normalizar(lista)
        if not pistas:
            continue
        if not nombre and sim(re.sub(r"^(Album|EP|Single)\s*-\s*", "", lista.get("title") or ""), titulo) < 0.8:
            continue                                   # abierto por dentro: es otro disco
        artistas = lista.get("artists") or [lista.get("uploader") or lista.get("channel") or ""]
        artistas = [x.get("name") if isinstance(x, dict) else x for x in artistas]
        sin_datos = not any(artistas) and not any(v.get("canal") for v in pistas)
        # La ficha del disco en YouTube Music dice de quién es, aunque el canal que lo sube tenga otro nombre
        # (los discos de Pedro Mo los sube 'PEDROMO ES KATARI' y por eso se descartaban enteros).
        ficha = e.get("artista") or ""
        del_artista = (nombre and ficha and (nombre_dentro(artista, ficha) or nombre_dentro(ficha, artista))) \
            or any(sim(re.sub(r"\s*-\s*Topic$", "", x or ""), artista) >= 0.6 for x in artistas if x) \
            or sum(1 for v in pistas if _es_del_artista(v, artista)) >= len(pistas) / 2
        if not pistas_apple:
            if del_artista:
                return pistas
            continue
        coinciden = sum(1 for p in pistas_apple if any(sim(p["titulo"], v["titulo"]) >= 0.8 for v in pistas))
        # YouTube no dijo de quién es: vale solo si las canciones coinciden en nombre Y en duración con el disco.
        mismas = sum(1 for p in pistas_apple if any(sim(p["titulo"], v["titulo"]) >= 0.8
                                                    and _dur_ok(p.get("duracion"), v.get("duracion"), holgura=3) for v in pistas))
        if not del_artista and not (sin_datos and mismas >= max(2, len(pistas_apple) * 0.6)):
            continue                                   # mismo nombre, pero de otro artista
        if coinciden > puntos_mejor:
            mejor, puntos_mejor = pistas, coinciden
    if pistas_apple and puntos_mejor < max(1, len(pistas_apple) * 0.4):
        return []                                      # ninguna edición se parece de verdad a la de Apple
    return mejor


def emparejar(pistas, yt):
    """Une cada canción del disco con la del disco en YouTube por TÍTULO (y duración). La posición solo cuenta
    como último recurso, y solo si además dura lo mismo."""
    pares = []
    for i, p in enumerate(pistas):
        for j, v in enumerate(yt):
            s_ = sim(p["titulo"], v["titulo"])
            if s_ < 0.75 or _versiones(p["titulo"]) != _versiones(v["titulo"]):
                continue
            d = _dur_ok(p.get("duracion"), v.get("duracion"), holgura=15)
            if d is False:
                continue
            pares.append((s_ + (0.3 if d else 0) - abs(i - j) * 0.01, i, j))
    usados_i, usados_j = set(), set()
    for _, i, j in sorted(pares, reverse=True):
        if i in usados_i or j in usados_j:
            continue
        usados_i.add(i); usados_j.add(j)
        if pistas[i].get("id") is None:
            pistas[i]["id"] = yt[j]["id"]
            pistas[i]["duracion"] = pistas[i].get("duracion") or yt[j].get("duracion")
    # Red de seguridad para nombres mal escritos en la tienda ('Debilildad', 'Cieto'...): la canción que
    # está en la MISMA posición del MISMO disco en YouTube y dura lo mismo (±3 s) es esa canción.
    # El MISMO disco y el MISMO nombre valen más que la duración: a veces la tienda tiene cruzados los tiempos
    # de dos canciones ('Rap Muy Supay': la 1 y la 2) y por eso se descartaba la grabación oficial.
    for i, p in enumerate(pistas):
        if i in usados_i or p.get("id") is not None or sum(sim(p["titulo"], x["titulo"]) >= 0.95 for x in pistas) != 1:
            continue
        iguales = [j for j, v in enumerate(yt) if sim(p["titulo"], v["titulo"]) >= 0.95]
        if len(iguales) == 1 and iguales[0] not in usados_j and _versiones(p["titulo"]) == _versiones(yt[iguales[0]]["titulo"]):
            j = iguales[0]
            usados_i.add(i); usados_j.add(j)
            p["id"], p["duracion"] = yt[j]["id"], yt[j].get("duracion") or p.get("duracion")
    misma_edicion = len(yt) == len(pistas)
    for i, p in enumerate(pistas):
        if i in usados_i or p.get("id") is not None:
            continue
        mejor = None
        for j, v in enumerate(yt):
            if j in usados_j or not _dur_ok(p.get("duracion"), v.get("duracion"), holgura=3):
                continue
            if (misma_edicion and j == i) or sim(p["titulo"], v["titulo"]) >= 0.5:
                if mejor is None or abs(j - i) < abs(mejor - i):
                    mejor = j
        if mejor is not None:
            usados_i.add(i); usados_j.add(mejor)
            p["id"] = yt[mejor]["id"]


def buscar_pista(artista, titulo, duracion, album="", motivos=None, amplia=False):
    """Busca UNA canción: tiene que ser el mismo título, del mismo artista, la misma versión y la misma duración.
    Si nada cumple, mejor no poner nada que poner otra canción."""
    cand, fallos = [], 0
    nota = (lambda *x: motivos.append(" | ".join(str(y) for y in x))) if motivos is not None else (lambda *x: None)
    sin_dato = []                     # candidatas con el mismo título que no contestaron de quién son
    try:
        for intento in range(3):                       # una falla pasajera no puede cambiar la canción elegida
            try:
                cand += _ytm_fichas(f"{artista} {titulo}")
                break
            except Exception:
                if intento == 2:
                    raise
                time.sleep(1 + 2 * intento)
        if album and not any(sim(v["album_yt"], album) >= 0.8 and _sim_titulo(v["titulo"], titulo, artista) >= 0.8 for v in cand):
            cand += _ytm_fichas(f"{artista} {titulo} {album}")
    except Exception as e:
        nota("error YT Music (fichas)", str(e)[:120])
    if not cand:
        try:
            q = urllib.parse.quote(f"{artista} {titulo}")
            cand += [dict(v, _ytm=True) for v in extraer(f"https://music.youtube.com/search?q={q}#songs", con_cuenta=True, n=8)]
        except Exception as e:
            fallos += 1
            nota("error YT Music", str(e)[:120])
    # Los '[feat. ...]' del título y del disco solo estorban al buscar: se prueba también sin ellos.
    solo = _FEAT_RE.sub("", titulo).strip() or titulo
    for consulta in dict.fromkeys((f"{artista} {titulo} {album}".strip(), f"{artista} {titulo}", f"{artista} {solo}")):
        try:
            r_ = buscar(consulta, 10, cuenta=True)
            if not r_:
                time.sleep(1.5)
                r_ = buscar(consulta, 10, cuenta=True)
                if not r_:
                    nota("búsqueda vacía", consulta)
            cand += r_
        except Exception as e:
            fallos += 1
            nota("error búsqueda", str(e)[:120])
    if amplia:
        # Segunda vuelta: más formas de buscar la misma canción (sin paréntesis, sin tildes, como video, como Topic).
        limpio = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", _despega(titulo)).strip() or titulo
        sin_t = unicodedata.normalize("NFKD", f"{artista} {limpio}").encode("ascii", "ignore").decode()
        extra = [f"{solo} {artista}", f"{limpio} {artista}", sin_t, f"{artista} - Topic {limpio}", f"{limpio} {album}".strip()]
        for dentro in re.findall(r"[\(\[]([^\)\]]+)[\)\]]", titulo)[:1]:   # el título traducido: 'Kapalı Çarşı (Grand Bazaar)'
            if len(_palabras(dentro)) >= 2 and not VERSION_RE.search(dentro) and not re.search(r"\b(feat|ft|remaster\w*)\b", dentro, re.I):
                extra.append(f"{artista} {dentro}")
        try:
            q = urllib.parse.quote(f"{artista} {limpio}")
            cand += [dict(v, _ytm=True) for v in extraer(f"https://music.youtube.com/search?q={q}#videos", con_cuenta=True, n=8)]
        except Exception as e:
            nota("error YT Music videos", str(e)[:120])
        for consulta in extra:
            try:
                cand += buscar(consulta, 10, cuenta=True)
            except Exception as e:
                nota("error búsqueda", str(e)[:120])
    if not cand and fallos:
        raise RuntimeError("la búsqueda falló")
    # La misma canción puede llegar dos veces (YouTube Music sin artista, y la búsqueda normal con su canal):
    # se juntan los datos de las dos antes de decidir.
    juntas = {}
    for v in cand:
        j = juntas.setdefault(v["id"], dict(v))
        for campo in ("canal", "duracion", "titulo", "artista", "album_yt", "_ficha"):
            if not j.get(campo) and v.get(campo):
                j[campo] = v[campo]
        j["_ytm"] = j.get("_ytm") or v.get("_ytm")
    cand = list(juntas.values())
    # Se le pregunta al propio video (de quién es, de qué disco, cuánto dura) a los que tienen el mismo título.
    # Así se elige la grabación de ESTE disco y no la misma canción de otro disco.
    previas = [v for v in cand if _sim_titulo(v["titulo"], titulo, artista, album=album) >= 0.8
               and not (_versiones(v["titulo"]) - _versiones(titulo))]
    previas.sort(key=lambda v: (not (v.get("canal") or "").endswith(" - Topic"), bool(v.get("canal"))))
    def preguntar(v):
        if v.get("_ficha"):
            return                                     # YouTube Music ya dijo de quién es, de qué disco y cuánto dura
        try:
            i = info_video(v["id"])
            v["canal"] = v.get("canal") or i.get("channel") or i.get("uploader") or ""
            v["artista"] = i.get("artist") or i.get("creator") or ""
            v["album_yt"] = i.get("album") or ""
            v["duracion"] = i.get("duration") or v.get("duracion")
            nota("preguntado al video", v["titulo"], v["canal"], v["artista"], v["album_yt"], v["duracion"])
        except Exception as e:
            sin_dato.append(v["id"])
            nota("no se pudo preguntar", v["titulo"], str(e)[:80])
    with ThreadPoolExecutor(max_workers=3) as ex:
        list(ex.map(preguntar, previas[:6]))
    mejor, puntos = None, 0
    respaldo, p_resp = None, 0
    copia, p_copia = None, 0          # la misma grabación subida por otra persona (dura exactamente igual)
    version, p_ver = None, 0          # la misma canción del mismo artista, en otra versión (en vivo...)
    ajena, p_aj = None, 0             # subida por un desconocido y con otra duración: puede ser en vivo u otra mezcla
    otro_nombre, p_otro = None, 0     # 'Otro Nombre - Canción' que dura exactamente igual
    for k, v in enumerate(cand):
        s_ = _sim_titulo(v["titulo"], titulo, artista, guion=False, album=album)
        if s_ < 0.8:
            # 'Otro Nombre - Canción' (p. ej. el disco a nombre del director del grupo): solo vale si dura
            # exactamente lo mismo, y solo si no hay ninguna grabación oficial del artista.
            s2 = _sim_titulo(v["titulo"], titulo, artista, album=album)
            if s2 >= 0.8 and not (_versiones(v["titulo"]) - _versiones(titulo)) \
                    and _dur_ok(duracion, v.get("duracion"), holgura=2) and s2 * 2 - k * 0.05 > p_otro:
                otro_nombre, p_otro = v, s2 * 2 - k * 0.05
            nota("otro título", v["titulo"], v.get("canal"), round(s_, 2))
            continue                                   # otro título
        topic = (v.get("canal") or "").endswith(" - Topic")
        del_artista = _es_del_artista(v, artista) or topic and sim(v["canal"], artista) >= 0.6
        if _versiones(v["titulo"]) - _versiones(titulo):
            nota("otra versión", v["titulo"], v.get("canal"))
            malas = _versiones(v["titulo"]) & {"cover", "karaoke", "8d", "reverb", "sped up", "slowed", "tributo", "tribute", "homenaje"}
            if del_artista and not malas and s_ * 2 - k * 0.05 > p_ver:
                version, p_ver = v, s_ * 2 - k * 0.05
            continue                                   # en vivo / cover / remix que el disco no es
        if not del_artista:
            nota("otro artista", v["titulo"], v.get("canal"))
            if _dur_ok(duracion, v.get("duracion"), holgura=2) and s_ * 2 - k * 0.05 > p_copia:
                copia, p_copia = v, s_ * 2 - k * 0.05
            continue                                   # otro artista
        oficial = topic or bool(v.get("artista"))
        mismo_disco = bool(album and v.get("album_yt") and sim(v["album_yt"], album) >= 0.8)
        d = _dur_ok(duracion, v.get("duracion"))
        if d is False and not mismo_disco:
            nota("dura distinto", v["titulo"], v.get("canal"), v.get("duracion"), "vs", duracion)
            if oficial:                                # la misma canción del mismo artista, en otra grabación
                pr = s_ * 2 + (1.5 if topic else 0) - abs((v.get("duracion") or 0) - (duracion or 0)) / 60
                if pr > p_resp:
                    respaldo, p_resp = v, pr
            continue
        if not oficial and not mismo_disco and not nombre_dentro(artista, v.get("canal") or "") and not _dur_ok(duracion, v.get("duracion"), holgura=2):
            nota("de un desconocido y no dura igual", v["titulo"], v.get("canal"), v.get("duracion"), "vs", duracion)
            if s_ * 2 - k * 0.05 > p_aj:
                ajena, p_aj = v, s_ * 2 - k * 0.05
            continue
        p = s_ * 2 + (1.5 if d else 0) + (1.5 if topic or v.get("_ficha") else 0) + (3 if mismo_disco else 0) \
            + (0.5 if v.get("_ytm") else 0) - min(k, 12) * 0.05      # lo de las búsquedas a fondo llega al final de la lista
        if _palabras(_quitar_artista(v["titulo"], artista)) == _palabras(titulo):
            p += 0.5                                   # el título exacto antes que uno parecido (o en otro idioma)
        if d and not mismo_disco:
            p -= abs(duracion - v["duracion"]) * 0.1   # y la que dura más parecido
        if d is None and not topic and not mismo_disco:
            p -= 1.5                                   # sin duración para comparar: solo si es audio oficial
        nota("candidata", v["titulo"], v.get("canal"), v.get("duracion"), v.get("album_yt"), round(p, 2))
        if p > puntos:
            mejor, puntos = v, p
    if puntos >= 2.5:
        if mejor.get("album_yt") and album and sim(mejor["album_yt"], album) >= 0.8:
            mejor["_mismo"] = True
        return mejor
    if sin_dato and not amplia and not respaldo:
        raise RuntimeError("una candidata no contestó")     # mejor volver a preguntar que poner otra canción
    if copia:
        nota("se usa la misma grabación subida por otra persona", copia["titulo"], copia.get("canal"), copia.get("duracion"))
        return copia
    if respaldo:
        nota("se usa otra grabación oficial", respaldo["titulo"], respaldo.get("canal"), respaldo.get("album_yt"))
        return dict(respaldo, _otra=True)
    if otro_nombre:
        nota("se usa la misma grabación a otro nombre", otro_nombre["titulo"], otro_nombre.get("canal"), otro_nombre.get("duracion"))
        return otro_nombre
    if version:
        nota("se usa otra versión del mismo artista", version["titulo"], version.get("canal"))
        return dict(version, _otra=True)
    if ajena:
        nota("solo hay una copia de un desconocido", ajena["titulo"], ajena.get("canal"), ajena.get("duracion"))
        return dict(ajena, _otra=True)
    return None


cache_album = {}


@app.get("/api/album/<cid>")
def api_album(cid):
    if request.args.get("rehacer"):
        cache_album.pop(cid, None)
    if cid in cache_album and time.time() - cache_album[cid][0] < 6 * 3600:
        return jsonify(cache_album[cid][1])
    if cid.startswith("dz-"):
        try:
            a = deezer("album/" + cid[3:])
            pistas = pistas_deezer(cid[3:])
        except Exception as e:
            return jsonify({"error": str(e)[:200]}), 502
        alb = ficha_deezer(a)
        alb["fuente"] = "deezer"
        for p_ in pistas:
            p_["id"] = None
            p_["miniatura"] = alb["portada"]
            p_["canal"] = p_["artista"] = p_["artista"] or alb["artista"]
        alb["canciones"] = pistas
        alb["duracion_total"] = sum(p_["duracion"] or 0 for p_ in pistas)
        alb["resolviendo"] = bool(pistas)
        cache_album[cid] = (time.time(), alb)
        if pistas:
            HiloConCuenta(target=resolver_album, args=(cid,), daemon=True).start()
        return jsonify(alb)
    if cid.startswith("mb-"):            # disco de MusicBrainz: lista oficial, y el audio se busca en YouTube
        try:
            alb, pistas = album_musicbrainz(cid[3:])
        except Exception as e:
            return jsonify({"error": str(e)[:200]}), 502
        for p_ in pistas:
            p_["id"] = None
            p_["miniatura"] = alb["portada"]
            p_["canal"] = p_["artista"] = p_["artista"] or alb["artista"]
        alb["canciones"] = pistas
        alb["duracion_total"] = sum(p_["duracion"] or 0 for p_ in pistas)
        alb["resolviendo"] = bool(pistas)
        cache_album[cid] = (time.time(), alb)
        if pistas:
            HiloConCuenta(target=resolver_album, args=(cid,), daemon=True).start()
        return jsonify(alb)
    if cid.startswith("yt-"):
        try:
            url = base64.urlsafe_b64decode(cid[3:] + "=" * (-len(cid[3:]) % 4)).decode()
            opts = opciones_base(con_cuenta=True)
            opts.update({"skip_download": True, "extract_flat": "in_playlist"})
            with yt_dlp.YoutubeDL(opts) as y:
                info = y.extract_info(url, download=False)
        except Exception as e:
            return jsonify({"error": str(e)[:200]}), 502
        vids = normalizar(info)
        artista = request.args.get("artista") or (info.get("artists") or [info.get("uploader") or info.get("channel") or ""])[0]
        if isinstance(artista, dict):
            artista = artista.get("name", "")
        artista = re.sub(r"\s*-\s*Topic$", "", artista or "")
        fotos = [x for x in (info.get("thumbnails") or []) if x.get("url")]
        foto = max(fotos, key=lambda x: (x.get("width") or 0))["url"] if fotos else (vids[0]["miniatura"] if vids else None)
        titulo = re.sub(r"^Album\s*-\s*", "", info.get("title") or "")
        lid = id_lista(url) or ""
        es_pl = bool(lid) and not lid.startswith("OLAK5uy_")      # playlist: cada canción es de su propio artista
        de = (lambda v: re.sub(r"\s*-\s*Topic$", "", v["canal"] or "") or artista) if es_pl else (lambda v: artista or v["canal"])
        alb = {"id": cid, "lista": lid if es_pl else "", "titulo": titulo, "artista": artista, "anio": str(info.get("release_year") or ""),
               "portada": foto, "genero": "", "explicito": False, "pistas": len(vids), "fuente": "youtube",
               "canciones": [{"n": k + 1, "disco": 1, "titulo": v["titulo"], "artista": de(v),
                              "canal": de(v), "id": v["id"], "duracion": v.get("duracion"),
                              "miniatura": v["miniatura"] if es_pl else foto or v["miniatura"]} for k, v in enumerate(vids)]}
        alb["duracion_total"] = sum(c["duracion"] or 0 for c in alb["canciones"])
        cache_album[cid] = (time.time(), alb)
        precalentar([c["id"] for c in alb["canciones"][:2]])
        return jsonify(alb)
    try:
        col, canciones = None, []
        pais0 = request.args.get("pais") or PAIS_CATALOGO
        for pais in dict.fromkeys((pais0,) + CATALOGOS):
            try:
                res = itunes("lookup", id=cid, entity="song", limit=200, country=pais)
            except Exception:
                continue
            col = col or next((r for r in res if r.get("wrapperType") == "collection"), None)
            canciones = [r for r in res if r.get("wrapperType") == "track" and r.get("kind") in ("song", None)]
            if canciones:
                break
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502
    if not col:
        return jsonify({"error": "Álbum no encontrado"}), 404
    alb = ficha_album(col)
    canciones.sort(key=lambda r: (r.get("discNumber") or 1, r.get("trackNumber") or 0))
    pistas = [{"n": r.get("trackNumber"), "disco": r.get("discNumber") or 1, "titulo": r.get("trackName") or "",
               "artista": r.get("artistName") or alb["artista"],
               "duracion": round((r.get("trackTimeMillis") or 0) / 1000) or None, "video": None} for r in canciones]

    if not pistas:
        # Apple no trae la lista: primero el catálogo de Deezer (fuente oficial)
        try:
            dz_a = album_deezer(alb["artista"], alb["titulo"])
            pistas = pistas_deezer(dz_a["id"]) if dz_a else []
        except Exception:
            pistas = []
    if not pistas:
        # tampoco Deezer: la lista del álbum completo en YouTube Music (verificado: mismo nombre y mismo artista)
        try:
            yt = album_en_youtube(alb["artista"], alb["titulo"])
        except Exception:
            yt = []
        pistas = [{"n": k + 1, "disco": 1, "titulo": re.sub(r"\s*\((?:Official|Audio|Lyric)[^)]*\)", "", v["titulo"]),
                   "artista": alb["artista"], "duracion": v.get("duracion"), "id": v["id"]} for k, v in enumerate(yt)]
        if not pistas:
            return jsonify(dict(alb, canciones=[], duracion_total=0, resolviendo=False))
    for p_ in pistas:
        p_.setdefault("id", None)
        p_["miniatura"] = alb["portada"]
        p_["canal"] = p_["artista"]
    alb["canciones"] = pistas
    alb["duracion_total"] = sum(p_["duracion"] or 0 for p_ in pistas)
    alb["resolviendo"] = any(not p_["id"] for p_ in pistas)
    cache_album[cid] = (time.time(), alb)
    if alb["resolviendo"]:
        HiloConCuenta(target=resolver_album, args=(cid,), daemon=True).start()
    else:
        precalentar([p_["id"] for p_ in pistas[:2]])
    return jsonify(alb)


candados_alb = defaultdict(threading.Lock)


def precalentar(ids):
    """Deja listo el audio de las primeras canciones para que el play sea inmediato."""
    def f(vid):
        try:
            info_video(vid)
        except Exception:
            pass
    for vid in ids:
        if vid:
            HiloConCuenta(target=f, args=(vid,), daemon=True).start()


def _dura(p_, v):
    """Lo que dura la canción: lo que dice la tienda, salvo que el audio de ese mismo disco diga otra cosa."""
    if v.get("_mismo") and v.get("duracion") and _dur_ok(p_.get("duracion"), v["duracion"]) is False:
        return v["duracion"]
    return p_.get("duracion") or v.get("duracion")


def resolver_pista(alb, p_):
    if p_.get("id"):
        return p_["id"]
    try:
        v = buscar_pista(p_["artista"], p_["titulo"], p_["duracion"], alb.get("titulo", ""))
    except Exception:
        return None                   # YouTube no respondió: queda pendiente y se vuelve a intentar
    if v:
        p_["id"] = v["id"]
        p_["duracion"] = _dura(p_, v)
        p_["de_disco"] = v.get("album_yt") or ""
        if v.get("_otra"):
            p_["otra_grabacion"] = v.get("album_yt") or True
    else:
        p_["id"] = ""                 # se intentó y no está en YouTube
    return p_["id"]


def _misma_edicion(alb):
    """Si el disco está en YouTube con otro nombre ('Fé' es 'Roberto Carlos (1978 Remasterizado)'), casi todas las
    canciones salen de ahí: las que cayeron en una recopilación se cambian por la de esa misma edición."""
    pistas = alb["canciones"]
    cuenta = defaultdict(int)
    for p_ in pistas:
        if p_.get("id") and p_.get("de_disco"):
            cuenta[p_["de_disco"]] += 1
    if not cuenta:
        return
    disco = max(cuenta, key=cuenta.get)
    if cuenta[disco] < max(3, len(pistas) * 0.4):
        return
    sueltas = [p_ for p_ in pistas if p_.get("id") and "de_disco" in p_ and p_["de_disco"] != disco
               and sim(p_["de_disco"], alb.get("titulo", "")) < 0.8]
    def cambiar(p_):
        try:
            v = buscar_pista(p_["artista"], p_["titulo"], p_["duracion"], disco)
        except Exception:
            return
        if v and v.get("_mismo") and _dur_ok(p_.get("duracion"), v.get("duracion")) is not False:
            p_["id"], p_["de_disco"] = v["id"], v["album_yt"]
            p_.pop("otra_grabacion", None)
    with ThreadPoolExecutor(max_workers=2) as ex:
        list(ex.map(cambiar, sueltas))


def resolver_album(cid):
    """Empareja en segundo plano cada canción del álbum con SU audio en YouTube."""
    with candados_alb[cid]:
        alb = cache_album[cid][1]
        pistas = alb["canciones"]
        try:
            yt = album_en_youtube(alb["artista"], alb["titulo"], pistas)
        except Exception:
            yt = []
        if yt:
            emparejar(pistas, yt)
        precalentar([p_["id"] for p_ in pistas[:2] if p_["id"]])
        faltan = [p_ for p_ in pistas if p_["id"] is None]
        if faltan:
            with ThreadPoolExecutor(max_workers=3) as ex:
                list(ex.map(lambda x: resolver_pista(alb, x), faltan))
        # Ninguna canción se da por perdida a la primera: las que faltan se buscan otra vez, más a fondo.
        for vuelta in range(2):
            faltan = [p_ for p_ in pistas if not p_["id"]]
            if not faltan:
                break
            time.sleep(2 + 3 * vuelta)
            def otra_vez(x):
                try:
                    v = buscar_pista(x["artista"], x["titulo"], x["duracion"], alb.get("titulo", ""), amplia=True)
                except Exception:
                    return
                if v:
                    x["id"] = v["id"]
                    x["duracion"] = _dura(x, v)
                    x["de_disco"] = v.get("album_yt") or ""
                    if v.get("_otra"):
                        x["otra_grabacion"] = v.get("album_yt") or True
                elif x["id"] is None:
                    x["id"] = ""
            with ThreadPoolExecutor(max_workers=2) as ex:
                list(ex.map(otra_vez, faltan))
        try:
            _misma_edicion(alb)
        except Exception as e:
            print("Misma edición:", str(e)[:120])
        for p_ in pistas:
            if p_["id"] is None:
                p_["id"] = ""
        alb["resolviendo"] = False


AUDIT = {"estado": "nada", "res": []}


def _auditar(artistas, por, previos=None):
    """Revisa disco por disco (en el propio servidor, sin depender de una pestaña abierta).
    Si YOTENGO se cierra a medias, al abrirlo otra vez sigue donde se quedó."""
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "auditoria.json")
    AUDIT.update(estado="buscando discos", res=list(previos or []), artistas=artistas, por=por)
    hechos = {r.get("id") for r in AUDIT["res"] if not r.get("error")}
    c = app.test_client()
    albs = []
    for ar in artistas:
        try:
            l = c.get("/api/albumes?q=" + urllib.parse.quote(ar)).get_json() or []
            l = l.get("albumes", l) if isinstance(l, dict) else l
            albs += [x for x in l if sim(x.get("artista"), ar) >= 0.5 or nombre_dentro(ar, x.get("artista") or "")][:por]
        except Exception:
            pass
    AUDIT["total"] = len(albs)
    AUDIT["res"] = [r for r in AUDIT["res"] if not r.get("error")]
    albs = [x for x in albs if x.get("id") not in hechos]

    def uno(a):
        if os.path.exists(os.path.join(os.path.dirname(ruta), "auditoria.pausa")):
            return {"album": a.get("titulo"), "id": a["id"], "error": "pausada"}
        time.sleep(8)                                 # despacio: YouTube limita la cuenta si se le pregunta demasiado
        try:
            d = c.get(f"/api/album/{a['id']}?rehacer=1").get_json()
            for _ in range(300):
                if not d.get("resolviendo"):
                    break
                time.sleep(3)
                d = c.get(f"/api/album/{a['id']}").get_json()
        except Exception as e:
            return {"album": a.get("titulo"), "id": a["id"], "error": str(e)[:100]}
        r = {"album": d.get("titulo"), "artista": d.get("artista"), "id": a["id"],
             "total": len(d.get("canciones") or []), "bien": 0, "mal": [], "sin": [], "otra": []}
        for p_ in d.get("canciones") or []:
            if not p_.get("id"):
                r["sin"].append(p_["titulo"])
                continue
            i = {}
            for intento in range(3):                       # YouTube a veces no contesta con tantas consultas seguidas
                try:
                    i = info_video(p_["id"], nuevo=intento > 0)
                except Exception:
                    i = {}
                if i.get("title"):
                    break
                time.sleep(4 * (intento + 1))
            if not i.get("title"):
                r.setdefault("sin_verificar", []).append(f'{p_["titulo"]} | {p_["id"]}')
                continue
            tit = i.get("track") or i.get("title") or ""
            quien = " ".join([i.get("artist") or "", i.get("channel") or "", i.get("title") or ""])
            ok_t = max(sim(p_["titulo"], tit), sim(p_["titulo"], _quitar_artista(i.get("title") or "", d.get("artista") or ""))) >= 0.75 \
                or normal(p_["titulo"]) == normal(tit)
            ok_a = nombre_dentro(d.get("artista") or "", quien) or any(
                nombre_dentro(x.strip(), quien) for x in re.split(r",|&| y | feat\.? ", d.get("artista") or "") if len(x.strip()) > 2)
            if ok_t and ok_a:
                r["bien"] += 1
                if p_.get("otra_grabacion"):
                    r["otra"].append(p_["titulo"])
            else:
                r["mal"].append(f'{p_["titulo"]} => {tit} | {i.get("channel")} | {p_["id"]}')
        return r

    AUDIT["estado"] = "revisando"
    with ThreadPoolExecutor(max_workers=2) as ex:
        for r in ex.map(uno, albs):
            AUDIT["res"].append(r)
            try:
                with open(ruta, "w", encoding="utf-8") as f:
                    json.dump(AUDIT, f, ensure_ascii=False, indent=1)
            except Exception:
                pass
    AUDIT["estado"] = "FIN"
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(AUDIT, f, ensure_ascii=False, indent=1)


def _seguir_auditoria():
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "auditoria.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return
    if os.path.exists(os.path.join(os.path.dirname(ruta), "auditoria.pausa")):
        return                                        # pausada a propósito (para no saturar a YouTube)
    if d.get("estado") != "FIN" and d.get("artistas"):
        time.sleep(20)
        _auditar(d["artistas"], int(d.get("por") or 6), d.get("res"))


@app.post("/api/auditoria")
def api_auditoria():
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify(error="solo local"), 403
    if AUDIT.get("estado") in ("buscando discos", "revisando"):
        return jsonify(AUDIT)
    j = request.get_json(silent=True) or {}
    threading.Thread(target=_auditar, args=(j.get("artistas") or [], int(j.get("por") or 6)), daemon=True).start()
    return jsonify(ok=True)


@app.get("/api/auditoria")
def api_auditoria_ver():
    return jsonify(estado=AUDIT.get("estado"), total=AUDIT.get("total"), hechos=len(AUDIT.get("res") or []))


@app.post("/api/reiniciar")
def api_reiniciar():
    """Reinicia el motor (para tomar una versión nueva de server.py). Solo desde esta misma Mac."""
    if (request.host or "").split(":")[0] not in ("127.0.0.1", "localhost"):
        return jsonify(error="solo_local"), 403

    def otra_vez():
        time.sleep(0.8)
        os.execv(sys.executable, [sys.executable] + sys.argv)
    threading.Thread(target=otra_vez, daemon=True).start()
    return jsonify(ok=True)


@app.get("/api/diag/pista")
def api_diag_pista():
    """Para revisar: por qué se eligió (o no) un audio para una canción."""
    a, t = request.args.get("artista", ""), request.args.get("titulo", "")
    d, al = request.args.get("dur", type=float), request.args.get("album", "")
    motivos = []
    try:
        v = buscar_pista(a, t, d, al, motivos, amplia=bool(request.args.get("amplia")))
    except Exception as e:
        return jsonify(elegido=None, error=str(e)[:200], motivos=motivos)
    return jsonify(elegido=v, motivos=motivos)


@app.get("/api/album/<cid>/pista/<int:k>")
def api_album_pista(cid, k):
    """La canción que quieres escuchar se prepara primero, aunque el resto siga en proceso."""
    hit = cache_album.get(cid)
    if not hit or not (0 <= k < len(hit[1]["canciones"])):
        return jsonify({"error": "no"}), 404
    p_ = hit[1]["canciones"][k]
    vid = p_["id"] if p_["id"] is not None else resolver_pista(hit[1], p_)
    if vid:
        precalentar([vid])
    return jsonify({"id": vid or None, "duracion": p_.get("duracion")})


# ------------------------------------------------------------------ letra de las canciones
cache_letra = {}
BASURA_TITULO = re.compile(r"\s*[\(\[][^)\]]*(official|oficial|video|audio|lyric|letra|visualizer|remaster|hd|4k|live|en vivo|mv)[^)\]]*[\)\]]", re.I)


def adivinar_cancion(titulo, canal):
    """De 'Artista - Canción (Video Oficial)' saca artista y canción."""
    t = BASURA_TITULO.sub("", titulo or "")
    t = re.sub(r"\s*\|.*$", "", t)
    t = re.sub(r"\s+(ft\.?|feat\.?)\s.*$", "", t, flags=re.I).strip(" -–—")
    canal = re.sub(r"\s*-\s*Topic$|VEVO$|\s*Official$", "", canal or "", flags=re.I).strip()
    m = re.match(r"^(.+?)\s+[-–—]\s+(.+)$", t)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return canal, t


def lrclib(ruta, **params):
    url = "https://lrclib.net/api/" + ruta + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "YOTENGO (uso personal)"})
    for espera in (1.2, 2.5, 4, None):
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                return json.loads(r.read().decode("utf-8", "ignore"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code != 429 or espera is None:
                raise
            time.sleep(espera)                         # 'demasiadas preguntas seguidas': se espera y se repite


def _al_reves(titulo):
    """Muchos videos se llaman 'Canción - Artista'. El otro orden posible: (artista, canción), o None."""
    t = re.sub(r"\s*\|.*$", "", BASURA_TITULO.sub("", titulo or ""))
    p = [re.sub(r"\s*[\(\[][^)\]]*[\)\]]?", "", x).strip(" -–—") for x in re.split(r"\s+[-–—]\s+", t)]
    if len(p) < 2 or not p[0] or not p[1]:
        return None
    return re.split(r",|&|\s+(?:x|ft\.?|feat\.?)\s+", p[1], flags=re.I)[0].strip(), re.sub(r"^\d{1,2}\s*[.)]\s*", "", p[0])


_SOBRA_TIT = re.compile(r"\b(official|oficial|music|musica|video|videoclip|clip|clipe|audio|lyrics?|letras?|hd|hq|4k|full|feat|ft|prod|"
                        r"subtitulad[oa]|traducid[oa]|visuali[sz]er|remaster\w*|19\d\d|20\d\d)\b")


def _cuadra(c, titulo, canal):
    """0 a 3: el título del video trae el nombre de la canción Y el del artista, en el orden que sea (o el artista es el canal)."""
    tit = [w for w in _SOBRA_TIT.sub(" ", " ".join(_palabras(titulo))).split()]
    can, art = _palabras(c.get("trackName", "")), [w for w in _palabras(c.get("artistName", "")) if w not in VACIAS]
    if not tit or not can or not art or not set(can) <= set(tit):
        return 0
    en = sum(w in tit or w in _palabras(canal) for w in art) / len(art)
    peso = [w for w in tit if w not in VACIAS] or tit
    cubre = sum(w in can or w in art for w in peso) / len(peso)
    return .8 + 1.2 * cubre + en if en >= .5 and cubre >= .7 else 0


def lineas_lrc(texto):
    out = []
    for linea in (texto or "").splitlines():
        marcas = re.findall(r"\[(\d+):(\d+(?:\.\d+)?)\]", linea)
        letra = re.sub(r"\[[^\]]*\]", "", linea).strip()
        for mm, ss in marcas:
            out.append({"t": int(mm) * 60 + float(ss), "texto": letra})
    return sorted(out, key=lambda x: x["t"])


_YTM_CTX = {"client": {"clientName": "WEB_REMIX", "clientVersion": "1.20241127.01.00", "hl": "es"}}


def _ytm(ep, cuerpo):
    req = urllib.request.Request(f"https://music.youtube.com/youtubei/v1/{ep}?prettyPrint=false",
                                 data=json.dumps({"context": _YTM_CTX, **cuerpo}).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": NAV_UA,
                                          "Origin": "https://music.youtube.com"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def _claves(o, k):
    if isinstance(o, dict):
        if k in o:
            yield o[k]
        for v in o.values():
            yield from _claves(v, k)
    elif isinstance(o, list):
        for v in o:
            yield from _claves(v, k)


def letra_ytmusic(vid):
    """La letra que muestra YouTube Music para ese audio (sin cuenta: no gasta el límite de tu cuenta)."""
    if not re.fullmatch(r"[\w-]{11}", vid or ""):
        return None
    bid = None
    for t in _claves(_ytm("next", {"videoId": vid}), "tabRenderer"):
        e = ((t.get("endpoint") or {}).get("browseEndpoint") or {}).get("browseId") or ""
        if e.startswith("MPLY"):
            bid = e
    if not bid:
        return None
    b = _ytm("browse", {"browseId": bid})
    for sec in _claves(b, "musicDescriptionShelfRenderer"):
        txt = "".join(x.get("text", "") for x in (sec.get("description") or {}).get("runs", []))
        if txt.strip():
            pie = "".join(x.get("text", "") for x in (sec.get("footer") or {}).get("runs", []))
            return {"plana": txt.replace("\r\n", "\n").strip(), "pie": pie.strip()}
    return None


_RUIDO_TIT = re.compile(r"\s*[\(\[][^)\]]*\b(feat|ft|with|con|remaster\w*|live|en vivo|version|versi[oó]n|mix|edit|"
                        r"official|oficial|audio|video|lyric\w*|letra|visualizer|mono|stereo|bonus)\b[^)\]]*[\)\]]", re.I)


def _variantes(cancion, extras=()):
    """El mismo nombre escrito de varias formas: tal cual, sin 'feat.'/'Remastered', sin nada entre paréntesis."""
    out = []
    for c in (cancion, *extras):
        if not c:
            continue
        for v in (c, _RUIDO_TIT.sub("", c), re.sub(r"\s*[\(\[][^)\]]*[\)\]]", "", c), re.sub(r"\s+-\s+.*$", "", c)):
            v = re.sub(r"\s+(ft\.?|feat\.?)\s.*$", "", v, flags=re.I).strip(" -–—")
            if v and v not in out:
                out.append(v)
    return out


_candado_oido = threading.Lock()


_oidos = {}


def _oir(vid):
    """La Mac escucha 2 o 3 pedazos de la canción y devuelve las palabras que entendió (None si no se puede)."""
    if vid in _oidos:
        return _oidos[vid]
    if not re.fullmatch(r"[\w-]{11}", vid or ""):
        return None
    try:
        import mlx_whisper
    except ImportError:
        return None
    with _candado_oido:
        if vid in _oidos:
            return _oidos[vid]
        try:
            tmp = GENERADOS / (re.sub(r"[^\w.-]", "_", vid)[:150] + ".audio")   # el mismo que usa la letra de la Mac
            if not tmp.exists() or tmp.stat().st_size < 1000:
                parcial = tmp.with_suffix(".parcial")
                _bajar_audio_youtube(vid, parcial)
                parcial.rename(tmp)
            audio = _audio_16k(tmp)
        except Exception:
            return None
        if len(audio) < 16000 * 20:
            return None
        oidas = []                                      # frases que entendió, como listas de palabras
        for desde in (0.25, 0.55, 0.1):
            a0 = int(len(audio) * desde)
            trozo = audio[a0: a0 + 16000 * 45].astype("float32") / 32768
            try:
                r = mlx_whisper.transcribe(trozo, path_or_hf_repo=MODELO_WHISPER, condition_on_previous_text=False)
            except Exception:
                return None
            for sgm in r.get("segments", []):
                txt = (sgm.get("text") or "").strip()
                if txt and not _invento(sgm, txt):
                    oidas.append(_palabras(txt))
            if sum(len(x) for x in oidas) >= 40:
                break
        _oidos[vid] = oidas if sum(len(x) for x in oidas) >= 12 else None
        return _oidos[vid]


def _trios(palabras):
    return {tuple(palabras[k:k + 3]) for k in range(len(palabras) - 2)}


def _parecido(oidas, plana):
    """Qué parte de lo que se oye está en la letra, comparando frases de 3 palabras seguidas
    (palabras sueltas engañan: dos canciones de Navidad comparten 'familia', 'felicidad'...)."""
    letra_t = set()
    for linea in (plana or "").splitlines():
        letra_t |= _trios(_palabras(linea))
    letra_t |= _trios(_palabras(plana))
    oido_t = set()
    for frase in oidas or []:
        oido_t |= _trios(frase)
    return len(oido_t & letra_t) / len(oido_t) if oido_t and letra_t else 0.0


@app.get("/api/letra/<vid>")
def api_letra(vid):
    titulo, canal = request.args.get("titulo", ""), request.args.get("canal", "")
    dur = request.args.get("dur", type=float)
    hit = cache_fuentes.get(vid)
    info = hit[1] if hit else {}
    ya = cache_letra.get(vid)
    # 'No encontré' no se guarda para siempre: se vuelve a buscar si ahora se sabe más del video o pasó un rato.
    if ya and (ya.get("encontrada") and not (ya.get("_floja") and time.time() - ya["_t"] > 20) or (time.time() - ya.get("_t", 0) < 600 and (ya.get("_info") or not info))):
        return jsonify(ya)
    artista, cancion = (info.get("artist"), info.get("track")) if info.get("track") else adivinar_cancion(titulo, canal)
    if not dur:
        dur = info.get("duration")
    a1 = (artista or "").split(",")[0].split("&")[0].strip()
    otros = [adivinar_cancion(titulo, canal)[1]]
    if info.get("title"):
        otros.append(adivinar_cancion(info["title"], canal)[1])   # el nombre del video, por si la tienda lo escribió mal
    nombres = _variantes(cancion, otros)
    res, fuente, nota_v, floja = None, "LRCLIB", None, False
    nombre_v = info.get("title") or titulo
    rev = _al_reves(nombre_v)                          # 'Canción - Artista': se prueba también en ese orden
    vers = _versiones(nombre_v)

    def puntos(c, nombre):
        p_ = sim(c.get("trackName", ""), nombre) * 2 + sim(c.get("artistName", ""), artista or "")
        if rev and sim(c.get("artistName", ""), rev[0]) >= .5 and sim(c.get("trackName", ""), rev[1]) >= .6:
            p_ = max(p_, sim(c.get("trackName", ""), rev[1]) * 2 + sim(c.get("artistName", ""), rev[0]))
        p_ = max(p_, _cuadra(c, nombre_v, canal))
        if dur and c.get("duration"):
            p_ -= min(abs(c["duration"] - dur) / 20, 2)
        if _versiones(c.get("trackName", "")) != vers:     # 'Slowed', 'En vivo', 'Remix': la letra es la misma, los tiempos no
            p_ -= .4
        return p_ + (0.3 if c.get("syncedLyrics") else 0)
    try:
        # 1) LRCLIB: el nombre exacto y sus variantes, y con el título al revés. Se busca la que trae tiempos:
        #    una que es solo texto se guarda por si no aparece nada mejor.
        vistos_ = set()
        for a_, n_ in [(a1, nombres[0] if nombres else "")] + ([rev] if rev else []) + [(a1, n_) for n_ in nombres[1:4]]:
            k_ = tuple(" ".join(_palabras(x)) or (x or "").strip().lower() for x in (a_, n_))   # '(Sic)' es un nombre entero
            if not all(k_) or k_ in vistos_:
                continue
            vistos_.add(k_)
            params = {"artist_name": a_, "track_name": n_}
            if dur:
                params["duration"] = int(dur)
            r_ = lrclib("get", **params)
            if r_ and (r_.get("syncedLyrics") or r_.get("instrumental") or not res):
                res = r_
            if res and (res.get("syncedLyrics") or res.get("instrumental")):
                break
        # 2) LRCLIB: búsqueda abierta. El título completo trae los dos nombres, en cualquier orden.
        if not res or not (res.get("syncedLyrics") or res.get("instrumental")):
            mejor, pm, vistos_ = None, 0, set()
            limpio = " ".join(_SOBRA_TIT.sub(" ", " ".join(_palabras(nombre_v))).split())
            for q_, n_ in [(f"{a1} {n_}".strip(), n_) for n_ in nombres[:3]] + [(limpio, limpio)]:
                k_ = frozenset(_palabras(q_))
                if len(k_) < 2 or k_ in vistos_:
                    continue
                vistos_.add(k_)
                for c in lrclib("search", q=q_) or []:
                    pc = 0 if c.get("instrumental") or res and not c.get("syncedLyrics") else puntos(c, n_)
                    if pc > pm:
                        mejor, pm = c, pc
                if pm >= 1.6 and mejor.get("syncedLyrics"):
                    break
            res = mejor if pm >= 1.6 else res
    except Exception:
        floja = True                                   # no contestó: lo que se halle ahora no se guarda como definitivo
    # 3) YouTube Music
    if not res:
        try:
            y = letra_ytmusic(vid)
        except Exception:
            y = None
        if y:
            res, fuente = {"artistName": artista, "trackName": cancion, "plainLyrics": y["plana"]}, \
                (re.sub(r"^\w+:\s*", "", y["pie"]) or "la web")
    # 4) La misma canción cantada por otro artista (boleros, clásicos, versiones): la letra es la misma.
    #    Puede haber canciones distintas con el mismo nombre: la Mac escucha la canción y elige la letra que suena.
    if not res:
        try:
            texto = lambda c: c.get("plainLyrics") or "\n".join(l["texto"] for l in lineas_lrc(c.get("syncedLyrics")))
            inicio = lambda c: " ".join(_palabras(" ".join(x for x in texto(c).splitlines() if x.strip())[:200]))
            for n_ in nombres[:3]:
                if len([w for w in _palabras(n_) if w not in VACIAS]) < 2:
                    continue                           # títulos de una palabra ('Amor'): demasiadas canciones distintas
                vistos, cands = set(), []
                for q in ({"track_name": n_}, {"q": n_}):
                    for c in lrclib("search", **q) or []:
                        if c.get("id") in vistos or c.get("instrumental") or not texto(c).strip():
                            continue
                        if sim(c.get("trackName", ""), n_) < 0.9 or _versiones(c.get("trackName", "")) & {"instrumental", "karaoke"}:
                            continue
                        vistos.add(c.get("id"))
                        cands.append(c)
                if not cands:
                    continue
                propia = next((c for c in cands if sim(c.get("artistName", ""), artista or "") >= 0.6), None)
                if propia:                             # era del mismo artista, escrita de otra forma
                    misma = dur and abs((propia.get("duration") or 0) - dur) <= 3      # la misma grabación: sus tiempos valen
                    res = {"artistName": artista, "trackName": cancion, "plainLyrics": texto(propia),
                           "syncedLyrics": propia.get("syncedLyrics") if misma else None}
                    break
                grupos = []                            # letras distintas = canciones distintas
                for c in cands:
                    g = next((g for g in grupos if difflib.SequenceMatcher(None, inicio(g[0]), inicio(c)).ratio() >= 0.6), None)
                    if g is None:
                        grupos.append([c])
                    elif all(sim(x.get("artistName", ""), c.get("artistName", "")) < 0.6 for x in g):
                        g.append(c)
                oidas = _oir(vid)
                if oidas:
                    pz = [(_parecido(oidas, texto(g[0])), g) for g in grupos]
                    pz.sort(key=lambda x: -x[0])
                    if pz and pz[0][0] >= 0.3:
                        grupo = pz[0][1]
                    else:
                        continue                       # ninguna letra es la que suena
                else:                                  # sin la Mac: solo si es un clásico que cantan 3 artistas igual
                    grupo = max(grupos, key=len, default=[])
                    if len(grupo) < 3:
                        continue
                res = {"artistName": artista, "trackName": cancion, "plainLyrics": texto(grupo[0])}
                nota_v = ", ".join(c.get("artistName", "") for c in grupo[:3])
                break
        except Exception:
            pass
    if not res or res.get("instrumental"):
        out = {"encontrada": False, "instrumental": bool(res and res.get("instrumental")), "artista": artista, "cancion": cancion,
               "probados": nombres}
    else:
        out = {"encontrada": True, "artista": res.get("artistName"), "cancion": res.get("trackName"),
               "sincronizada": lineas_lrc(res.get("syncedLyrics")), "plana": res.get("plainLyrics") or "",
               "fuente": fuente}
        if nota_v:
            out["de_version"] = nota_v                 # se avisa: es la letra de la versión de otro artista
    cache_letra[vid] = dict(out, _t=time.time(), _info=bool(info), _floja=floja and not out.get("sincronizada"))
    return jsonify(out)


# ------------------------------------------------------------------ la letra, a tiempo con lo que suena
# La letra viene cronometrada con el disco; un videoclip trae otra intro, o le quitan una parte. Aquí se escucha
# la canción UNA vez (Mac con chip Apple) o se leen los subtítulos del video, y cada línea se pone donde se canta.
_tiempos, _tiempos_quiere = {}, {"vid": None}


def _escuchar(vid, idioma=None):
    """Lo que se oye en la canción: ([(palabra, empieza, acaba)], audio). None si esta computadora no puede.
    Una sola pasada y sin botar frases repetidas: aquí se compara con la letra, y los coros se repiten."""
    try:
        import mlx_whisper
        import numpy as np
    except ImportError:
        return None
    tmp = GENERADOS / (vid + ".tiempos.audio")
    try:
        _bajar_audio_youtube(vid, tmp)
        audio = _audio_16k(tmp)
    finally:
        tmp.unlink(missing_ok=True)
    op = {"path_or_hf_repo": MODELO_WHISPER, "condition_on_previous_text": False, "word_timestamps": True, "temperature": 0.0,
          "compression_ratio_threshold": None, "logprob_threshold": None, "no_speech_threshold": None}
    if idioma:
        op["language"] = idioma
    with _candado_oido:
        if _tiempos_quiere["vid"] != vid:
            raise InterruptedError                     # ya pasó a otra canción
        r = mlx_whisper.transcribe(audio.astype(np.float32) / 32768, **op)
    oidas = [(p, float(w["start"]), float(w["end"])) for sg in r.get("segments", [])
             for w in sg.get("words", []) for p in _cantadas(w.get("word"))]
    return oidas, audio


def _dichas_auto(vid):
    """[(palabra, empieza, acaba)] de los subtítulos automáticos en el idioma que se canta: traen el segundo de cada palabra."""
    info = info_video(vid)
    autos = info.get("automatic_captions") or {}
    lang = next((k for k in autos if k.endswith("-orig")), None) or (info.get("language") if info.get("language") in autos else None)
    j3 = next((x for x in autos.get(lang) or [] if x.get("ext") == "json3"), None)
    out = []
    for e in json.loads(bajar_texto(j3["url"])).get("events", []) if j3 else []:
        for g in e.get("segs") or []:
            s = (e.get("tStartMs", 0) + g.get("tOffsetMs", 0)) / 1000
            out += [(p, s, s + .3) for p in _cantadas(g.get("utf8", "").replace("\n", " "))]
    return out


def _dichas_subs(vid):
    """Lo mismo, sacado de los subtítulos que subió el dueño del video."""
    pistas = {k: v for k, v in (info_video(vid).get("subtitles") or {}).items() if k != "live_chat"}
    for lang in list(pistas)[:1]:
        j3 = next((x for x in pistas[lang] if x.get("ext") == "json3"), None)
        out = []
        for e in json.loads(bajar_texto(j3["url"])).get("events", []) if j3 else []:
            ps = _palabras("".join(g.get("utf8", "") for g in e.get("segs") or []).replace("\n", " "))
            largo = min((e.get("dDurationMs") or 2000) / 1000, .45 * len(ps))
            out += [(p, e.get("tStartMs", 0) / 1000 + largo * n / len(ps)) for n, p in enumerate(ps)]
        return out
    return None


# Muchas letras llegan solo como texto, sin el segundo de cada línea, y no pueden avanzar solas. La Mac escucha la
# canción completa para orientarse (qué línea suena cerca de qué segundo) y después vuelve a oír cada pedazo sabiendo
# lo que dice ahí: así caen en su sitio hasta los coros repetidos.
_PISTAS_IDIOMA = {k: set(v.split()) for k, v in {
    "es": "que el la los las de y en un una por con no mi tu se lo me te es como para mas pero soy yo del al si cuando porque todo hay",
    "pt": "que o a os as de e em um uma por com nao meu minha voce eu pra ta ele ela mais mas do da no na se me te vou quando tudo hoje",
    "en": "the and you i to a me my in it of is that on for be your we dont im with this all so what do when just like know",
    "fr": "le la les de et je tu que pas un une mon ma dans est pour moi toi sur ce qui ne plus on nous avec des du mais",
    "it": "che il la di e non un una per mi ti sei sono con come piu ma io tu le gli della nel se cosa quando",
    "de": "ich und du die der das nicht ist mir mein ein zu in es wir mich dich auf mit so wie wenn"}.items()}


def _cantadas(t):
    """Las palabras de una línea de letra. Cuentan las de los paréntesis (coros), pero no los rótulos '[Coro]'."""
    t = re.sub(r"[()\[\]]", " ", re.sub(r"^\s*\[[^\]]*\]\s*$", "", t or ""))
    return _palabras(re.sub(r"['’´`]", "", t))


def _idioma_letra(textos):
    """El idioma según el texto: con una introducción larga, la Mac a veces oye otro. None = que lo decida ella."""
    ws = [w for t in textos for w in _cantadas(t)]
    p = sorted(((sum(w in s for w in ws), k) for k, s in _PISTAS_IDIOMA.items()), reverse=True)
    return p[0][1] if len(ws) >= 25 and p[0][0] >= max(.12 * len(ws), 1.15 * p[1][0]) else None


def _anclas(textos, oidas, dur):
    """Empareja lo que se oye con la letra, en orden: ({línea: segundo}, {línea: palabras}, segundos por palabra, parte de
    lo oído que es letra). Las líneas que la Mac no entendió se saltan donde hay un silencio en el que quepan."""
    import numpy as np
    A = [(p, k, n) for k, l in enumerate(textos) for n, p in enumerate(_cantadas(l))]
    # cuatro palabras en el mismo instante no las canta nadie: ahí la Mac se quedó repitiendo una frase
    mal = {q for j in range(len(oidas) - 3) if oidas[j + 3][1] - oidas[j][1] < .15 for q in range(j, j + 4)}
    oidas = [x for j, x in enumerate(oidas) if j not in mal]
    N, M = len(A), len(oidas)
    if N < 6 or M < 6 or N * M > 4_000_000:
        return None
    ua, ub = sorted({a[0] for a in A}), sorted({b[0] for b in oidas})
    P = np.full((len(ua), len(ub)), -.6, np.float32)       # cuánto se parecen: la Mac oye 'chota' donde dice 'xota'
    for i, w in enumerate(ua):
        for j, x in enumerate(ub):
            if w == x:
                P[i, j] = 1 if len(w) > 3 else .8
            elif len(w) > 3 and len(x) > 3 and abs(len(w) - len(x)) < 4:
                r = difflib.SequenceMatcher(None, w, x).ratio()
                if r >= .7:
                    P[i, j] = r - .25
            elif min(len(w), len(x)) == 2 and w[0] == x[0] and max(len(w), len(x)) == 3:
                P[i, j] = .1
    ia, ib = {w: i for i, w in enumerate(ua)}, {w: i for i, w in enumerate(ub)}
    S = P[np.array([ia[a[0]] for a in A])][:, np.array([ib[b[0]] for b in oidas])]
    ini, fin = np.array([b[1] for b in oidas]), np.array([b[2] for b in oidas])
    hueco = np.concatenate([[ini[0]], np.maximum(0, ini[1:] - fin[:-1]), [max(0, (dur or fin[-1]) - fin[-1])]])
    ritmo = float(np.clip(np.median(np.diff(ini)), .16, .6))
    idx = np.arange(N + 1)

    def salta(col, h):
        """Pasar palabras de la letra sin oírlas: barato si caben cantadas en ese silencio, caro si no."""
        if h < 1.2:
            v = np.maximum.accumulate(col + .42 * idx)
            return v - .42 * idx, np.maximum.accumulate(np.where(col + .42 * idx >= v, idx, 0))
        n = idx[:, None] - idx[None, :]
        c = np.where(n >= 0, col[None, :] - .05 * n - .42 * np.maximum(0, n * ritmo * .6 - h) / ritmo
                     - .12 * (np.sqrt(np.maximum(0, h - n * ritmo)) - math.sqrt(h)), -1e9)
        de = c.argmax(1)
        return c[idx, de], de
    H, de = salta(np.where(idx == 0, 0., -1e9), hueco[0])
    saltos, junta = [de], []
    for j in range(1, M + 1):
        diag = np.concatenate([[-1e9], H[:-1] + S[:, j - 1]])
        junta.append(diag > H - .35)
        H, de = salta(np.maximum(diag, H - .35), hueco[j])
        saltos.append(de)
    i, pares = N, []
    for j in range(M, 0, -1):
        i = int(saltos[j][i])
        if junta[j - 1][i]:
            i -= 1
            if S[i, j - 1] > .3:
                pares.append((i, j - 1))
    cuantas, juntas, firmes = {}, defaultdict(list), {}
    for _, k, _n in A:
        cuantas[k] = cuantas.get(k, 0) + 1
    for i, j in reversed(pares):
        juntas[A[i][1]].append((A[i][2], oidas[j][1], oidas[j][2]))
    for k, ms in juntas.items():
        if len(ms) < max(min(cuantas[k], 3), .5 * cuantas[k]):
            continue
        # cuándo empieza la línea según cada palabra reconocida (la primera a veces se estira sobre el silencio de antes)
        e = [max(ms[0][1], ms[0][2] - .55) - ritmo * ms[0][0]] + [x - ritmo * p for p, x, _ in ms[1:4]]
        firmes[k] = max(e[0], min(statistics.median(e), e[0] + 3)) if len(e) > 2 else e[0]
    orden = []                                             # nunca para atrás
    for k in sorted(firmes):
        while orden and firmes[orden[-1]] > firmes[k] - .05:
            orden.pop()
        orden.append(k)
    return {k: firmes[k] for k in orden}, cuantas, ritmo, len(pares) / M


def _oir_pedazo(audio, ini, fin, textos, idioma):
    """El modelo vuelve a oír ese pedazo (hasta 30 s) sabiendo el texto.
    Por línea: (empieza, acaba su primera palabra, acaba la línea), o None."""
    import mlx.core as mx
    import numpy as np
    from mlx_whisper.audio import N_FRAMES, log_mel_spectrogram, pad_or_trim
    from mlx_whisper.timing import find_alignment
    from mlx_whisper.tokenizer import get_tokenizer
    from mlx_whisper.transcribe import ModelHolder
    m = ModelHolder.get_model(MODELO_WHISPER, mx.float16)
    tk = get_tokenizer(m.is_multilingual, num_languages=m.num_languages, language=idioma or "en", task="transcribe")
    mel = log_mel_spectrogram(audio[int(ini * 16000): int(fin * 16000)].astype(np.float32) / 32768, n_mels=m.dims.n_mels)
    fichas, desde = [], []
    for t in textos:
        desde.append(len(fichas))
        fichas += tk.encode(" " + t.strip())
    if len(fichas) > 430:                                  # más texto del que el modelo admite de una vez
        return [None] * len(textos)
    ws = find_alignment(m, tk, fichas, pad_or_trim(mel, N_FRAMES, axis=-2).astype(mx.float16), min(mel.shape[0], N_FRAMES))
    pos, q = [], 0
    for w in ws:
        pos.append(q)
        q += len(w.tokens)
    out = []
    for a, z in zip(desde, desde[1:] + [len(fichas)]):
        l = [w for w, p in zip(ws, pos) if a <= p < z and re.search(r"\w", w.word)]
        out.append((ini + float(l[0].start), ini + float(l[0].end), ini + float(l[-1].end)) if l else None)
    return out


def _poner_tiempos(textos, oidas, dur, audio=None, idioma=None):
    """El segundo de cada línea de una letra que vino sin tiempos (None = no se le puso).
    None entero si lo que se oye no es esta letra."""
    r = _anclas(textos, oidas or [], dur)
    if not r:
        return None
    firmes, cuantas, ritmo, oido = r
    con = sorted(cuantas)
    if len(firmes) < 3 or len(firmes) < .38 * len(con) and oido < .5:
        return None
    t, acaba = dict(firmes), {}
    if audio is not None:
        # de una línea segura a otra, en pedazos lo más largos que se pueda
        bordes, i = [(-1, 0.0), *firmes.items(), (len(textos), dur)], 0
        while i < len(bordes) - 1:
            j = i + 1
            while j + 1 < len(bordes) and bordes[j + 1][1] - bordes[i][1] <= 26:
                j += 1
            (a, ta), (z, tz) = bordes[i], bordes[j]
            i = j
            lin = [k for k in con if max(a, 0) <= k < z]
            ini, fin = max(0, ta - .7), min(dur, tz + .15)
            if fin - ini > 29:                             # un puente largo: la letra va pegada a la línea segura
                ini, fin = (fin - 28, fin) if a < 0 else (ini, ini + 28)
            if not lin or fin - ini < 1:
                continue
            for k, x in zip(lin, _oir_pedazo(audio, ini, fin, [textos[k] for k in lin], idioma)):
                if x and (x[2] - x[0] >= .07 * cuantas[k] or cuantas[k] < 3):      # amontonada = ahí no se canta
                    if k in firmes and x[2] - x[0] > 3 * ritmo * cuantas[k] + 2 and x[0] - 1 < firmes[k] < x[2] + 1:
                        continue                       # estirada: ahí se canta algo que la letra no trae. Se queda donde se oyó
                    t[k], acaba[k] = max(x[0], x[1] - .5), x[2]
                elif x and k not in firmes:
                    acaba[k] = None
    # lo que quedó sin sitio va entre sus vecinas, si cabe
    puestas = sorted(t)
    for k in con:
        if k in t or k in acaba:
            continue
        a, z = max((q for q in puestas if q < k), default=None), min((q for q in puestas if q > k), default=None)
        antes = sum(cuantas.get(q, 0) for q in range(a if a is not None else k, k))
        luego = sum(cuantas.get(q, 0) for q in range(k, z)) if z is not None else 0
        if a is None:
            x = t[z] - ritmo * luego
        elif z is None:
            x = t[a] + ritmo * antes
        else:
            x = t[a] + min((t[z] - t[a]) / (antes + luego), 1.6 * ritmo) * antes
            if t[z] - t[a] < .35 * ritmo * (antes + luego):
                continue
        if 0 <= x < (dur or 1e9) - .5:
            t[k] = x
    out, ant, fin_ant = [None] * len(textos), 0.0, 0.0
    for k, l in enumerate(textos):
        if k in t and t[k] > ant - .4:
            out[k] = ant = round(max(t[k], ant), 2)
            fin_ant = acaba.get(k) or ant + ritmo * cuantas[k]
        elif not l and out[k - 1 if k else 0] is not None:
            # renglón en blanco: si de verdad viene un puente sin voz, ahí se queda la notita
            sig = min((t[q] for q in t if q > k), default=dur or 0)
            if sig - fin_ant >= 7:
                out[k] = ant = round(fin_ant + .8, 2)
    return out


def _acierto(lineas, t, oidas):
    """Qué parte de las palabras se oye justo donde estos tiempos dicen que se cantan."""
    bien = total = 0
    for k, l in enumerate(lineas):
        ps = _cantadas(l["texto"])
        total += len(ps)
        if ps and t[k] is not None:
            sig = next((t[q] for q in range(k + 1, len(t)) if t[q] is not None and lineas[q]["texto"]), t[k] + 6)
            cerca, j = [p for p, x, _ in oidas if t[k] - .8 <= x <= min(max(sig, t[k] + 1), t[k] + 7) + .4], 0
            for w in ps:
                if w in cerca[j:]:
                    j, bien = cerca.index(w, j) + 1, bien + 1
    return bien / max(1, total)


def _alinear(lineas, oidas, dur=None, audio=None, idioma=None):
    """Una letra que YA trae tiempos, comparada con lo que suena: el segundo de cada línea en este video (None = aquí no
    se canta). None entero si no se entendió lo suficiente para opinar."""
    p = _poner_tiempos([l["texto"] for l in lineas], oidas, dur, audio, idioma)
    ks = [k for k, l in enumerate(lineas) if p and l["texto"] and p[k] is not None]
    if len(ks) < 4 or sum(len(_cantadas(lineas[k]["texto"])) for k in ks) < 25:
        return None
    t, d = [l["t"] for l in lineas], {k: p[k] - lineas[k]["t"] for k in ks}
    minimo = .45 if audio is not None else 1.3             # menos que eso no se nota (o lo inventan los subtítulos)
    centro = max(ks, key=lambda k: sum(abs(d[q] - d[k]) < .9 for q in ks))
    junto = [d[q] for q in ks if abs(d[q] - d[centro]) < .9]
    c = statistics.median(junto)
    c = c if abs(c) >= minimo else 0
    parejo = [round(max(0, x + c), 2) if not dur or x + c < dur else None for x in t]
    if len(junto) >= .75 * len(ks) and not any(all(abs(d[q] - d[centro]) >= 1.3 for q in ks[j:j + 4]) for j in range(len(ks) - 3)):
        return parejo                                      # la misma grabación: toda la letra va corrida lo mismo, o nada
    # el video trae otra introducción, o le quitaron o repitieron una parte: cada tramo con su corrimiento
    out, corre = [None] * len(t), None
    for j, k in enumerate(ks):
        cerca = [d[q] for q in ks[max(0, j - 3): j + 4] if abs(d[q] - d[k]) < .9]
        out[k] = t[k] + statistics.median(cerca) if len(cerca) > 2 else p[k]
    ant = 0.0
    for k, l in enumerate(lineas):
        if l["texto"]:
            corre = out[k] - t[k] if out[k] is not None else None
        elif corre is not None:                            # la notita entre dos partes va con la de antes, si cabe
            sig = next((out[q] for q in range(k + 1, len(t)) if out[q] is not None), dur or 1e9)
            out[k] = t[k] + corre if t[k] + corre < sig else None
        if out[k] is not None:
            out[k] = ant = round(max(out[k], ant), 2)
    # mover línea por línea solo si de verdad acierta más que dejarla como vino o correrla toda igual
    nota = _acierto(lineas, out, oidas)
    if nota < _acierto(lineas, t, oidas) + .06:
        return t
    return out if nota >= _acierto(lineas, parejo, oidas) else parejo


def _trabajo_tiempos(vid, lineas, firma):
    est, fallo = _tiempos[vid], False
    try:
        dur = info_video(vid).get("duration")
        sin = isinstance(lineas[0], str)               # la letra vino sin tiempos: se le ponen
        idioma, pone = _idioma_letra(lineas if sin else [l["texto"] for l in lineas]), _poner_tiempos if sin else _alinear
        for f in (_dichas_subs, _dichas_auto):         # primero lo rápido, los subtítulos; el audio lo afina después
            try:
                t = pone(lineas, [(x[0], x[1], x[2] if len(x) > 2 else x[1] + .3) for x in f(vid) or []], dur)
            except Exception:
                t, fallo = None, True
            if t:
                est.update(t=t, de="subtitulos")
                break
        oido = _escuchar(vid, idioma) if (dur or 0) < 1500 else None
        if oido:
            with _candado_oido:
                t = pone(lineas, oido[0], len(oido[1]) / 16000, oido[1], idioma)
            if t:
                est.update(t=t, de="audio")
            elif sin:
                est.pop("t", None)                     # se escuchó y no es esta letra: mejor quieta que en otro lado
            fallo = False
        est["estado"] = "listo" if est.get("t") else "no"
        if est.get("t") or not fallo:
            (GENERADOS / (vid + ".tiempos.json")).write_text(json.dumps({"firma": firma, **est}))
        else:
            est["_t"] = time.time()
    except InterruptedError:
        _tiempos.pop(vid, None)
    except Exception as e:
        est["estado"], est["_t"] = "listo" if est.get("t") else "no", time.time()
        print(f"  [YOTENGO] tiempos de la letra {vid}: {e!r}"[:200], flush=True)


@app.get("/api/letra/<vid>/tiempos")
def api_letra_tiempos(vid):
    d = cache_letra.get(vid) or {}
    lineas = d.get("sincronizada") or [x.strip() for x in (d.get("plana") or "").split("\n")]
    if not any(lineas) or not d.get("encontrada") or not re.fullmatch(r"[\w-]{11}", vid):
        return jsonify({"estado": "no"})
    _tiempos_quiere["vid"] = vid
    firma = hashlib.md5(("2" + json.dumps(lineas)).encode()).hexdigest()[:12]      # el 2: así se rehacen los de la versión anterior
    est = _tiempos.get(vid)
    if est is None or est.get("firma") != firma or est.get("_t") and time.time() - est["_t"] > 60:      # _t: algo falló; se intenta otra vez
        try:
            g = json.loads((GENERADOS / (vid + ".tiempos.json")).read_text())
        except Exception:
            g = {}
        if g.get("firma") == firma:
            est = _tiempos[vid] = g
        else:
            est = _tiempos[vid] = {"estado": "oyendo", "firma": firma}
            threading.Thread(target=_trabajo_tiempos, args=(vid, lineas, firma), daemon=True).start()
    return jsonify({k: est.get(k) for k in ("estado", "t", "de")})


# ------------------------------------------------------------------ información del video
@app.get("/api/info/<vid>")
def api_info(vid):
    """Lo que YouTube muestra debajo del video: descripción, fecha, vistas, capítulos y datos de la música."""
    try:
        i = info_video(vid)
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502
    musica = {k: i.get(k) for k in ("track", "artist", "album", "release_year") if i.get(k)}
    if i.get("creator") and "artist" not in musica and musica:
        musica["artist"] = i["creator"]
    return jsonify({
        "titulo": i.get("title"),
        "descripcion": re.sub(r"(?im)^(provided to youtube by|auto-generated by youtube).*\n*", "", i.get("description") or "").strip()[:8000],
        "fecha": i.get("upload_date"),            # AAAAMMDD
        "vistas": i.get("view_count"),
        "likes": i.get("like_count"),
        "comentarios": i.get("comment_count"),
        "canal": i.get("channel") or i.get("uploader"),
        "canal_url": i.get("channel_url"),
        "seguidores": i.get("channel_follower_count"),
        "verificado": bool(i.get("channel_is_verified")),
        "categorias": i.get("categories") or [],
        "etiquetas": (i.get("tags") or [])[:12],
        "capitulos": [{"t": c.get("start_time", 0), "titulo": c.get("title", "")} for c in (i.get("chapters") or [])][:60],
        "musica": musica,
        "en_vivo": bool(i.get("was_live")),
    })


# ------------------------------------------------------------------ subtítulos
TRADUCIR_A = ["es", "en", "pt", "fr", "it", "de", "ja", "ko", "zh-Hans", "ru", "ar"]
cache_subs = {}


def bajar_texto(url):
    with yt_dlp.YoutubeDL(opciones_base(con_cuenta=True)) as y:
        return y.urlopen(url).read().decode("utf-8", "ignore")


def _t(ms):
    ms = max(0, int(ms))
    return "%02d:%02d:%02d.%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def json3_a_vtt(texto):
    """Convierte los subtítulos de YouTube a VTT limpio (sin líneas repetidas ni saltos)."""
    eventos = []
    for e in json.loads(texto).get("events", []):
        t = "".join(sg.get("utf8", "") for sg in e.get("segs") or []).replace("\n", " ").strip()
        if t and "tStartMs" in e:
            eventos.append([e["tStartMs"], e["tStartMs"] + (e.get("dDurationMs") or 2000), t])
    out = ["WEBVTT", ""]
    for i, (ini, fin, t) in enumerate(eventos):
        if i + 1 < len(eventos):
            fin = min(fin, eventos[i + 1][0])
        if fin - ini < 200:
            fin = ini + 200
        t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        out += [f"{_t(ini)} --> {_t(fin)}", t, ""]
    return "\n".join(out)


@app.get("/api/subs/<vid>")
def api_subs(vid):
    """Qué subtítulos tiene el video y a qué idiomas se puede traducir."""
    try:
        info = info_video(vid)
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502
    manual = [l for l in (info.get("subtitles") or {}) if l != "live_chat"]
    autos = info.get("automatic_captions") or {}
    original = [l[:-5] for l in autos if l.endswith("-orig")]
    if not original and info.get("language") in autos:
        original = [info["language"]]
    return jsonify({"manual": manual, "auto": original,
                    "traducir": [l for l in TRADUCIR_A if l in autos],
                    "idioma": info.get("language") or (original[0] if original else None),
                    "musica": "Music" in (info.get("categories") or []), "duracion": info.get("duration")})


def _pista_vtt(info, lang, tipo):
    """Baja una pista de subtítulos de YouTube como VTT (None si no existe)."""
    fuente = (info.get("subtitles") if tipo == "manual" else info.get("automatic_captions")) or {}
    pistas = fuente.get(lang) or fuente.get(lang + "-orig") or []
    j3 = next((x for x in pistas if x.get("ext") == "json3"), None)
    vtt = next((x for x in pistas if x.get("ext") == "vtt"), None)
    if j3:
        return json3_a_vtt(bajar_texto(j3["url"]))
    if vtt:
        return bajar_texto(vtt["url"])
    return None


def _base(l):
    return (l or "").split("-")[0].lower()


def srt_a_vtt(texto):
    texto = texto.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if texto.lstrip().startswith("WEBVTT"):
        return texto
    texto = re.sub(r"(\d{1,2}:\d\d:\d\d)[,.](\d{1,3})\b",
                   lambda m: m.group(1).zfill(8) + "." + m.group(2).ljust(3, "0"), texto)
    return "WEBVTT\n\n" + texto


def traducir_vtt(vtt, destino, origen=None):
    """Traduce el texto de cada subtítulo (los tiempos quedan igual). Si ya está en ese idioma, no lo toca."""
    lineas = vtt.split("\n")
    idx = []                                     # posiciones de las líneas de texto
    en_cue = False
    for i, l in enumerate(lineas):
        if "-->" in l:
            en_cue = True
            continue
        if not l.strip():
            en_cue = False
            continue
        if en_cue:
            idx.append(i)
    unicas = list(dict.fromkeys(re.sub(r"<[^>]+>", "", lineas[i]).strip() for i in idx))
    unicas = [u for u in unicas if u]
    if not unicas:
        return vtt
    bloques, actual, largo = [], [], 0
    for u in unicas:
        if largo + len(u) > 3500 and actual:
            bloques.append(actual); actual, largo = [], 0
        actual.append(u); largo += len(u) + 1
    if actual:
        bloques.append(actual)
    if not origen:
        origen = _traducir_bloque("\n".join(bloques[0][:20]), destino)[1]
    if _base(origen) == _base(destino):
        return vtt
    mapa = {}

    def uno(b):
        for intento in range(3):
            try:
                partes = _traducir_bloque("\n".join(b), destino, origen)[0].split("\n")
                if len(partes) == len(b):
                    return dict(zip(b, partes))
                return {x: _traducir_bloque(x, destino, origen)[0] for x in b}
            except Exception:
                time.sleep(2 * (intento + 1))
        return {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        for m in ex.map(uno, bloques):
            mapa.update(m)
    if len(mapa) < len(unicas) * 0.6:
        raise Exception("no se pudo traducir")
    for i in idx:
        limpio = re.sub(r"<[^>]+>", "", lineas[i]).strip()
        if mapa.get(limpio):
            lineas[i] = mapa[limpio].strip()
    return "\n".join(lineas)


def sub_preferido(info, destino="es"):
    """Subtítulos en el idioma de la persona: los oficiales; si no, los de YouTube traducidos;
    si no, se traducen aquí. Si nada de eso sale, quedan en inglés (o en el idioma original)."""
    manual = {l: 1 for l in (info.get("subtitles") or {}) if l != "live_chat"}
    autos = info.get("automatic_captions") or {}
    original = [l[:-5] for l in autos if l.endswith("-orig")] or ([info["language"]] if info.get("language") in autos else [])
    def con(lista, quiero):
        return next((l for l in lista if _base(l) == quiero), None)
    pasos = []
    if con(manual, _base(destino)):
        pasos.append(("manual", con(manual, _base(destino)), None))
    if con(original, _base(destino)):
        pasos.append(("auto", con(original, _base(destino)), None))
    if destino in autos:
        pasos.append(("auto", destino, None))                      # traducción automática de YouTube
    fuente_en = con(manual, "en") or (next(iter(manual)) if manual else None)
    if fuente_en:
        pasos.append(("manual", fuente_en, destino))               # oficial en inglés, traducido aquí
    if original:
        pasos.append(("auto", original[0], destino))
    if fuente_en:
        pasos.append(("manual", fuente_en, None))                  # último recurso: inglés tal cual
    if original:
        pasos.append(("auto", original[0], None))
    for tipo, l, traducir in pasos:
        try:
            v = _pista_vtt(info, l, tipo)
            if v and "-->" in v:
                if traducir:
                    return traducir_vtt(v, traducir, l), traducir
                return v, (destino if _base(l) == _base(destino) or (tipo == "auto" and l == destino) else l)
        except Exception:
            continue
    return None, None


@app.get("/api/sub/<vid>")
def api_sub(vid):
    lang, tipo = request.args.get("lang", ""), request.args.get("tipo", "auto")
    clave = (vid, lang, tipo)
    if clave not in cache_subs:
        try:
            info = info_video(vid)
            v, idioma = None, lang
            if tipo != "mejor":
                try:
                    v = _pista_vtt(info, lang, tipo)
                except Exception:
                    v = None                           # YouTube no la entregó ahora: se intenta de otra forma
            if not v and (tipo == "mejor" or (tipo == "auto" and lang in TRADUCIR_A)):
                v, idioma = sub_preferido(info, lang or "es")
            if not v:
                return "WEBVTT\n", 404, {"Content-Type": "text/vtt; charset=utf-8"}
            if _base(idioma) != _base(lang) and tipo in ("mejor", "auto"):
                # quedó en otro idioma (no se pudo traducir): se entrega, pero no se guarda, así se reintenta
                return v, 200, {"Content-Type": "text/vtt; charset=utf-8", "X-Sub-Idioma": idioma or ""}
            cache_subs[clave] = v
        except Exception as e:
            return "WEBVTT\n\nNOTE " + str(e)[:100], 502, {"Content-Type": "text/vtt; charset=utf-8"}
    return cache_subs[clave], 200, {"Content-Type": "text/vtt; charset=utf-8", "X-Sub-Idioma": lang}


# ------------------------------------------------------------------ subtítulos GENERADOS (cuando el video no trae ninguno)
# La Mac escucha la película con Whisper (sin internet, en el chip M4) y escribe los subtítulos;
# luego se traducen a tu idioma. Empieza por donde estás viendo y se guardan para la próxima vez.
GENERADOS = BASE / "subtitulos_generados"
GENERADOS.mkdir(exist_ok=True)
MODELO_WHISPER = "mlx-community/whisper-large-v3-turbo"
VENTANA = 300                                     # se transcribe de a 5 minutos
_trans = {}                                       # id -> estado del trabajo
_trans_lock = threading.Lock()
_cola_trans = []                                  # ids esperando (se hace uno a la vez: el chip es uno)
_hay_trans = threading.Event()


def _archivo_gen(ident, destino):
    return GENERADOS / (re.sub(r"[^\w.-]", "_", ident)[:150] + f".{destino}.json")


def _bajar_audio_youtube(vid, ruta):
    """El audio completo, bajado en pedazos en paralelo (de un tirón YouTube lo frena)."""
    f = _fuente_fija(vid, "audio", "max", False)
    def pedir(rango):
        for intento in range(8):
            try:
                g = _fuente_fija(vid, "audio", "max", False, nuevo=intento == 5)
                cab = dict(g["cab"] or {})
                cab.setdefault("User-Agent", "Mozilla/5.0")
                cab.pop("Accept-Encoding", None)
                cab["Range"] = rango
                with urllib.request.urlopen(urllib.request.Request(g["url"], headers=cab), timeout=30) as r:
                    return r.read(), r.headers.get("Content-Range")
            except Exception:
                time.sleep((0.7, 1, 1.5, 2, 2.5, 1.5, 2, 3)[intento])
        raise Exception("No llegó el audio")
    primero, cr = pedir(f"bytes=0-{PEDAZO - 1}")
    total = int((cr or "").split("/")[-1]) if cr and "/" in cr else len(primero)
    partes = {0: primero}
    inicios = list(range(PEDAZO, total, PEDAZO))
    with ThreadPoolExecutor(max_workers=6) as ex:
        for ini, (datos, _) in zip(inicios, ex.map(lambda i: pedir(f"bytes={i}-{min(i + PEDAZO, total) - 1}"), inicios)):
            partes[ini] = datos
    with open(ruta, "wb") as fh:
        for k in sorted(partes):
            fh.write(partes[k])


def _origen_web(ident):
    """Enlace directo (y cabeceras) del video de otra página, el más liviano, y su duración."""
    dur = None
    if ident.startswith("ia:"):                             # película de archive.org: su MP4 directo
        with app.test_request_context():
            r = api_pelicula(ident)
        d = (r[0] if isinstance(r, tuple) else r).get_json()
        if not d.get("url"):
            raise Exception(d.get("error") or "sin video")
        info, fmts = None, [(0, {"url": d["url"], "http_headers": {}})]
        dur = d.get("duracion")
    else:
        info = info_web(ident)
        fmts = _formatos_web(info)
        dur = info.get("duration")
    if fmts:
        f = fmts[-1][1]                                     # el archivo más liviano: el audio es el mismo
        u, cab = f["url"], f.get("http_headers") or {}
    else:
        u, cab = _hls_web(info)
        if not u:
            raise Exception("sin video")
    cab = {k: v for k, v in (cab or {}).items() if k.lower() not in ("accept-encoding",)}
    cab.setdefault("User-Agent", NAV_UA)
    return u, "".join(f"{k}: {v}\r\n" for k, v in cab.items()), dur


def _trozo_web(u, cabeceras, ini, largo):
    """Solo el pedazo que hace falta (la página deja saltar dentro del archivo): no se baja la película entera."""
    import numpy as np
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-headers", cabeceras, "-ss", str(ini), "-t", str(largo),
                        "-i", u, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, timeout=900)
    return np.frombuffer(r.stdout, np.int16)


def _audio_16k(ruta):
    import numpy as np
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(ruta), "-vn", "-ac", "1", "-ar", "16000",
                        "-f", "s16le", "-"], capture_output=True, timeout=1800)
    return np.frombuffer(r.stdout, np.int16)


_INVENTOS = re.compile(r"^(gracias|thank you|thanks for watching|subt[ií]tulos|subtitles by|amara\.org|m[uú]sica|music|"
                       r"aplausos|applause|instrumental|♪|\W)+[.!]*$", re.I)


def _invento(sgm, txt):
    """Whisper a veces 'escucha' frases en la música o el silencio: se descartan."""
    if not re.search(r"\w", txt) or "♪" in txt or "¶" in txt:
        return True
    ns, lp, cr = sgm.get("no_speech_prob", 0), sgm.get("avg_logprob", 0), sgm.get("compression_ratio", 1)
    if lp < -1.0 or cr > 2.4 or (ns > 0.5 and lp < -0.5):
        return True
    if (sgm.get("end", 0) - sgm.get("start", 0)) > 15 and len(txt.split()) <= 2:
        return True                                         # una palabra suelta en 15 s de música
    return bool(_INVENTOS.match(txt.strip()))


def _traducir_textos(textos, destino, origen=None):
    """Traduce una lista de frases manteniendo el orden (por bloques)."""
    vtt = "WEBVTT\n\n" + "\n\n".join(f"00:00:00.000 --> 00:00:01.000\n{t}" for t in textos)
    out = traducir_vtt(vtt, destino, origen)
    trozos = [b.split("\n", 1)[1] if "\n" in b else "" for b in out.split("\n\n")[1:]]
    return trozos if len(trozos) == len(textos) else textos


def _trabajo_trans(ident, destino):
    import numpy as np
    est = _trans[ident + "#orig" if destino == "orig" else ident]   # la letra (sin traducir) va aparte de los subtítulos
    try:
        import mlx_whisper
    except ImportError:
        est["estado"] = "error"
        est["error"] = "Los subtítulos automáticos solo funcionan en Mac con chip Apple"
        return
    tmp = GENERADOS / (re.sub(r"[^\w.-]", "_", ident)[:150] + ".audio")
    try:
        est["estado"] = "bajando"
        if ident.startswith(("ok:", "web:", "ia:", "sc:")):
            u, cabeceras, total = _origen_web(ident)
            if not total:
                raise Exception("no sé cuánto dura el video")
            def trozo_de(k):
                return _trozo_web(u, cabeceras, k * VENTANA, VENTANA)
        else:
            if not tmp.exists() or tmp.stat().st_size < 1000:
                parcial = tmp.with_suffix(".parcial")
                _bajar_audio_youtube(ident, parcial)
                parcial.rename(tmp)
            audio = _audio_16k(tmp)
            total = len(audio) / 16000
            def trozo_de(k):
                return audio[int(k * VENTANA * 16000): int((k + 1) * VENTANA * 16000)]
        est["duracion"] = total
        n = int(total // VENTANA) + 1
        est["total_v"] = n
        est["estado"] = "escuchando"
        punto = min(int((est.get("desde") or 0) // VENTANA), n - 1)
        while len(est["hechas"]) < n:
            if _cola_trans:                                    # pidieron otro video: se atiende ese y este queda guardado
                est["estado"] = "pausado"
                return
            # si la persona saltó a otra parte de la película, se sigue desde ahí
            if est.get("saltar") is not None:
                punto = min(int(est["saltar"] // VENTANA), n - 1)
                est["saltar"] = None
            pend = [x for x in range(punto, n) if x not in est["hechas"]] or [x for x in range(n) if x not in est["hechas"]]
            k = pend[0]
            punto = k
            trozo = trozo_de(k).astype(np.float32) / 32768
            if len(trozo) < 16000:
                est["hechas"].add(k)
                continue
            opciones = {"path_or_hf_repo": MODELO_WHISPER, "condition_on_previous_text": False}
            if est.get("idioma"):
                opciones["language"] = est["idioma"]
            r = mlx_whisper.transcribe(trozo, **opciones)
            est["idioma"] = est.get("idioma") or r.get("language")
            if est.get("auto") and destino != "orig" and _base(est["idioma"]) == _base(destino):
                est["estado"] = "mismo"                        # ya está en tu idioma: no hacen falta
                return
            frases, ant = [], None
            for sgm in r.get("segments", []):
                txt = (sgm.get("text") or "").strip()
                if not txt or txt == ant:
                    continue
                if _invento(sgm, txt):
                    continue                                   # ruido o música: Whisper inventa
                ant = txt
                frases.append([k * VENTANA + sgm["start"], k * VENTANA + sgm["end"], txt])
            if frases and destino != "orig" and _base(est["idioma"]) != _base(destino):
                try:
                    for f_, tr in zip(frases, _traducir_textos([f[2] for f in frases], destino, est["idioma"])):
                        f_[2] = tr.strip() or f_[2]
                    est["sin_traducir"] = False
                except Exception:
                    est["sin_traducir"] = True                 # quedan en el idioma original
            with _trans_lock:
                est["frases"].extend(frases)        # sin reordenar: la app pide "desde la frase n" y no debe recibir repetidas
                est["hechas"].add(k)
                est["progreso"] = len(est["hechas"]) / n
                est["version"] += 1
            _archivo_gen(ident, destino).write_text(json.dumps(
                {"frases": sorted(est["frases"], key=lambda x: x[0]), "hechas": sorted(est["hechas"]), "idioma": est["idioma"], "total": n,
                 "duracion": total}, ensure_ascii=False))
        est["estado"] = "listo"
        tmp.unlink(missing_ok=True)
    except Exception as e:
        est["estado"] = "error"
        est["error"] = str(e)[:200]
        print(f"  [YOTENGO] subtítulos {ident[:40]}: {e!r}"[:300], flush=True)


def _obrero_trans():
    while True:
        _hay_trans.wait()
        with _trans_lock:
            if not _cola_trans:
                _hay_trans.clear()
                continue
            ident, destino = _cola_trans.pop(0)
        _trabajo_trans(ident, destino)


threading.Thread(target=_obrero_trans, daemon=True).start()


@app.route("/api/generar_subs/<path:ident>", methods=["GET", "POST"])
def api_generar_subs(ident):
    """POST: empieza a generar (desde el segundo `desde`). GET: lo que ya está, desde la frase `n`."""
    destino = (request.args.get("a") or "es")[:5]
    desde = request.args.get("desde", 0, type=float)
    with _trans_lock:
        clave = ident + "#orig" if destino == "orig" else ident
        est = _trans.get(clave)
        if est is None:
            guardado = _archivo_gen(ident, destino)
            if guardado.exists():
                g = json.loads(guardado.read_text())
                est = {"estado": "listo" if len(g["hechas"]) >= g["total"] else "pausado", "frases": g["frases"],
                       "hechas": set(g["hechas"]), "idioma": g.get("idioma"), "progreso": len(g["hechas"]) / g["total"],
                       "version": 1, "desde": desde, "saltar": None, "duracion": g.get("duracion")}
            else:
                est = {"estado": "nuevo", "frases": [], "hechas": set(), "idioma": None, "progreso": 0.0,
                       "version": 0, "desde": desde, "saltar": None}
            _trans[clave] = est
        if request.method == "POST":
            if est["estado"] in ("nuevo", "pausado", "error", "mismo"):
                if est["estado"] == "mismo" and request.args.get("auto"):
                    return jsonify({"estado": "mismo", "progreso": 0, "total": 0, "frases": []})
                est["estado"] = "en cola"
                est["desde"] = desde
                est["auto"] = bool(request.args.get("auto"))
                _cola_trans.append((ident, destino))
                _hay_trans.set()
            elif est["estado"] != "listo":
                est["saltar"] = desde
        n = request.args.get("n", 0, type=int)
        return jsonify({"estado": est["estado"], "progreso": round(est["progreso"], 3), "idioma": est.get("idioma"),
                        "sin_traducir": est.get("sin_traducir", False),
                        "error": est.get("error"), "total": len(est["frases"]),
                        "frases": est["frases"][n:] if n <= len(est["frases"]) else est["frases"]})


@app.get("/api/subweb")
def api_subweb():
    u, destino = request.args.get("u", ""), (request.args.get("a") or "")[:5]
    h = (urllib.parse.urlparse(u).hostname or "").lower()
    if not u.startswith(("http://", "https://")) or h in ("localhost", "127.0.0.1") or h.endswith(".local"):
        return "WEBVTT\n", 400, {"Content-Type": "text/vtt; charset=utf-8"}
    clave = ("web", u, destino)
    if clave not in cache_subs:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                crudo = r.read(8_000_000)
            try:
                texto = crudo.decode("utf-8")
            except UnicodeDecodeError:
                texto = crudo.decode("latin-1")
            v = srt_a_vtt(texto)
            if destino:
                try:
                    v = traducir_vtt(v, destino)
                except Exception:
                    return v, 200, {"Content-Type": "text/vtt; charset=utf-8", "X-Sub-Idioma": "?"}
            cache_subs[clave] = v
        except Exception as e:
            return "WEBVTT\n\nNOTE " + str(e)[:100], 502, {"Content-Type": "text/vtt; charset=utf-8"}
    return cache_subs[clave], 200, {"Content-Type": "text/vtt; charset=utf-8"}


@app.get("/api/sugerencias")
def api_sugerencias():
    """Autocompletado: primero tus búsquedas anteriores, luego sugerencias de YouTube."""
    q = (request.args.get("q") or "").strip()
    if not q:
        recientes = []
        for e in reversed(perfil["eventos"]):
            if e["tipo"] == "busqueda" and e["q"] not in recientes:
                recientes.append(e["q"])
            if len(recientes) >= 8:
                break
        return jsonify([{"texto": r, "propia": True} for r in recientes])
    ql = q.lower()
    propias = []
    for e in reversed(perfil["eventos"]):
        if e["tipo"] == "busqueda" and ql in e["q"].lower() and e["q"] not in propias:
            propias.append(e["q"])
    propias += [s["nombre"] for s in perfil["siguiendo"] if ql in s["nombre"].lower() and s["nombre"] not in propias]
    for h in perfil["historial"]:
        for t_ in (h.get("canal") or "",):
            if t_ and t_.lower().startswith(ql) and t_ not in propias:
                propias.append(t_)
    if perfil["config"].get("cuenta"):
        hit = cache.get(("f", "historial", 60))
        if hit:
            for v in hit[1]:
                c = v.get("canal") or ""
                if c and ql in c.lower() and c not in propias:
                    propias.append(c)
        else:
            HiloConCuenta(target=lambda: _silencio(lambda: feed_cuenta("historial", 60)), daemon=True).start()
    externas = []
    try:
        url = ("https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl="
               + perfil["config"].get("idioma", "es") + "&q=" + urllib.parse.quote(q))
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=4) as r:
            externas = json.loads(r.read().decode("utf-8", "ignore"))[1]
    except Exception:
        pass
    vistos, out = set(), []
    for t, prop in [(t, True) for t in propias[:4]] + [(t, False) for t in externas]:
        if t.lower() not in vistos:
            vistos.add(t.lower()); out.append({"texto": t, "propia": prop})
    return jsonify(out[:10])


def _silencio(fn):
    try:
        fn()
    except Exception:
        pass


@app.get("/api/inicio")
def api_inicio():
    if request.args.get("nuevo"):
        cache_inicio.clear(); ultimo_inicio.clear()
    hit = cache_inicio.get("x")
    if not hit or time.time() - hit[0] > 1200:
        previo = None if request.args.get("nuevo") else ultimo_inicio.get("x")
        if previo and time.time() - previo[0] < 43200:      # ya hay uno: se muestra ese al instante y se arma otro por detrás
            if time.time() - previo[0] > 240 and not ultimo_inicio.get("armando"):
                ultimo_inicio["armando"] = True

                def otro():
                    try:
                        cache_inicio["x"] = ultimo_inicio["x"] = (time.time(), armar_inicio())
                    finally:
                        ultimo_inicio["armando"] = False
                HiloConCuenta(target=otro, daemon=True).start()
            ocultos, d = set(perfil["ocultos"]), previo[1]          # lo que ocultó después de armarse tampoco sale
            if ocultos:
                limpia = lambda l: [dict(e, videos=[v for v in e["videos"] if v["id"] not in ocultos]) for e in l]
                d = dict(d, estantes=limpia(d["estantes"]), mas=dict(d["mas"], grupos=limpia(d["mas"]["grupos"])),
                         destacado=d["destacado"] if (d["destacado"] or {}).get("id") not in ocultos else None)
            return jsonify(d)
        hit = (time.time(), armar_inicio())
        cache_inicio["x"] = ultimo_inicio["x"] = hit
    return jsonify(hit[1])


@app.get("/api/canal")
def api_canal():
    nombre, url = request.args.get("nombre", ""), request.args.get("url") or None
    if not url:
        s = next((s for s in perfil["siguiendo"] if s["nombre"] == nombre), None)
        url = s and s.get("canal_url")
    try:
        return jsonify(videos_canal(nombre, url, 30))
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 500


def _lista_tab(url, n=60):
    """Las playlists o lanzamientos de una pestaña del canal, como 'álbumes' que se abren aquí mismo."""
    opts = opciones_base()
    opts.update({"skip_download": True, "extract_flat": True, "playlistend": n})
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(url, download=False)
    out = []
    for e in (info or {}).get("entries") or []:
        lid = e.get("id") or ""
        if not lid or len(lid) == 11:
            continue
        fotos = [x for x in (e.get("thumbnails") or []) if x.get("url")]
        foto = max(fotos, key=lambda x: x.get("width") or 0)["url"] if fotos else None
        purl = f"https://www.youtube.com/playlist?list={lid}"
        out.append({"id": "yt-" + base64.urlsafe_b64encode(purl.encode()).decode().rstrip("="),
                    "lista": lid, "titulo": e.get("title") or lid, "portada": foto,
                    "pistas": e.get("playlist_count") or 0, "anio": "", "genero": "", "fuente": "youtube",
                    "favoritos": lid.startswith(("FL", "LL"))})
    return out, info or {}


def canal_completo(nombre, url):
    """Todo lo de un canal, como en YouTube pero más completo: foto, suscriptores, descripción,
    videos, en vivo, playlists que armó (y sus favoritos) y lanzamientos."""
    videos = videos_canal(nombre, url, 60)
    if not url:
        url = next((v.get("canal_url") for v in videos if v.get("canal_url") and
                    (v.get("canal") or "").lower() in _nombres_canal(nombre)), None)
    r = {"nombre": nombre, "url": url, "videos": videos, "envivo": [], "playlists": [], "lanzamientos": [],
         "foto": None, "banner": None, "suscriptores": None, "descripcion": ""}
    if not url or "youtube.com" not in url:
        return r
    base = url.rstrip("/")

    def info_pl():
        return _lista_tab(base + "/playlists", 100)

    def lanz():
        return _lista_tab(base + "/releases", 100)[0]

    def vivo():
        return extraer(base + "/streams", n=30)

    with ThreadPoolExecutor(max_workers=3) as ex:
        fp, fl, fv = ex.submit(info_pl), ex.submit(lanz), ex.submit(vivo)
        try:
            pls, info = fp.result()
            for pl in pls:
                pl["artista"] = nombre
                if pl["favoritos"]:
                    pl["titulo"] = "Sus favoritos (lo que le gustó)"
            r["playlists"] = sorted(pls, key=lambda x: not x["favoritos"])
            fotos = info.get("thumbnails") or []
            av = next((x["url"] for x in fotos if x.get("id") == "avatar_uncropped"), None) or \
                next((x["url"] for x in fotos if x.get("width") and x.get("width") == x.get("height")), None)
            r["foto"] = av
            r["banner"] = next((x["url"] for x in fotos if x.get("id") == "banner_uncropped"), None)
            r["suscriptores"] = info.get("channel_follower_count")
            r["descripcion"] = (info.get("description") or "")[:1500]
        except Exception:
            pass
        try:
            r["lanzamientos"] = [dict(x, artista=nombre) for x in fl.result()]
        except Exception:
            pass
        try:
            r["envivo"] = fv.result()
        except Exception:
            pass
    return r


@app.get("/api/canal/todo")
def api_canal_todo():
    nombre, url = request.args.get("nombre", ""), request.args.get("url") or None
    if not url:
        s = next((s for s in perfil["siguiendo"] if s["nombre"] == nombre), None)
        url = s and s.get("canal_url")
    if not url:
        url = _url_de_video(request.args.get("vid"), nombre)
    try:
        return jsonify(con_cache(("ct", nombre.lower(), url or ""), lambda: canal_completo(nombre, url), ttl=3600))
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 500


@app.get("/api/canal/mas")
def api_canal_mas():
    """Más videos del canal (para 'Cargar más')."""
    nombre, url = request.args.get("nombre", ""), request.args.get("url") or None
    if not url:
        url = _url_de_video(request.args.get("vid"), nombre)
    n = max(60, min(600, int(request.args.get("n") or 120)))
    try:
        return jsonify(videos_canal(nombre, url, n))
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 500


# ---- Llevar a YouTube lo que haces en YOTENGO: el like (y quitarlo) y lo que ves (historial y vista).
# Usa la sesión de Chrome de quien está usando YOTENGO, igual que al reproducir. Corre en segundo plano:
# si YouTube no responde, YOTENGO sigue igual. El resultado de lo último queda en /api/youtube/estado.
_yt_sesiones = {}                 # cuenta -> (momento, YoutubeDL, extractor, ytcfg)
_lock_yts = threading.Lock()
_yt_enviados = {}                 # (cuenta, id, etapa) -> momento en que se avisó a YouTube
_yt_estado = []                   # últimos resultados, para revisar


def _anotar_yt(que, vid, ok, detalle=""):
    _yt_estado.insert(0, {"t": round(time.time()), "cuenta": cuenta_de_hilo(), "que": que, "id": vid,
                          "ok": ok, "detalle": str(detalle)[:300]})
    del _yt_estado[40:]


def _sesion_youtube(renovar=False):
    """Extractor de YouTube con las cookies de la cuenta de quien pregunta (se guarda 30 min por cuenta)."""
    if getattr(_hilo, "identificando", False) or not perfil["config"].get("cuenta"):
        return None
    cuenta = cuenta_de_hilo()
    with _lock_yts:
        s = _yt_sesiones.get(cuenta)
        if s and not renovar and time.time() - s[0] < 1800:
            return s
        y = yt_dlp.YoutubeDL(opciones_base(con_cuenta=True))
        ie = y.get_info_extractor("Youtube")
        ie.initialize()
        if not ie.is_authenticated:
            raise Exception("Chrome no tiene tu cuenta abierta en este perfil")
        ytcfg = ie._download_ytcfg("web", "yotengo") or {}
        s = (time.time(), y, ie, ytcfg)
        _yt_sesiones[cuenta] = s
        return s


def _api_youtube(ep, consulta, vid):
    ultimo = None
    for renovar in (False, True):           # si falla, se reintenta una vez con cookies recién leídas
        try:
            s = _sesion_youtube(renovar)
            if not s:
                raise Exception("sin cuenta")
            _, _, ie, ytcfg = s
            return ie, ie._call_api(ep, consulta, vid, context=ie._extract_context(ytcfg),
                                    headers=ie.generate_api_headers(ytcfg=ytcfg), note=False)
        except Exception as e:
            ultimo = e
            if str(e) == "sin cuenta":
                break
    raise ultimo


def like_en_youtube(vid, poner):
    if not re.fullmatch(r"[\w-]{11}", vid or ""):
        return
    ep = "like/like" if poner else "like/removelike"
    try:
        _api_youtube(ep, {"target": {"videoId": vid}}, vid)
        _anotar_yt("like" if poner else "quitar like", vid, True)
    except Exception as e:
        _anotar_yt("like" if poner else "quitar like", vid, False, e)


# Cuando YOTENGO lee un video con la cuenta, YouTube le da los enlaces con los que su reproductor avisa
# "esto se vio". yt-dlp los usaría para marcarlo visto entero al instante; aquí solo se guardan, y se
# usan cuando de verdad lo ves (con los segundos reales).
from yt_dlp.extractor.youtube import YoutubeIE as _YoutubeIE
_seguimiento = {}                 # (cuenta, id) -> (momento, {llave: url})


def _guardar_seguimiento(self, video_id, player_responses):
    for pr in player_responses or []:
        t = (pr or {}).get("playbackTracking") or {}
        urls = {k: (t.get(k) or {}).get("baseUrl") for k in ("videostatsPlaybackUrl", "videostatsWatchtimeUrl")}
        if all(urls.values()):
            _seguimiento[(cuenta_de_hilo(), video_id)] = (time.time(), urls)
            if len(_seguimiento) > 2000:
                for k in sorted(_seguimiento, key=lambda k: _seguimiento[k][0])[:500]:
                    _seguimiento.pop(k, None)
            return


_YoutubeIE._mark_watched = _guardar_seguimiento


def _enlaces_vista(vid):
    hit = _seguimiento.get((cuenta_de_hilo(), vid))
    if hit and time.time() - hit[0] < 5 * 3600:
        return hit[1]
    # no está (YOTENGO se reinició, o sonó por el respaldo sin cuenta): se vuelve a leer con la cuenta
    opts = opciones_base(con_cuenta=True)
    opts.update({"noplaylist": True, "skip_download": True, "ignore_no_formats_error": True})
    with yt_dlp.YoutubeDL(opts) as y:
        y.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False, process=False)
    hit = _seguimiento.get((cuenta_de_hilo(), vid))
    if not hit:
        raise Exception("No llegaron los enlaces de la vista")
    return hit[1]


def visto_en_youtube(vid, seg, dur):
    """Le avisa a YouTube que viste el video hasta `seg`: entra al historial (con su barra) y cuenta la vista."""
    try:
        enlaces = _enlaces_vista(vid)
        s = _sesion_youtube()
        if not s:
            raise Exception("sin cuenta")
        ie = s[2]
        cpn = "".join(random.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_")
                      for _ in range(16))
        largo = float(dur or seg or 1)
        cmt = f"{min(seg, largo):.1f}"
        for llave, completo in (("videostatsPlaybackUrl", False), ("videostatsWatchtimeUrl", True)):
            url = enlaces[llave]
            u = urllib.parse.urlparse(url)
            qs = urllib.parse.parse_qs(u.query)
            qs.update({"ver": ["2"], "cpn": [cpn], "cmt": [cmt], "el": ["detailpage"]})
            if completo:
                qs.update({"st": ["0"], "et": [cmt]})
            ie._download_webpage(urllib.parse.urlunparse(u._replace(query=urllib.parse.urlencode(qs, True))),
                                 vid, note=False, errnote=False, fatal=True)
        _anotar_yt("visto", vid, True, f"{cmt} s de {largo:.0f}")
    except Exception as e:
        _anotar_yt("visto", vid, False, e)


def quizas_visto_en_youtube(vid, seg, dur):
    """Se avisa dos veces por video: a los 30 s (o la mitad si es corto) y cuando lo terminas."""
    if not re.fullmatch(r"[\w-]{11}", vid or "") or not perfil["config"].get("youtube_sincronizar", True):
        return
    umbral = min(30.0, (dur or 60) * 0.5)
    etapa = "fin" if dur and seg >= 0.9 * dur else "30" if seg >= umbral else None
    if not etapa:
        return
    clave = (cuenta_de_hilo(), vid, etapa)
    if time.time() - _yt_enviados.get(clave, 0) < 6 * 3600:
        return
    _yt_enviados[clave] = time.time()
    HiloConCuenta(target=visto_en_youtube, args=(vid, seg, dur), daemon=True).start()


@app.get("/api/youtube/estado")
def api_youtube_estado():
    return jsonify(sincronizar=perfil["config"].get("youtube_sincronizar", True), ultimos=_yt_estado)


@app.post("/api/like")
def api_like():
    d = request.get_json(force=True)
    with lock:
        ya = next((l for l in perfil["likes"] if l["id"] == d["id"]), None)
        if ya:
            perfil["likes"].remove(ya)
        else:
            perfil["likes"].insert(0, ficha(d))
        guardar()
    if not ya:
        registrar("like", id=d["id"], titulo=d.get("titulo"), canal=d.get("canal"))
    if perfil["config"].get("youtube_sincronizar", True):
        HiloConCuenta(target=like_en_youtube, args=(d["id"], not ya), daemon=True).start()
    cache_inicio.clear()
    return jsonify(like=not ya)


@app.post("/api/seguir")
def api_seguir():
    d = request.get_json(force=True)
    nombre = (d.get("canal") or "").strip()
    with lock:
        ya = next((s for s in perfil["siguiendo"] if s["nombre"] == nombre), None)
        if ya:
            perfil["siguiendo"].remove(ya)
        elif nombre:
            perfil["siguiendo"].insert(0, {"nombre": nombre, "canal_url": d.get("canal_url")})
        guardar()
    cache_inicio.clear()
    # "suscrito": el canal que YOTENGO suscribió al seguirlo; los que ya seguías de antes no lo traen y no se tocan
    return jsonify(siguiendo=not ya, lista=perfil["siguiendo"], suscrito=(ya or {}).get("yt"))


_lock_sub = threading.Lock()      # de a una: si tocas Seguir dos veces rápido, gana lo último


def _id_canal(nombre, url, vid):
    """El id UC… del canal que se sigue. Si no se sabe con certeza cuál es, None: no se adivina por el nombre."""
    if url and "soundcloud.com" in url:
        return None
    for u in (lambda: url, lambda: _url_de_video(vid, nombre)):
        u = u() or ""
        m = re.search(r"youtube\.com/channel/(UC[\w-]{22})(?![\w-])", u)
        if m:
            return m.group(1)
        if re.match(r"https?://(www\.|music\.)?youtube\.com/(@|c/|user/)", u):
            opts = opciones_base()
            opts.update({"skip_download": True, "extract_flat": True, "playlist_items": "0"})
            with yt_dlp.YoutubeDL(opts) as y:
                c = (y.extract_info(u, download=False) or {}).get("channel_id") or ""
            if re.fullmatch(r"UC[\w-]{22}", c):
                return c
    return None


def suscribir_en_youtube(cid, poner):
    ep = "subscription/subscribe" if poner else "subscription/unsubscribe"
    que = "suscribir" if poner else "quitar suscripción"
    try:
        _api_youtube(ep, {"channelIds": [cid]}, cid)
        _anotar_yt(que, cid, True)
        return True
    except Exception as e:
        _anotar_yt(que, cid, False, e)
        return False


@app.post("/api/suscribir")
def api_suscribir():
    """Lleva a la cuenta de YouTube lo que acaba de hacer el botón Seguir."""
    d = request.get_json(force=True) or {}
    nombre, poner = (d.get("canal") or "").strip(), bool(d.get("poner"))
    if (not perfil["config"].get("youtube_sincronizar", True) or not perfil["config"].get("cuenta")
            or getattr(_hilo, "identificando", False)):
        return jsonify(ok=None)

    def seguido():
        return next((s for s in perfil["siguiendo"] if s["nombre"] == nombre), None)

    with _lock_sub:
        if bool(seguido()) != poner:                  # ya cambiaste de idea
            return jsonify(ok=None)
        if not poner:
            cid = d.get("id") or ""
            if not re.fullmatch(r"UC[\w-]{22}", cid):
                return jsonify(ok=None)
            return jsonify(ok=suscribir_en_youtube(cid, False))
        if "soundcloud.com" in (d.get("canal_url") or ""):
            return jsonify(ok=None)
        try:
            cid = _id_canal(nombre, d.get("canal_url"), d.get("vid"))
        except Exception as e:
            _anotar_yt("suscribir", nombre, False, e)
            cid = None
        if not cid or not suscribir_en_youtube(cid, True):
            return jsonify(ok=False)
        with lock:
            s = seguido()
            if s:
                s["yt"] = cid
                guardar()
        if not s:                                     # dejaste de seguirlo mientras se suscribía
            suscribir_en_youtube(cid, False)
        return jsonify(ok=True)


def resumen_vistos():
    """{id: [segundos vistos, duración]} de lo que ya viste; lo del historial sin dato cuenta como visto entero."""
    v = {k: [round(x[0]), round(x[1] or 0)] for k, x in perfil["vistos"].items()}
    for h in perfil["historial"]:
        if h.get("id") and h["id"] not in v:
            v[h["id"]] = [-1, round(h.get("duracion") or 0)]       # -1 = lo viste, pero no se sabe hasta dónde
    return v


@app.post("/api/visto")
def api_visto():
    """Hasta dónde viste un video (se guarda cada pocos segundos mientras se reproduce)."""
    d = request.get_json(force=True) or {}
    vid = d.get("id")
    if not vid:
        return jsonify(ok=False)
    seg, dur = float(d.get("p") or 0), float(d.get("d") or 0)
    with lock:
        vistos = perfil["vistos"]
        ant = vistos.get(vid)
        # si ya lo terminaste antes, no se pierde aunque lo vuelvas a empezar
        if ant and dur and ant[0] >= 0.95 * (ant[1] or dur) and seg < ant[0]:
            seg = ant[0]
        vistos[vid] = [seg, dur, time.time()]
        if len(vistos) > 3000:
            for k in sorted(vistos, key=lambda k: vistos[k][2])[: len(vistos) - 3000]:
                vistos.pop(k, None)
        guardar()
    quizas_visto_en_youtube(vid, float(d.get("p") or 0), dur)
    return jsonify(ok=True)


@app.post("/api/evento")
def api_evento():
    d = request.get_json(force=True)
    tipo = d.get("tipo")
    if tipo == "ocultar":
        with lock:
            perfil["ocultos"].append(d["id"]); guardar()
        registrar("ocultar", id=d["id"], titulo=d.get("titulo"), canal=d.get("canal"))
    elif tipo == "reproducir":
        with lock:
            perfil["historial"] = [h for h in perfil["historial"] if h["id"] != d["id"]]
            perfil["historial"].insert(0, dict(ficha(d), t=time.time()))
            perfil["historial"] = perfil["historial"][:300]
            guardar()
        registrar("reproducir", id=d.get("id"), titulo=d.get("titulo"), canal=d.get("canal"))
    return jsonify(ok=True)


@app.get("/api/mio/<nombre>")
def api_mio(nombre):
    if nombre == "historial":
        return jsonify(perfil["historial"])
    if nombre == "likes":
        return jsonify(perfil["likes"])
    return jsonify([])


# ------------------------------------------------------------------ playlists
def resumen_playlists():
    return [{"id": l["id"], "nombre": l["nombre"], "total": len(l["videos"]),
             "portada": l["videos"][0]["miniatura"] if l["videos"] else None,
             "ids": [v["id"] for v in l["videos"]]} for l in perfil["playlists"]]


def buscar_playlist(pid):
    return next((l for l in perfil["playlists"] if l["id"] == pid), None)


@app.get("/api/playlists")
def api_playlists():
    return jsonify(resumen_playlists())


@app.get("/api/playlists/<pid>")
def api_playlist(pid):
    l = buscar_playlist(pid)
    return (jsonify(l), 200) if l else (jsonify({"error": "no existe"}), 404)


# ------------------------------------------------------------------ la Biblioteca suena: los archivos descargados
# Cada archivo de la carpeta de descargas es una canción más. Su id es "loc:" y 12 letras que salen de su ruta.
_locales = {"por_id": {}, "leidos": {}, "listos": []}      # leidos: ruta -> (fecha, datos), para no abrirlos dos veces
_locales_candado = threading.Lock()
_AUDIOS = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".mp4": "audio/mp4", ".webm": "audio/webm"}


def _leer_local(p, rel):
    """Título, artista, disco, número y duración que el archivo trae por dentro; si no trae, salen de su nombre."""
    d = {"titulo": "", "artista": "", "disco": "", "de": "", "n": 0, "dur": 0}
    try:
        from mutagen import File
        f = File(str(p))
        g = (f.tags if f is not None else None) or {}

        def uno(*claves):
            for c in claves:
                v = g.get(c)
                if v:
                    v = getattr(v, "text", v)
                    v = v[0] if isinstance(v, (list, tuple)) else v
                    return ("/".join(map(str, v)) if isinstance(v, tuple) else str(v)).strip()
            return ""
        d.update(titulo=uno("TIT2", "\xa9nam"), artista=uno("TPE1", "\xa9ART"), disco=uno("TALB", "\xa9alb"), de=uno("TPE2", "aART"),
                 n=int((re.match(r"\d+", uno("TRCK", "trkn")) or [0])[0]), dur=int(getattr(f.info, "length", 0) or 0) if f is not None else 0)
    except Exception:
        pass
    nombre = re.match(r"(?:(\d{1,3})\s*[-.]\s*)?(.+)$", p.stem)
    d["titulo"] = d["titulo"] or nombre[2]
    d["n"] = d["n"] or int(nombre[1] or 0)
    h = hashlib.sha1(rel.encode("utf-8", "surrogatepass")).hexdigest()[:12]
    return {"id": "loc:" + h, "titulo": d["titulo"], "canal": re.sub(r"\s*-\s*Topic$", "", d["artista"]), "canal_url": None, "duracion": d["dur"] or None,
            "vistas": None, "miniatura": f"/api/archivo/{h}/portada", "_n": d["n"], "_disco": d["disco"], "_de": d["de"]}


def _repasar_locales():
    """Mira la carpeta y lee solo los archivos nuevos o cambiados. Devuelve las carpetas con sus canciones."""
    with _locales_candado:
        leidos, por_id, carpetas = _locales["leidos"], {}, {}
        for p in DOWNLOAD_DIR.rglob("*.*"):
            if p.suffix.lower() not in _AUDIOS or p.name.startswith("."):
                continue
            try:
                fecha = p.stat().st_mtime
            except OSError:
                continue
            rel = p.relative_to(DOWNLOAD_DIR).as_posix()
            ya = leidos.get(rel)
            if not ya or ya[0] != fecha:
                ya = leidos[rel] = (fecha, _leer_local(p, rel))
            v = ya[1]
            por_id[v["id"][4:]] = p
            carpetas.setdefault(rel.rpartition("/")[0], []).append((v["_n"] or 999, rel, fecha, v))
        _locales["por_id"] = por_id
    out = []
    for c, vs in carpetas.items():
        vs.sort(key=(lambda x: -x[2]) if not c else (lambda x: x[:2]))        # sueltas: la más nueva primero; discos: en su orden
        datos = [x[3] for x in vs]
        discos, de = {v["_disco"] for v in datos}, {v["_de"] or v["canal"] for v in datos}
        lista = len(discos) > 1                                               # una playlist bajada: cada canción es de otro disco
        out.append({"id": "mac:" + (hashlib.sha1(c.encode("utf-8", "surrogatepass")).hexdigest()[:10] if c else "sueltas"),
                    "nombre": "" if not c else c.rpartition("/")[2] if lista else (next(iter(discos)) or c.rpartition("/")[2]),
                    "artista": next(iter(de)) if c and not lista and len(de) == 1 else "", "fecha": max(x[2] for x in vs),
                    "portada": datos[0]["miniatura"], "videos": [{k: v for k, v in x.items() if k[0] != "_"} for x in datos]})
    out.sort(key=lambda x: -x["fecha"])
    return out


def _archivo_local(vid):
    """El archivo de una canción de la Biblioteca (o nada, si el id es de otra parte)."""
    m = re.fullmatch(r"(?:loc[:-])?([0-9a-f]{12})", vid or "")
    if not m or not (vid[:3] == "loc" or len(vid) == 12):
        return None
    p = _locales["por_id"].get(m[1])
    if not p or not p.exists():
        _repasar_locales()
        p = _locales["por_id"].get(m[1])
    return p if p and p.exists() else None


@app.get("/api/archivos")
def api_archivos():
    return jsonify(_repasar_locales())


@app.get("/api/archivo/<h>")
def api_archivo(h):
    p = _archivo_local(h)
    if not p:
        return jsonify({"error": "no está"}), 404
    r = send_file(p, mimetype=_AUDIOS[p.suffix.lower()], conditional=True, max_age=0)
    r.headers["Accept-Ranges"] = "bytes"
    return r


@app.get("/api/archivo/<h>/portada")
def api_archivo_portada(h):
    """La carátula que trae el archivo por dentro; si no trae, la de su carpeta."""
    p = _archivo_local(h)
    foto = tipo = None
    if p:
        try:
            from mutagen import File
            g = (File(str(p)) or {}).tags or {}
            pic = next((g[k] for k in g.keys() if str(k).startswith("APIC")), None)
            if pic is not None:
                foto, tipo = pic.data, pic.mime
            elif g.get("covr"):
                foto, tipo = bytes(g["covr"][0]), "image/png" if getattr(g["covr"][0], "imageformat", 13) == 14 else "image/jpeg"
        except Exception:
            pass
        if not foto and (p.parent / "cover.jpg").exists() and p.parent != DOWNLOAD_DIR:
            foto, tipo = (p.parent / "cover.jpg").read_bytes(), "image/jpeg"
    if not foto:
        return Response(status=404)
    r = Response(foto, mimetype=tipo if (tipo or "").startswith("image/") else "image/jpeg")
    r.headers["Cache-Control"] = "private, max-age=604800"
    return r


@app.get("/api/vinilos/buscar")
def api_vinilos_buscar():
    """Busca una canción en todo lo suyo: me gusta, playlists, Biblioteca e historial. Dice en qué lista está y en qué puesto."""
    palabras = _plano(request.args.get("q")).split()
    if not palabras:
        return jsonify([])
    listas = [("likes", "", perfil["likes"])] + [(l["id"], l["nombre"], l.get("videos") or []) for l in perfil["playlists"]]
    listas += [(c["id"], c["nombre"], c["videos"]) for c in _repasar_locales()] + [("historial", "", perfil["historial"])]
    out, vistos = [], set()
    for lid, nombre, vs in listas:
        for k, v in enumerate(vs):
            if v.get("id") in vistos:
                continue
            x = _plano(f'{v.get("titulo") or ""} {v.get("canal") or ""}')
            if all(w in x for w in palabras):
                vistos.add(v.get("id"))
                out.append({"l": lid, "nombre": nombre, "k": k, "v": ficha(v), "p": 0 if re.search(r"\b" + re.escape(palabras[0]), x) else 1})
    out.sort(key=lambda r: r["p"])
    return jsonify(out[:120])


# ------------------------------------------------------------------ vinilos: la pared de discos y el tocadiscos
# Cada playlist es un disco y sus surcos salen del espectro de cada canción. Aquí solo se lee lo que ya está
# calculado en ondas/: nunca se manda a calcular nada, para no bajar cientos de canciones de golpe.
_surcos = {}                     # vid -> (fecha del archivo, surco resumido, cuánto bajo lleva)
POR_DISCO, POR_LADO = 26, 16     # hasta 26 canciones caben en un disco; las listas más largas van por lados


def _onda_guardada(vid):
    vid = (vid or "").replace(":", "-")               # las de la Biblioteca son "loc:…"
    if not re.fullmatch(r"[\w-]{6,20}", vid):
        return None
    try:
        return json.loads((ONDAS_DIR / f"{vid}.3b.json").read_text())
    except (OSError, ValueError):
        return None


def _surco(vid, n=48):
    """Qué tan fuerte va la canción de principio a fin (n valores) y qué parte del tiempo lleva el bajo puesto."""
    try:
        fecha = (ONDAS_DIR / f"{(vid or '').replace(':', '-')}.3b.json").stat().st_mtime
    except (OSError, ValueError, TypeError):
        return None, None
    ya = _surcos.get(vid)
    if not ya or ya[0] != fecha:
        o = _onda_guardada(vid)
        if not o or not o.get("b"):
            return None, None
        largo = len(o["b"])
        fuerza = [o["b"][i] * 1.15 + o["m"][i] * .9 + o["a"][i] * .8 for i in range(largo)]
        orden = sorted(fuerza)
        bajo, alto = orden[int(largo * .03)] * .85, orden[int(largo * .965)] or 1
        fuerza = [min(1.0, max(0.0, (x - bajo) / ((alto - bajo) or 1))) for x in fuerza]
        trozos = [fuerza[int(i * largo / n): max(int(i * largo / n) + 1, int((i + 1) * largo / n))] for i in range(n)]
        dibujo = base64.b64encode(bytes(int(sum(t) / len(t) * 255) for t in trozos)).decode()
        tope = sorted(o["b"])[int(largo * .95)] or 1
        ya = _surcos[vid] = (fecha, dibujo, sum(1 for x in o["b"] if x > .45 * tope) / largo)
    return ya[1], ya[2]


def _disco(l):
    vs = l["videos"]
    n = len(vs)
    lados = 1 if n <= POR_DISCO else -(-n // POR_LADO)
    surcos = [_surco(v.get("id")) for v in vs[:-(-n // lados)]]
    bajos = [b for _, b in surcos if b is not None]
    return {"id": l["id"], "nombre": l["nombre"], "total": n, "lados": lados,
            "dur": sum(v.get("duracion") or 0 for v in vs), "sin_dur": sum(1 for v in vs if not v.get("duracion")),
            "c": [[v.get("duracion") or 0, s] for v, (s, _) in zip(vs, surcos)],
            "bajo": round(sum(bajos) / len(bajos) * 100) if surcos and len(bajos) * 2 >= len(surcos) else None}


@app.get("/api/vinilos")
def api_vinilos():
    discos = [_disco(l) for l in perfil["playlists"] if l["videos"]]
    if perfil["likes"]:
        discos.append(_disco({"id": "likes", "nombre": "likes", "videos": perfil["likes"]}))
    return jsonify(discos)


@app.get("/api/ondas")
def api_ondas():
    """Los espectros que ya existen, juntos y livianos: 3 bandas de 300 valores por canción."""
    out = {}
    for vid in (request.args.get("ids") or "").split(",")[:POR_DISCO]:
        o = _onda_guardada(vid)
        if o and o.get("b"):
            paso = len(o["b"]) / 300
            out[vid] = base64.b64encode(bytes(min(255, int(max(o[k][int(i * paso): max(int(i * paso) + 1, int((i + 1) * paso))]) * 255))
                                              for k in "bma" for i in range(300))).decode()
    return jsonify(out)


# ------------------------------------------------------------------ Descarga Pro (para el botón WAV)
# Si Descarga Pro está en la misma carpeta que YOTENGO (cosas varias/Descargador-pro), se abre sola cuando hace falta.
_dp_encontrada = [None]


def _es_dp(c):
    """¿Es la carpeta de Descarga Pro? Vale también «Descargador-pro 2», que es como la deja la Mac si ya había otra."""
    n = re.sub(r"[\s_-]+", "", c.name.lower())
    try:
        return n.startswith(("descargadorpro", "descargapro")) and (c / "app.py").is_file() and (c / "index.html").is_file()
    except OSError:
        return False


def _carpeta_dp():
    """Busca la carpeta de Descarga Pro: al lado de YOTENGO, más arriba, o en Documentos/Escritorio/Descargas."""
    if _dp_encontrada[0] and (_dp_encontrada[0] / "app.py").exists():
        return _dp_encontrada[0]
    casa = Path.home()
    halladas = []
    for b, niveles in ((BASE.parent, 1), (BASE.parent.parent, 1), (BASE.parent.parent.parent, 1),
                       (casa / "Documents", 4), (casa / "Desktop", 4), (casa / "Downloads", 3)):
        for n in range(niveles):
            try:
                halladas += [c for c in b.glob("*/" * n + "[Dd]escarga*") if _es_dp(c)]
            except OSError:      # la Mac no dio permiso para esa carpeta: se sigue con las demás
                pass
        # Primero la que ya se abrió alguna vez (tiene su Python instalado): es la que puede arrancar sola
        lista = next((c for c in halladas if (c / ".venv/bin/python").exists()), None)
        if lista:
            _dp_encontrada[0] = lista
            return lista
    return halladas[0] if halladas else None


def _dp_corriendo():
    try:
        urllib.request.urlopen("http://127.0.0.1:8765/manifest.json", timeout=1.5).read(10)
        return True
    except Exception:
        return False


@app.get("/api/descargapro")
def api_dp_estado():
    corriendo = _dp_corriendo()      # si está abierta, el botón sale aunque no se encuentre su carpeta
    return jsonify(instalada=corriendo or bool(_carpeta_dp()), corriendo=corriendo)


def _app_dp():
    """La app instalada de Descarga Pro (Chrome la guarda en ~/Applications/Chrome Apps): su id y su perfil."""
    import plistlib
    raiz = Path.home() / "Applications" / "Chrome Apps.localized"
    for app_ in sorted(raiz.glob("*.app")) if raiz.exists() else []:
        if not re.search(r"descarga", app_.name, re.I):
            continue
        try:
            with open(app_ / "Contents" / "Info.plist", "rb") as f:
                i = plistlib.load(f)
        except Exception:
            continue
        aid = i.get("CrAppModeShortcutID")
        if aid:
            # El Info.plist no siempre dice en qué perfil está instalada: se busca el perfil que la tiene
            perfil = i.get("CrAppModeProfileDir")
            chrome_dir = Path.home() / "Library" / "Application Support" / "Google" / "Chrome"
            if not perfil or not (chrome_dir / perfil / "Web Applications" / "Manifest Resources" / aid).exists():
                perfil = next((d.name for d in sorted(chrome_dir.glob("*"))
                               if (d / "Web Applications" / "Manifest Resources" / aid).exists()), None)
            if not perfil:
                continue
            return {"id": aid, "perfil": perfil, "ruta": str(app_)}
    return None


def _abrir_en_app_dp(url):
    """Abre la descarga en una ventana nueva de la APP Descarga Pro (no en una pestaña de Chrome)."""
    a = _app_dp()
    chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if not a or not chrome.exists() or not url.startswith("http://127.0.0.1:8765/"):
        return False
    try:
        subprocess.Popen([str(chrome), f"--profile-directory={a['perfil']}", f"--app-id={a['id']}",
                          f"--app-launch-url-for-shortcuts-menu-item={url}"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except Exception:
        return False





@app.post("/api/descargapro/abrir")
def api_dp_abrir():
    destino = (request.get_json(silent=True) or {}).get("url") or ""
    if _dp_corriendo():
        return jsonify(ok=True, app=bool(destino) and _abrir_en_app_dp(destino))
    c = _carpeta_dp()
    if not c:
        return jsonify(ok=False, error="no_instalada")
    py = next((p for p in (c / ".venv/bin/python", c / ".venv/bin/python3") if p.exists()), None)
    if not py:
        return jsonify(ok=False, error="sin_python")
    subprocess.Popen([str(py), "app.py", "--sin-navegador"], cwd=str(c), stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(40):
        time.sleep(0.5)
        if _dp_corriendo():
            return jsonify(ok=True, app=bool(destino) and _abrir_en_app_dp(destino))
    return jsonify(ok=False, error="no_arranco")


# ------------------------------------------------------------------ compartir entre cuentas de YOTENGO
def _nombre_cuenta(clave):
    """'chrome:Profile 4' -> 'Ana' (el nombre del perfil de Chrome)."""
    _, _, info = perfiles_nav()
    carpeta = clave.split(":", 1)[-1]
    p = info.get(carpeta) or {}
    return p.get("name") or p.get("gaia_given_name") or carpeta


@app.get("/api/companeros")
def api_companeros():
    """Las otras cuentas de esta Mac a las que se les puede mandar algo (todos los perfiles de Chrome)."""
    nav, _, info = perfiles_nav()
    yo = cuenta_de_hilo()
    lista = [{"clave": f"{nav}:{d}", "nombre": p.get("name") or d, "email": p.get("user_name") or ""}
             for d, p in info.items() if f"{nav}:{d}" != yo]
    lista.sort(key=lambda x: x["nombre"].lower())
    return jsonify(lista)


@app.post("/api/compartir")
def api_compartir():
    d = request.get_json(force=True) or {}
    para = d.get("para") or ""
    if not para or para == cuenta_de_hilo() or para.startswith("identificando:"):
        return jsonify(error="para"), 400
    item = {"id": uuid.uuid4().hex[:10], "t": time.time(), "de": _nombre_cuenta(cuenta_de_hilo()), "nuevo": True}
    if d.get("video") and d["video"].get("id"):
        item.update(tipo="video", video=ficha(d["video"]))
    elif d.get("playlist") and d["playlist"].get("videos"):
        pl = d["playlist"]
        item.update(tipo="playlist", playlist={"nombre": (pl.get("nombre") or "Playlist")[:80],
                                                "videos": [ficha(v) for v in pl["videos"] if v.get("id")][:500]})
    else:
        return jsonify(error="nada"), 400
    with lock:
        destino = dict.setdefault(perfil, "cuentas", {}).setdefault(para, {})
        lst = destino.setdefault("recibidos", [])
        lst.insert(0, item)
        del lst[200:]
        guardar()
    return jsonify(ok=True, nombre=_nombre_cuenta(para))


@app.get("/api/recibidos")
def api_recibidos():
    return jsonify(perfil["recibidos"])


@app.post("/api/recibidos/leidos")
def api_recibidos_leidos():
    with lock:
        for r in perfil["recibidos"]:
            r["nuevo"] = False
        guardar()
    return jsonify(ok=True)


@app.post("/api/recibidos/quitar")
def api_recibidos_quitar():
    rid = (request.get_json(force=True) or {}).get("id")
    with lock:
        perfil["recibidos"] = [r for r in perfil["recibidos"] if r.get("id") != rid]
        guardar()
    return jsonify(ok=True)


@app.post("/api/playlists")
def api_crear_playlist():
    d = request.get_json(force=True)
    nombre = (d.get("nombre") or "").strip()[:80] or "Mi playlist"
    l = {"id": uuid.uuid4().hex[:10], "nombre": nombre, "creada": time.time(),
         "videos": [ficha(v) for v in d.get("videos") or [] if v.get("id")]}
    with lock:
        perfil["playlists"].insert(0, l)
        guardar()
    return jsonify({"playlist": l, "lista": resumen_playlists()})


def id_lista(url):
    m = re.search(r"[?&]list=([A-Za-z0-9_-]+)", url or "")
    return m.group(1) if m else (url if re.fullmatch(r"(PL|OLAK5uy_|RD|LL|FL|UU)[A-Za-z0-9_-]+", url or "") else None)


@app.post("/api/playlists/importar")
def api_importar_playlist():
    """Crea aquí una copia de una playlist de YouTube o YouTube Music."""
    d = request.get_json(force=True)
    lid = id_lista((d.get("url") or "").strip())
    if not lid:
        return jsonify({"error": "enlace"}), 400
    origen = f"https://www.youtube.com/playlist?list={lid}"
    ya = next((x for x in perfil["playlists"] if x.get("origen") == origen), None)
    if ya:                                    # ya la importaste: no se crea otra igual
        return jsonify({"existe": ya["id"], "nombre": ya["nombre"]})
    try:
        opts = opciones_base(con_cuenta=True)
        opts.update({"skip_download": True, "extract_flat": "in_playlist", "playlistend": 1000})
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(f"https://www.youtube.com/playlist?list={lid}", download=False)
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502
    vids = [v for v in normalizar(info) if v["titulo"] not in ("[Private video]", "[Deleted video]")]
    if not vids:
        return jsonify({"error": "vacia"}), 404
    nombre = (d.get("nombre") or info.get("title") or "Playlist").strip()[:80]
    nombre = re.sub(r"^Album\s*-\s*", "", nombre)
    l = {"id": uuid.uuid4().hex[:10], "nombre": nombre, "creada": time.time(),
         "origen": f"https://www.youtube.com/playlist?list={lid}", "videos": [ficha(v) for v in vids]}
    with lock:
        perfil["playlists"].insert(0, l)
        guardar()
    for v in vids[:30]:                       # le enseña al algoritmo lo que te gusta
        registrar("playlist", id=v["id"], titulo=v["titulo"], canal=v["canal"])
    return jsonify({"playlist": {k: l[k] for k in ("id", "nombre")}, "total": len(vids), "lista": resumen_playlists()})


@app.get("/api/playlists/youtube")
def api_playlists_youtube():
    """Tus playlists guardadas en YouTube (requiere tu cuenta conectada)."""
    if not perfil["config"].get("cuenta"):
        return jsonify([])
    try:
        def leer():
            opts = opciones_base(con_cuenta=True)
            opts.update({"skip_download": True, "extract_flat": True, "playlistend": 100})
            with yt_dlp.YoutubeDL(opts) as y:
                info = y.extract_info("https://www.youtube.com/feed/playlists", download=False)
            out = []
            for e in (info or {}).get("entries") or []:
                lid = id_lista(e.get("url") or "") or (e.get("id") if str(e.get("id", "")).startswith(("PL", "OLAK", "LL")) else None)
                if not lid:
                    continue
                fotos = [x for x in (e.get("thumbnails") or []) if x.get("url")]
                out.append({"id": lid, "nombre": e.get("title") or lid, "total": e.get("playlist_count"),
                            "portada": max(fotos, key=lambda x: x.get("width") or 0)["url"] if fotos else None})
            return out
        return jsonify(con_cache(("ytpl",), leer, ttl=600))
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502


@app.post("/api/playlists/<pid>/<accion>")
def api_editar_playlist(pid, accion):
    d = request.get_json(force=True)
    with lock:
        l = buscar_playlist(pid)
        if not l:
            return jsonify({"error": "no existe"}), 404
        if accion == "agregar":
            v = ficha(d)
            if v["id"] and not any(x["id"] == v["id"] for x in l["videos"]):
                l["videos"].append(v)
        elif accion == "quitar":
            l["videos"] = [x for x in l["videos"] if x["id"] != d.get("id")]
        elif accion == "mover":
            i, j = int(d.get("de", -1)), int(d.get("a", -1))
            if 0 <= i < len(l["videos"]) and 0 <= j < len(l["videos"]):
                l["videos"].insert(j, l["videos"].pop(i))
        elif accion == "fechas":              # cuándo viste cada video por primera vez: {id: segundos}
            for v in l["videos"]:
                if isinstance(d.get("fechas", {}).get(v["id"]), (int, float)):
                    v["visto"] = d["fechas"][v["id"]]
        elif accion == "renombrar":
            l["nombre"] = (d.get("nombre") or l["nombre"]).strip()[:80] or l["nombre"]
        elif accion == "borrar":
            perfil["playlists"] = [x for x in perfil["playlists"] if x["id"] != pid]
        guardar()
    if accion == "agregar":
        registrar("playlist", id=d.get("id"), titulo=d.get("titulo"), canal=d.get("canal"))
        cache_inicio.clear()
    return jsonify({"playlist": buscar_playlist(pid), "lista": resumen_playlists()})


# ------------------------------------------------------------------ mix automático
@app.get("/api/mix/<vid>")
def api_mix(vid):
    """Canciones que siguen a la actual: primero el Mix de YouTube para ese tema,
    y si no alcanza, búsquedas con el mismo artista y estilo."""
    titulo, canal = request.args.get("titulo", ""), request.args.get("canal", "")
    excluir = set(perfil["ocultos"]) | {vid} | set(request.args.get("excluir", "").split(","))
    excluir |= set(request.args.get("excluir2", "").split(","))

    def de_youtube():
        opts = opciones_base(con_cuenta=True)
        opts.update({"skip_download": True, "extract_flat": "in_playlist", "playlistend": 40})
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(f"https://www.youtube.com/watch?v={vid}&list=RD{vid}", download=False)
        return normalizar(info)

    lista = []
    try:
        lista = con_cache(("mix", vid), de_youtube, ttl=3600)
    except Exception:
        lista = []
    if len([v for v in lista if v["id"] not in excluir]) < 8:
        consultas = []
        if canal:
            consultas.append(canal)
        palabras = tokens(titulo)[:3]
        if palabras:
            consultas.append(" ".join(palabras) + " " + canal)
        _, _, gustos = intereses()
        if gustos:
            consultas.append(" ".join(gustos[:2]))
        for q in consultas:
            try:
                lista += buscar(q.strip(), 12)
            except Exception:
                pass
    vistos, out = set(), []
    for v in lista:
        if v["id"] in excluir or v["id"] in vistos:
            continue
        if v.get("duracion") and v["duracion"] > 4 * 3600:   # deja fuera transmisiones eternas
            continue
        vistos.add(v["id"])
        out.append(v)
    return jsonify(out[:30])


# ------------------------------------------------------------------ traducción de letras
cache_trad = {}


import http.client
import socket
import ssl


class _ConexionV4(http.client.HTTPSConnection):
    """Conexión solo por IPv4 (Google a veces frena la dirección IPv6 de la casa y no la IPv4)."""
    def connect(self):
        ip = socket.getaddrinfo(self.host, self.port, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
        sock = socket.create_connection((ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class _ManejadorV4(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_ConexionV4, req, context=ssl.create_default_context())


_abridor_v4 = urllib.request.build_opener(_ManejadorV4)
_google_frenado = {"v6": 0.0, "v4": 0.0}       # hasta cuándo Google no deja traducir por cada vía
_argos_lock = threading.Lock()


def _google(texto, destino, abrir, via):
    datos = urllib.parse.urlencode({"q": texto}).encode()
    url = ("https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&dt=t&tl="
           + urllib.parse.quote(destino))
    req = urllib.request.Request(url, data=datos, headers={"User-Agent": "Mozilla/5.0",
                                                           "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
    try:
        with abrir(req, timeout=10) as r:
            if "sorry" in r.geturl():
                raise urllib.error.HTTPError(r.geturl(), 429, "frenado", None, None)
            j = json.loads(r.read().decode("utf-8", "ignore"))
    except urllib.error.HTTPError as e:
        if e.code in (429, 302, 403):
            _google_frenado[via] = time.time() + 1800          # media hora sin insistir por esta vía
        raise
    return "".join(seg[0] or "" for seg in (j[0] or []) if seg), (j[2] if len(j) > 2 else None)


def _traducir_local(texto, destino, origen):
    """Traductor sin internet (Argos), por si Google no deja. Baja el idioma la primera vez."""
    import argostranslate.package as ap
    import argostranslate.translate as at
    origen, destino = _base(origen) or "en", _base(destino)
    with _argos_lock:
        tiene = {(l.code) for l in at.get_installed_languages()}
        faltan = [(a, b) for a, b in ((origen, "en"), ("en", destino)) if a != b] if origen != "en" else [("en", destino)]
        instalados = {(p.from_code, p.to_code) for p in ap.get_installed_packages()}
        if any(par not in instalados for par in faltan):
            ap.update_package_index()
            for p in ap.get_available_packages():
                if (p.from_code, p.to_code) in faltan and (p.from_code, p.to_code) not in instalados:
                    ap.install_from_path(p.download())
        return "\n".join(at.translate(l, origen, destino) if l.strip() else "" for l in texto.split("\n")), origen


def _traducir_bloque(texto, destino, origen=None):
    ultimo = None
    for via, abrir in (("v6", urllib.request.urlopen), ("v4", _abridor_v4.open)):
        if time.time() < _google_frenado[via]:
            continue
        try:
            return _google(texto, destino, abrir, via)
        except Exception as e:
            ultimo = e
    try:
        return _traducir_local(texto, destino, origen)
    except Exception as e:
        raise Exception(f"no se pudo traducir: {ultimo or e}")


@app.post("/api/traducir")
def api_traducir():
    d = request.get_json(force=True)
    lineas = [str(x or "") for x in (d.get("lineas") or [])][:400]
    destino = (d.get("a") or perfil["config"].get("idioma") or "es")[:5]
    clave = (d.get("id") or "") + "|" + destino + "|" + str(len(lineas))
    if d.get("id") and clave in cache_trad:
        return jsonify(cache_trad[clave])
    unicas = list(dict.fromkeys(l.strip() for l in lineas if l.strip()))
    if not unicas:
        return jsonify({"lineas": [], "origen": None})
    mapa, origen = {}, None
    try:
        # se traduce por bloques; cada línea va separada por un salto para mantener el orden
        bloques, actual, largo = [], [], 0
        for l in unicas:
            if largo + len(l) > 3500 and actual:
                bloques.append(actual); actual, largo = [], 0
            actual.append(l); largo += len(l) + 1
        if actual:
            bloques.append(actual)
        for b in bloques:
            txt, org = _traducir_bloque("\n".join(b), destino)
            origen = origen or org
            partes = txt.split("\n")
            if len(partes) != len(b):          # si no calza, línea por línea
                partes = []
                hilos_res = {}
                def una(i, l):
                    try:
                        hilos_res[i] = _traducir_bloque(l, destino)[0]
                    except Exception:
                        hilos_res[i] = ""
                hs = [HiloConCuenta(target=una, args=(i, l)) for i, l in enumerate(b)]
                [h.start() for h in hs]; [h.join(12) for h in hs]
                partes = [hilos_res.get(i, "") for i in range(len(b))]
            for o, tr in zip(b, partes):
                mapa[o] = tr.strip()
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502
    base = (origen or "").split("-")[0].lower()
    misma = base == destino.split("-")[0].lower()
    res = {"origen": origen, "misma": misma,
           "lineas": [] if misma else [mapa.get(l.strip(), "") if l.strip() else "" for l in lineas]}
    if d.get("id"):
        cache_trad[clave] = res
    return jsonify(res)


@app.post("/api/historial/borrar")
def api_borrar_historial():
    with lock:
        perfil["historial"] = []
        guardar()
    cache_inicio.clear(); ultimo_inicio.clear()
    return jsonify(ok=True)


@app.get("/api/feed/<nombre>")
def api_feed(nombre):
    if nombre not in FEEDS:
        return jsonify({"error": "feed desconocido"}), 404
    if not perfil["config"].get("cuenta"):
        return jsonify({"error": "cuenta"}), 400
    try:
        return jsonify(feed_cuenta(nombre))
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 500


@app.get("/api/perfiles-nav")
def api_perfiles_nav():
    """Perfiles del navegador (Chrome) con su nombre y la cuenta de Google de cada uno."""
    nav = perfil["config"].get("navegador", "chrome")
    carpeta = CARPETAS_NAV.get(nav)
    lista, ultimo = [], None
    try:
        estado = json.loads((raiz_nav(carpeta) / "Local State").read_text("utf-8"))
        info = (estado.get("profile") or {}).get("info_cache") or {}
        ultimo = (estado.get("profile") or {}).get("last_used")
        for dirp, p in info.items():
            lista.append({"dir": dirp, "nombre": p.get("name") or dirp,
                          "email": p.get("user_name") or "", "cuenta": p.get("gaia_name") or ""})
        lista.sort(key=lambda x: (x["dir"] != "Default", x["nombre"].lower()))
    except Exception:
        pass
    return jsonify({"perfiles": lista, "ultimo": ultimo, "elegido": getattr(_hilo, "dir", None) or "",
                    "usando": perfil_navegador(nav)})


@app.route("/api/config", methods=["GET", "POST"])
def api_config():
    if request.method == "POST":
        d = request.get_json(force=True)
        with lock:
            for k in ("cuenta", "navegador", "paleta", "modo", "idioma", "automix", "cuidado", "tope"):
                if k in d:
                    perfil["config"][k] = d[k]
            guardar()
        if "cuenta" in d:
            cache.clear(); cache_inicio.clear(); ultimo_inicio.clear()
    return jsonify(perfil["config"])


@app.post("/api/descargar")
def api_descargar():
    d = request.get_json(force=True)
    job_id = uuid.uuid4().hex[:8]
    trabajos[job_id] = {"id": job_id, "video": d["id"], "titulo": d.get("titulo", ""),
                        "formato": d.get("formato", "mp3"), "estado": "en cola", "progreso": 0}
    HiloConCuenta(target=descargar, args=(job_id, d), daemon=True).start()
    return jsonify(trabajos[job_id])


@app.get("/api/album/<cid>/descarga")
def api_album_descarga(cid):
    """Para el botón de bajar el disco: no, parte, bajando o listo."""
    hit = cache_album.get(cid)
    return jsonify(_estado_disco(cid, hit[1]) if hit else {"estado": "no", "tiene": 0, "total": 0})


@app.post("/api/album/<cid>/descargar")
def api_album_descargar(cid):
    """Baja el disco completo en MP3 320: carpeta 'Artista - Disco', pistas numeradas y la portada del disco en cada una."""
    hit = cache_album.get(cid)
    if hit and _estado_disco(cid, hit[1])["estado"] in ("listo", "bajando"):
        return jsonify(ok=True, ya=True)
    alb = _encolar_disco(cid)
    if alb is None:
        return jsonify({"error": "No encontré las canciones de este disco"}), 404
    return jsonify(ok=True, canciones=len(alb["canciones"]), carpeta=f'{alb.get("artista")} - {alb.get("titulo")}')


@app.post("/api/playlists/<pid>/descargar")
def api_playlist_descargar(pid):
    """Baja la playlist como un disco: carpeta con su nombre y canciones numeradas en su orden,
    pero cada una con la foto de su propio disco."""
    l = buscar_playlist(pid)
    if not l:
        return jsonify({"error": "no existe"}), 404
    canciones = [{"id": v.get("id") or "", "titulo": v.get("titulo") or "", "artista": re.sub(r"\s*-\s*Topic$", "", v.get("canal") or ""),
                  "duracion": v.get("duracion"), "miniatura": v.get("miniatura") or "", "n": k + 1}
                 for k, v in enumerate(l.get("videos") or [])]
    if not canciones:
        return jsonify({"error": "La playlist está vacía"}), 404
    alb = {"es_playlist": True, "titulo": l["nombre"], "carpeta": l["nombre"], "artista": "Varios artistas",
           "canciones": canciones}
    _encolar_disco("pl:" + pid, alb)
    return jsonify(ok=True, canciones=len(canciones), carpeta=_nombre_seguro(l["nombre"]))


@app.get("/api/trabajos")
def api_trabajos():
    return jsonify(list(trabajos.values())[::-1])


@app.get("/api/biblioteca")
def api_biblioteca():
    archivos = sorted((p for p in DOWNLOAD_DIR.rglob("*.*") if p.is_file()), key=lambda p: -p.stat().st_mtime)
    return jsonify([{"nombre": str(p.relative_to(DOWNLOAD_DIR)), "mb": round(p.stat().st_size / 1e6, 1)}
                    for p in archivos if p.suffix.lower() in (".mp3", ".mp4", ".m4a", ".webm")])


@app.post("/api/abrir-carpeta")
def api_abrir():
    abrir_en_sistema(DOWNLOAD_DIR)
    return jsonify(ok=True)


# ------------------------------------------------------------------ celular: sin conexión y acceso fuera de casa
SIN_CONEXION = BASE / "sin_conexion"
SIN_CONEXION.mkdir(exist_ok=True)
candados_off = defaultdict(threading.Lock)


@app.get("/api/trozo")
def api_trozo():
    """Un pedazo corto de la canción que suena, ya descomprimido, para mover el disco con la mano en el plato."""
    de = request.args.get("de", "")
    try:
        desde, largo = max(0.0, float(request.args.get("desde", 0))), min(60.0, max(1.0, float(request.args.get("largo", 40))))
    except ValueError:
        return jsonify({"error": "tiempo"}), 400
    if not re.fullmatch(r"/api/(flujo|archivo|offline)/[\w:.%-]{1,120}(\?[\w=&.%-]{0,200})?", de) or ".." in de:
        return jsonify({"error": "canción"}), 400
    # se pide a la propia app, con la misma cuenta; el nombre de Safari hace que la entregue seguida
    cab = "".join(f"{k}: {request.headers[k]}\r\n" for k in ("Cookie",) if request.headers.get(k))
    orden = ["ffmpeg", "-nostdin", "-loglevel", "error", "-user_agent", "Mozilla/5.0 AppleWebKit/605 Safari/605", "-headers", cab,
             "-ss", str(desde), "-t", str(largo), "-i", f"http://127.0.0.1:{request.environ.get('SERVER_PORT', '5055')}{de}",
             "-vn", "-ac", "2", "-ar", "44100", "-f", "s16le", "-"]
    try:
        r = subprocess.run(orden, capture_output=True, timeout=25)
    except Exception:
        return jsonify({"error": "tardó mucho"}), 502
    if len(r.stdout) < 4000:
        return jsonify({"error": "sin audio"}), 502
    return Response(r.stdout[:len(r.stdout) // 4 * 4], mimetype="application/octet-stream", headers={"X-Hz": "44100", "Cache-Control": "no-store"})


@app.get("/api/offline/<vid>")
def api_offline(vid):
    """Audio de la canción en M4A (AAC, el formato que el iPhone reproduce siempre) para guardarlo
    en el celular y escucharlo sin internet. Se prepara una vez y queda en la Mac."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        return jsonify({"error": "id"}), 400
    destino = SIN_CONEXION / f"{vid}.m4a"
    with candados_off[vid]:
        if not destino.exists():
            opts = opciones_base(con_cuenta=not cuenta_bloqueada())
            opts.update({"format": "bestaudio[ext=m4a]/bestaudio", "outtmpl": str(SIN_CONEXION / f"{vid}.%(ext)s"),
                         "noplaylist": True, "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "m4a"}]})
            try:
                with yt_dlp.YoutubeDL(opts) as y:
                    y.download([f"https://www.youtube.com/watch?v={vid}"])
            except Exception as e:
                return jsonify({"error": str(e)[:200]}), 502
            if not destino.exists():
                return jsonify({"error": "no se pudo preparar el audio"}), 502
    r = send_file(destino, mimetype="audio/mp4", conditional=True, max_age=31536000)
    r.headers["Accept-Ranges"] = "bytes"
    return r


def tailscale():
    for c in (shutil.which("tailscale"), "/Applications/Tailscale.app/Contents/MacOS/Tailscale",
              "/opt/homebrew/bin/tailscale", "/usr/local/bin/tailscale"):
        if c and Path(c).exists():
            return c
    return None


def qr_svg(texto):
    try:
        import qrcode
        import qrcode.image.svg
        img = qrcode.make(texto, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2)
        return img.to_string(encoding="unicode")
    except Exception:
        return None


@app.get("/api/movil")
def api_movil():
    """Prepara el acceso privado desde el celular con Tailscale (solo tus dispositivos pueden entrar)."""
    ts = tailscale()
    if not ts:
        return jsonify({"estado": "sin_tailscale"})
    try:
        st_ = json.loads(subprocess.run([ts, "status", "--json"], capture_output=True, text=True, timeout=10).stdout or "{}")
    except Exception:
        st_ = {}
    if st_.get("BackendState") != "Running":
        return jsonify({"estado": "desconectado"})
    nombre = ((st_.get("Self") or {}).get("DNSName") or "").rstrip(".")
    if not nombre:
        return jsonify({"estado": "sin_magicdns"})
    url = f"https://{nombre}"
    # Publica la app SOLO dentro de tu red privada de Tailscale (no en internet)
    aviso = None
    try:
        sv = subprocess.run([ts, "serve", "status", "--json"], capture_output=True, text=True, timeout=10).stdout or ""
        if "127.0.0.1:5055" not in sv and "localhost:5055" not in sv:
            r = subprocess.run([ts, "serve", "--bg", "5055"], capture_output=True, text=True, timeout=25)
            salida = (r.stdout or "") + (r.stderr or "")
            if r.returncode != 0:
                m = re.search(r"https://login\.tailscale\.com/\S+", salida)
                if m:
                    return jsonify({"estado": "habilitar_https", "enlace": m.group(0)})
                aviso = salida.strip()[:300]
    except subprocess.TimeoutExpired as e:
        salida = ((e.stdout or b"") if isinstance(e.stdout, bytes) else (e.stdout or "").encode()).decode("utf-8", "ignore")
        m = re.search(r"https://login\.tailscale\.com/\S+", salida)
        if m:
            return jsonify({"estado": "habilitar_https", "enlace": m.group(0)})
        aviso = "Tailscale tardó en responder"
    except Exception as e:
        aviso = str(e)[:200]
    return jsonify({"estado": "listo" if not aviso else "error", "url": url, "qr": qr_svg(url), "aviso": aviso})


@app.get("/api/preparar/<vid>")
def api_preparar(vid):
    precalentar([vid])
    return jsonify(ok=True)


# ------------------------------------------------------------------ películas gratis y legales (Internet Archive)
CATEGORIAS_PELIS = [
    ("populares", "collection:(feature_films)"),
    ("espanol", "collection:(feature_films OR movies) AND language:(spanish OR spa OR español)"),
    ("terror", "collection:(SciFi_Horror)"),
    ("negro", "collection:(Film_Noir)"),
    ("comedia", "collection:(Comedy_Films)"),
    ("western", "collection:(feature_films) AND subject:(western)"),
    ("animacion", "collection:(classic_cartoons OR animationandcartoons)"),
    ("mudo", "collection:(silent_films)"),
    ("documental", "collection:(documentaries) AND mediatype:(movies)"),
]


def archive_buscar(consulta, filas=30, pagina=1, orden="downloads desc"):
    params = [("q", f"({consulta}) AND mediatype:(movies)"), ("rows", filas), ("page", pagina), ("output", "json"),
              ("sort[]", orden)] + [("fl[]", c) for c in ("identifier", "title", "year", "downloads", "runtime", "language")]
    url = "https://archive.org/advancedsearch.php?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "YOTENGO (uso personal)"})
    with urllib.request.urlopen(req, timeout=12) as r:
        docs = json.loads(r.read().decode("utf-8", "ignore")).get("response", {}).get("docs", [])
    out = []
    for d in docs:
        ident = d.get("identifier")
        if not ident:
            continue
        titulo = d.get("title")
        titulo = titulo[0] if isinstance(titulo, list) else titulo
        out.append({"id": "ia:" + ident, "titulo": titulo or ident, "anio": str(d.get("year") or "")[:4],
                    "canal": "Internet Archive", "miniatura": f"https://archive.org/services/img/{ident}",
                    "duracion": None, "vistas": d.get("downloads"), "fuente": "archive"})
    return out


@app.get("/api/peliculas")
def api_peliculas():
    q = (request.args.get("q") or "").strip()
    pagina = request.args.get("pagina", 1, type=int)
    try:
        if q:
            limpia = re.sub(r'[^\w\sáéíóúñü-]', " ", q)
            res = con_cache(("pq", limpia.lower(), pagina),
                            lambda: archive_buscar(f'title:({limpia}) OR subject:({limpia}) OR description:({limpia})', 48, pagina),
                            ttl=6 * 3600)
            return jsonify(res)
        cat = request.args.get("cat")
        if cat:
            consulta = dict(CATEGORIAS_PELIS).get(cat)
            if not consulta:
                return jsonify([])
            return jsonify(con_cache(("pc", cat, pagina), lambda: archive_buscar(consulta, 48, pagina), ttl=12 * 3600))

        def fila(c):
            try:
                return {"cat": c[0], "videos": con_cache(("pc", c[0], 1), lambda: archive_buscar(c[1], 48, 1), ttl=12 * 3600)}
            except Exception:
                return {"cat": c[0], "videos": []}
        with ThreadPoolExecutor(max_workers=9) as ex:
            filas = list(ex.map(fila, CATEGORIAS_PELIS))
        return jsonify([f for f in filas if f["videos"]])
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502


# ------------------------------------------------------------------ videos de otras páginas (OK.ru y cualquier sitio)
# Se reproducen DENTRO de YOTENGO: el servidor saca el archivo de video con yt-dlp y lo pasa al reproductor.
# ids: "ok:<número>" para OK.ru y "web:<enlace en base64>" para cualquier otra página.
NAV_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140 Safari/537.36"


def url_web(ident):
    if ident.startswith("ok:") and ident[3:].isdigit():
        return "https://ok.ru/video/" + ident[3:]
    if ident.startswith("sc:") and ident[3:].isdigit():
        return "https://api.soundcloud.com/tracks/soundcloud%3Atracks%3A" + ident[3:]
    if ident.startswith("web:"):
        b = ident[4:]
        u = base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)).decode()
        if u.startswith(("http://", "https://")):
            return u
    raise ValueError("enlace")


def id_web(u):
    m = re.match(r"https?://(?:www\.|m\.)?ok\.ru/(?:video|videoembed|live)/(\d+)", u)
    if m:
        return "ok:" + m.group(1)
    return "web:" + base64.urlsafe_b64encode(u.encode()).decode().rstrip("=")


def _numero(txt):
    m = re.search(r"([\d.,]+)\s*([KkMm]?)", txt or "")
    if not m:
        return None
    try:
        n = float(m.group(1).replace(",", "."))
    except ValueError:
        return None
    return int(n * {"k": 1e3, "m": 1e6}.get(m.group(2).lower(), 1))


def _segundos(txt):
    try:
        x = [int(p) for p in (txt or "").strip().split(":")]
    except ValueError:
        return None
    s_ = 0
    for p in x:
        s_ = s_ * 60 + p
    return s_ or None


def ok_buscar(q):
    """Búsqueda de videos en OK.ru (la página pública, sin cuenta)."""
    url = "https://ok.ru/video/search/" + urllib.parse.quote(q)
    req = urllib.request.Request(url, headers={"User-Agent": NAV_UA, "Accept-Language": "es,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=15) as r:
        h = r.read().decode("utf-8", "ignore")
    out, vistos = [], set()
    for c in h.split('class="video-card js-movie-card')[1:]:
        m = re.search(r'data-id="(\d+)"', c)
        if not m or m.group(1) in vistos:
            continue
        vid = m.group(1)
        t = re.search(r'alt="([^"]*)"', c)
        titulo = html_mod.unescape(t.group(1)).strip() if t else ""
        if not titulo:
            continue
        vistos.add(vid)
        img = re.search(r'<img[^>]+src="([^"]+)"', c)
        dur = re.search(r'video-card_duration">([\d:]+)<', c)
        vis = re.search(r'video-views-count">([^<]*)<', c)
        out.append({"id": "ok:" + vid, "titulo": titulo, "canal": "OK.ru", "fuente": "ok",
                    "miniatura": html_mod.unescape(img.group(1)) if img else "",
                    "duracion": _segundos(dur.group(1)) if dur else None,
                    "vistas": _numero(vis.group(1)) if vis else None})
    return out


def _portada_sc(e):
    for t in e.get("thumbnails") or []:
        if t.get("id") in ("t500x500", "crop", "t300x300"):
            return t["url"]
    th = e.get("thumbnail") or ((e.get("thumbnails") or [{}])[-1]).get("url") or ""
    return re.sub(r"-(mini|tiny|small|badge|original)\.(jpg|png)$", r"-t500x500.\2", th)


def _sc_se_puede(e):
    """Solo canciones completas y sin DRM: las oficiales de disqueras vienen cifradas (solo suenan en
    la app de SoundCloud) y las 'SNIP' son adelantos de 30 segundos."""
    if e.get("policy") not in (None, "ALLOW") or e.get("streamable") is False:
        return False
    protos = {(t.get("format") or {}).get("protocol") for t in (e.get("media") or {}).get("transcodings") or []}
    return bool(protos & {"hls", "progressive"})


def _sc_directo(q, n):
    """Pregunta directo a SoundCloud con la llave que yt-dlp ya guardó (mucho más rápido)."""
    llave = json.loads((Path.home() / ".cache/yt-dlp/soundcloud/client_id.json").read_text())["data"]
    url = "https://api-v2.soundcloud.com/search/tracks?" + urllib.parse.urlencode({"q": q, "client_id": llave, "limit": 50})
    coleccion = []
    for pagina in range(3):                     # muchas son oficiales con DRM: se pide más para llenar
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": NAV_UA}), timeout=10) as r:
            d = json.loads(r.read().decode("utf-8", "ignore"))
        coleccion += d.get("collection") or []
        utiles = [e for e in coleccion if _sc_se_puede(e)]
        if len(utiles) >= n or not d.get("next_href"):
            break
        url = d["next_href"] + ("&" if "?" in d["next_href"] else "?") + "client_id=" + llave
    out = []
    for e in coleccion:
        if e.get("kind") != "track" or not e.get("id") or not _sc_se_puede(e):
            continue
        if len(out) >= n:
            break
        img = (e.get("artwork_url") or (e.get("user") or {}).get("avatar_url") or "").replace("-large.", "-t500x500.")
        out.append({"id": f"sc:{e['id']}", "titulo": e.get("title") or "", "canal": (e.get("user") or {}).get("username") or "SoundCloud",
                    "canal_url": (e.get("user") or {}).get("permalink_url"),
                    "fuente": "sc", "miniatura": img, "duracion": (e.get("duration") or 0) / 1000 or None,
                    "vistas": e.get("playback_count")})
    return out


def sc_buscar(q, n=24):
    """Búsqueda en SoundCloud (sin cuenta). Si la llave guardada venció, yt-dlp consigue otra."""
    try:
        return _sc_directo(q, n)
    except Exception:
        pass
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "extract_flat": True}) as y:
        r = y.extract_info(f"scsearch{n}:{q}", download=False)
    out = []
    for e in r.get("entries") or []:
        if not e or not str(e.get("id", "")).isdigit():
            continue
        out.append({"id": "sc:" + str(e["id"]), "titulo": e.get("title") or "", "canal": e.get("uploader") or "SoundCloud",
                    "canal_url": e.get("uploader_url"),
                    "fuente": "sc", "miniatura": _portada_sc(e), "duracion": e.get("duration"),
                    "vistas": e.get("view_count")})
    return out


@app.get("/api/sc/buscar")
def api_sc_buscar():
    q = (request.args.get("q") or "").strip()
    if not q:
        return jsonify([])
    try:
        res = con_cache(("scb", q.lower()), lambda: sc_buscar(q), ttl=3600)
        return jsonify(res)
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502


@app.get("/api/ok/buscar")
def api_ok_buscar():
    q = (request.args.get("q") or "").strip()
    if not q:
        return jsonify([])
    try:
        return jsonify(con_cache(("okb", q.lower()), lambda: ok_buscar(q), ttl=3600))
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502


cache_web = {}
candados_web = defaultdict(threading.Lock)


def info_web(ident, nuevo=False):
    with candados_web[ident]:
        hit = cache_web.get(ident)
        if hit and time.time() < hit[0] and not nuevo:
            return hit[1]
        u = url_web(ident)
        opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "skip_download": True}
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                info = y.extract_info(u, download=False)
        except Exception:
            # algunas páginas (Vimeo, Facebook...) piden sesión: se usa la de tu Chrome
            opts = {**opciones_base(con_cuenta=True), "noplaylist": True, "skip_download": True}
            opts.pop("extractor_args", None)
            opts.pop("format", None)
            with yt_dlp.YoutubeDL(opts) as y:
                info = y.extract_info(u, download=False)
        if info.get("_type") == "playlist" and info.get("entries"):
            info = next(e for e in info["entries"] if e)
        if not info.get("formats") and info.get("url"):
            info["formats"] = [{"url": info["url"], "ext": info.get("ext"), "protocol": info.get("protocol", "https"),
                                "http_headers": info.get("http_headers")}]
        vence = time.time() + 1800
        m = re.search(r"expires[=/](\d{10,13})", json.dumps([f.get("url", "") for f in info.get("formats", [])[:3]]))
        if m:
            e = int(m.group(1)) / (1000 if len(m.group(1)) == 13 else 1)
            vence = max(time.time() + 300, min(e - 600, time.time() + 4 * 3600))
        cache_web[ident] = (vence, info)
        return info


def _formatos_web(info):
    """Archivos con video y audio juntos que el navegador reproduce directo (los mejores primero)."""
    orden = {"full": 1080, "quad": 1440, "ultra": 2160, "hd": 720, "sd": 480, "low": 360, "lowest": 240, "mobile": 144}
    buenos = []
    for f in info.get("formats", []):
        if not f.get("url") or not (f.get("protocol") or "https").startswith("http"):
            continue
        if f.get("vcodec") == "none" or f.get("acodec") == "none":
            continue                                   # solo video o solo audio: no sirven solos
        if (f.get("ext") or "mp4") not in ("mp4", "m4v", "mov", "webm"):
            continue
        alto = f.get("height") or orden.get(f.get("format_id") or "", 0)
        buenos.append((alto, f.get("tbr") or 0, f))
    buenos.sort(key=lambda x: (-x[0], -x[1]))
    return [(a, f) for a, _, f in buenos]


def _audio_web(info):
    """El mejor archivo de solo audio que se baja entero (http), si lo hay."""
    buenos = [f for f in info.get("formats", []) if f.get("url") and (f.get("protocol") or "https").startswith("http")
              and f.get("vcodec") in (None, "none") and f.get("acodec") not in (None, "none")
              and (f.get("ext") or "") in ("mp3", "m4a", "aac", "opus", "ogg", "webm")]
    return max(buenos, key=lambda f: f.get("abr") or f.get("tbr") or 0) if buenos else None


def _hls_web(info):
    for f in sorted(info.get("formats", []), key=lambda f: (-(f.get("height") or 0), -(f.get("abr") or f.get("tbr") or 0))):
        if (f.get("protocol") or "").startswith("m3u8") and f.get("url"):
            return f.get("manifest_url") or f["url"], f.get("http_headers") or {}
    return None, None


def ficha_web(ident, calidad=None):
    info = info_web(ident)
    fmts = _formatos_web(info)
    alturas = sorted({a for a, _ in fmts if a}, reverse=True)
    r = {"titulo": info.get("title"), "descripcion": (info.get("description") or "")[:6000],
         "duracion": info.get("duration"), "anio": (info.get("upload_date") or "")[:4],
         "miniatura": info.get("thumbnail"), "canal": (info.get("uploader") or info.get("extractor_key") or "").replace("Odnoklassniki", "OK.ru"),
         "canal_url": info.get("uploader_url") or info.get("channel_url"),
         "pagina": info.get("webpage_url") or url_web(ident), "alturas": alturas,
         "insignia": (info.get("extractor_key") or "Web").replace("Odnoklassniki", "OK.ru").replace("Soundcloud", "SoundCloud"),
         "abr": max((f.get("abr") or 0 for f in info.get("formats", [])), default=0) or None,
         "subs": [x["url"] for l, xs in (info.get("subtitles") or {}).items() for x in xs
                  if x.get("url") and x.get("ext") in ("vtt", "srt")][:6]}
    if fmts:
        tope = int(calidad) if (calidad or "").isdigit() else 99999
        alto, f = next(((a, f) for a, f in fmts if a <= tope), fmts[0])
        r["url"] = f"/api/web/flujo/{ident}?f=" + urllib.parse.quote(f.get("format_id") or "0")
        r["altura"] = alto or None
    elif _audio_web(info):
        # Solo audio (SoundCloud): el archivo entero se reproduce directo. Su HLS suele venir en
        # pedazos MP3, que Chrome no reproduce ("Este video no se pudo reproducir aquí").
        r["url"] = f"/api/web/flujo/{ident}?f=" + urllib.parse.quote(_audio_web(info).get("format_id") or "0")
    else:
        u, cab = _hls_web(info)
        if not u:
            raise ValueError("Esta página no tiene un video que se pueda reproducir aquí")
        r["hls"] = f"/api/web/hls/{ident}?u=" + base64.urlsafe_b64encode(u.encode()).decode()
    if ident.startswith("sc:"):
        r["descarga"] = sc_descarga(ident)
    return r


@app.get("/api/web/flujo/<path:ident>")
def api_web_flujo(ident):
    fid = request.args.get("f", "")
    m = re.match(r"bytes=(\d+)-(\d*)", request.headers.get("Range", "") or "")
    ini = int(m.group(1)) if m else 0
    fin = int(m.group(2)) if m and m.group(2) else ini + PEDAZO - 1
    fin = min(fin, ini + PEDAZO - 1)
    origen, err = None, None
    for intento in range(4):
        try:
            info = info_web(ident, nuevo=intento == 2)
            f = next((x for x in info.get("formats", []) if (x.get("format_id") or "0") == fid), None)
            if not f:
                f = _formatos_web(info)[0][1]
            cab = dict(f.get("http_headers") or {})
            cab.setdefault("User-Agent", NAV_UA)
            cab.pop("Accept-Encoding", None)
            cab["Range"] = f"bytes={ini}-{fin}"
            origen = urllib.request.urlopen(urllib.request.Request(f["url"], headers=cab), timeout=25)
            break
        except urllib.error.HTTPError as e:
            if e.code == 416:
                return Response(status=416)
            err = e
        except Exception as e:
            err = e
        time.sleep((0.5, 1, 1.5, 2)[intento])
    if origen is None:
        print(f"  [YOTENGO] web {ident[:40]}: {repr(err)[:200]}", flush=True)
        return jsonify({"error": "La página no entregó el video"}), 502

    def trozos():
        try:
            while True:
                b_ = origen.read(64 * 1024)
                if not b_:
                    break
                yield b_
        except Exception:
            pass
        finally:
            origen.close()
    salida = {"Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    for k in ("Content-Type", "Content-Length", "Content-Range"):
        if origen.headers.get(k):
            salida[k] = origen.headers[k]
    if not (salida.get("Content-Type") or "").startswith(("video", "audio")):
        salida["Content-Type"] = "video/mp4"
    estado = origen.status
    if estado == 200 and not salida.get("Content-Range") and salida.get("Content-Length"):
        total = int(salida["Content-Length"])
        estado = 206
        salida["Content-Range"] = f"bytes 0-{total - 1}/{total}"
    return Response(trozos(), status=estado, headers=salida)


@app.get("/api/web/hls/<path:ident>")
def api_web_hls(ident):
    """Listas HLS de otras páginas: cada pedazo pasa por la app (así el navegador siempre lo recibe)."""
    try:
        b = request.args.get("u", "")
        u = base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)).decode()
        h = (urllib.parse.urlparse(u).hostname or "").lower()
        if not u.startswith(("http://", "https://")) or h in ("localhost", "127.0.0.1"):
            return "", 400
        info = info_web(ident)
        cab = dict((info.get("formats") or [{}])[-1].get("http_headers") or {})
        r = _pedir(u, cab)
        tipo = r.headers.get("Content-Type", "")
        cuerpo = r.read()
        if b"#EXTM3U" in cuerpo[:200]:
            texto = cuerpo.decode("utf-8", "ignore")
            if "#EXT-X-STREAM-INF" in texto:
                texto = _mejor_primero(texto)          # empieza por la mejor calidad
            def por_app(x):
                x = urllib.parse.urljoin(u, x.strip())
                return f"/api/web/hls/{ident}?u=" + base64.urlsafe_b64encode(x.encode()).decode()
            salida = []
            for linea in texto.splitlines():
                if linea and not linea.startswith("#"):
                    linea = por_app(linea)
                elif 'URI="' in linea:
                    linea = re.sub(r'URI="([^"]+)"', lambda m: f'URI="{por_app(m.group(1))}"', linea)
                salida.append(linea)
            return Response("\n".join(salida) + "\n", mimetype="application/vnd.apple.mpegurl",
                            headers={"Cache-Control": "no-store"})
        return Response(cuerpo, mimetype=tipo or "video/mp2t", headers={"Cache-Control": "no-store"})
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502


@app.get("/api/web/id")
def api_web_id():
    u = (request.args.get("u") or "").strip()
    if not u.startswith(("http://", "https://")):
        return jsonify({"error": "enlace"}), 400
    return jsonify({"id": id_web(u)})


@app.get("/api/pelicula/<path:ident>")
def api_pelicula(ident):
    """El archivo de video de la película (MP4 directo de archive.org) y su ficha."""
    if ident.startswith(("ok:", "web:", "sc:")):
        try:
            return jsonify(ficha_web(ident, request.args.get("calidad")))
        except Exception as e:
            try:
                pagina = url_web(ident)
            except Exception:
                pagina = ""
            return jsonify({"error": str(e)[:200], "pagina": pagina}), 502
    ident = ident.removeprefix("ia:")
    if not re.fullmatch(r"[\w.\-]+", ident):
        return jsonify({"error": "id"}), 400

    def leer():
        req = urllib.request.Request(f"https://archive.org/metadata/{ident}", headers={"User-Agent": "YOTENGO (uso personal)"})
        with urllib.request.urlopen(req, timeout=12) as r:
            return json.loads(r.read().decode("utf-8", "ignore"))
    try:
        m = con_cache(("pm", ident), leer, ttl=24 * 3600)
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502
    archivos = m.get("files") or []
    def puntos(f):
        n, fmt = f.get("name", "").lower(), (f.get("format") or "").lower()
        if not n.endswith((".mp4", ".m4v")):
            return -1
        return (3 if "h.264 hd" in fmt else 2 if "h.264" in fmt else 1) * 10 ** 12 + int(f.get("size") or 0)
    mejor = max(archivos, key=puntos, default=None)
    if not mejor or puntos(mejor) < 0:
        return jsonify({"error": "Esta película no tiene un formato que el navegador pueda reproducir"}), 404
    subs = [f["name"] for f in archivos if f.get("name", "").lower().endswith((".srt", ".vtt"))]
    meta = m.get("metadata") or {}
    desc = meta.get("description") or ""
    desc = desc[0] if isinstance(desc, list) else desc
    desc = re.sub(r"<br\s*/?>", "\n", desc)
    desc = re.sub(r"<[^>]+>", "", desc).strip()
    base = f"https://archive.org/download/{ident}/"
    return jsonify({"url": base + urllib.parse.quote(mejor["name"]), "titulo": meta.get("title"),
                    "anio": str(meta.get("year") or meta.get("date") or "")[:4], "descripcion": desc[:6000],
                    "duracion": float(mejor["length"]) if str(mejor.get("length", "")).replace(".", "").isdigit() else None,
                    "subs": [base + urllib.parse.quote(x) for x in subs[:6]],
                    "licencia": meta.get("licenseurl") or "", "pagina": f"https://archive.org/details/{ident}"})


# ------------------------------------------------------------------ add-ons de películas y series
# Formato abierto de Stremio: un enlace a manifest.json que dice qué catálogos, fichas y fuentes ofrece.
# Aquí solo se reproducen enlaces directos (http) y de YouTube; los torrents no se abren.
ADDONS_SUGERIDOS = [
    {"nombre": "Cinemeta", "url": "https://v3-cinemeta.strem.io/manifest.json",
     "desc": "Solo información: fichas, portadas y tráilers de películas y series. No trae enlaces para verlas."},
    {"nombre": "Public Domain Movies", "url": "https://caching.stremio.net/publicdomainmovies.now.sh/manifest.json",
     "desc": "Clásicos de dominio público. Se ven aquí desde el Internet Archive."},
    {"nombre": "OpenSubtitles v3", "url": "https://opensubtitles-v3.strem.io/manifest.json",
     "desc": "Subtítulos en español y muchos idiomas más. Es el que trae Stremio."},
    {"nombre": "RosettaSubs", "url": "https://rosettasubs.mwatney.com/manifest.json",
     "desc": "Más subtítulos en español, inglés y francés."},
]


def _http(u):
    return u if isinstance(u, str) and u.startswith(("http://", "https://")) else ""


def _texto(x):
    return html_mod.unescape(x).strip() if isinstance(x, str) else ""


def _dicts(x):
    return [e for e in x if isinstance(e, dict)] if isinstance(x, list) else []


def _addon_json(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": NAV_UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        cuerpo = r.read(8_000_001)
    if len(cuerpo) > 8_000_000:
        raise ValueError("respuesta demasiado grande")
    d = json.loads(cuerpo.decode("utf-8", "ignore"))
    if not isinstance(d, dict):
        raise ValueError("respuesta inválida")
    return d


def addons_guardados():
    return perfil.get("addons") or []


def addons_con_base():
    """Los tuyos y, si agregaste alguno, el catálogo de Stremio de fábrica: muchos solo dan enlaces y no traen buscador."""
    lista = addons_guardados()
    u = ADDONS_SUGERIDOS[0]["url"]
    if not lista or any(a["url"] == u for a in lista):
        return lista
    try:
        return lista + [{"id": "base", "url": u, "manifest": con_cache(("adbase",), lambda: _addon_json(u), ttl=24 * 3600)}]
    except Exception:
        return lista


def _addon_url(a, recurso, tipo, ident, extra=None):
    base, _, consulta = a["url"].partition("?")
    base = base[:-len("/manifest.json")]
    u = "/".join([base, recurso, urllib.parse.quote(tipo, safe=""), urllib.parse.quote(ident, safe=":")])
    if extra:
        u += "/" + "&".join(f"{k}={urllib.parse.quote(str(v), safe='')}" for k, v in extra.items())
    return u + ".json" + ("?" + consulta if consulta else "")


def _addon_ofrece(a, recurso, tipo, ident):
    m = a["manifest"]
    for r in m.get("resources") or []:
        d = r if isinstance(r, dict) else {"name": r}
        if d.get("name") != recurso:
            continue
        tipos, prefijos = d.get("types") or m.get("types") or [], d.get("idPrefixes") or m.get("idPrefixes") or []
        if tipo in tipos and (not prefijos or any(ident.startswith(str(p)) for p in prefijos)):
            return True
    return False


def _addon_extras(c):
    """Lo que acepta un catálogo: {"search": obligatorio?, "skip": ...} (formato nuevo y viejo)."""
    ex = {e.get("name"): bool(e.get("isRequired")) for e in _dicts(c.get("extra"))}
    for n in c.get("extraSupported") or []:
        ex.setdefault(n, False)
    for n in c.get("extraRequired") or []:
        ex[n] = True
    return ex


def _addon_catalogos(a):
    return [(c, _addon_extras(c)) for c in _dicts(a["manifest"].get("catalogs"))
            if isinstance(c.get("type"), str) and c.get("id")]


def _addon_abrir(c, ex):
    """Lo que hay que mandar para ver un catálogo sin escribir nada. Si pide género, el primero. None: solo sirve buscando."""
    extra = {}
    for n, obligatorio in ex.items():
        if obligatorio:
            ops = next((e.get("options") for e in _dicts(c.get("extra")) if e.get("name") == n), None) or \
                  (c.get("genres") if n == "genre" else None)
            if n in ("search", "skip") or not isinstance(ops, list) or not ops:
                return None
            extra[n] = ops[0]
    return extra


def _addon_metas(a, tipo, cat, extra=None):
    def leer():
        out = []
        for m in _dicts(_addon_json(_addon_url(a, "catalog", tipo, cat, extra)).get("metas")):
            if not m.get("id") or not m.get("name"):
                continue
            out.append({"id": str(m["id"]), "tipo": m["type"] if isinstance(m.get("type"), str) and m["type"] else tipo,
                        "titulo": _texto(m["name"]), "anio": str(m.get("releaseInfo") or m.get("year") or "")[:9],
                        "miniatura": _http(m.get("poster")), "addon": a["manifest"].get("name")})
        return out
    return con_cache(("adc", a["url"], tipo, cat, json.dumps(extra or {}, sort_keys=True)), leer, ttl=3 * 3600)


def _en_paralelo(fn, cosas):
    def seguro(x):
        try:
            return fn(x)
        except Exception as e:
            print(f"  [YOTENGO] add-on: {repr(e)[:160]}", flush=True)
            return None
    if not cosas:
        return []
    with ThreadPoolExecutor(max_workers=min(8, len(cosas))) as ex:
        return list(ex.map(seguro, cosas))


def _da(a, recurso):
    return any((r.get("name") if isinstance(r, dict) else r) == recurso for r in a["manifest"].get("resources") or [])


def _addons_lista():
    puestos = {a["url"] for a in addons_guardados()}
    return {"addons": [{"id": a["id"], "nombre": a["manifest"].get("name"), "desc": _texto(a["manifest"].get("description"))[:300],
                        "logo": _http(a["manifest"].get("logo")), "version": str(a["manifest"].get("version") or ""),
                        "sitio": urllib.parse.urlparse(a["url"]).hostname,
                        "catalogos": bool(_addon_catalogos(a)),
                        "busca": any("search" in ex for _, ex in _addon_catalogos(a)),
                        "fuentes": _da(a, "stream"), "subs": _da(a, "subtitles")} for a in addons_guardados()],
            "sugeridos": [s for s in ADDONS_SUGERIDOS if s["url"] not in puestos]}


@app.get("/api/addons")
def api_addons():
    return jsonify(_addons_lista())


@app.post("/api/addons/<accion>")
def api_addons_editar(accion):
    d = request.get_json(force=True) or {}
    if accion == "agregar":
        u = re.sub(r"^stremio://", "https://", str(d.get("url") or "").strip(), flags=re.I)
        if u and "://" not in u:
            u = "https://" + u
        u = u.split("#")[0]
        base, _, consulta = u.partition("?")
        if not base.endswith("/manifest.json"):
            base = re.sub(r"/configure/?$", "", base).rstrip("/") + "/manifest.json"
        u = base + ("?" + consulta if consulta else "")
        if not _http(u):
            return jsonify({"error": "enlace"}), 400
        try:
            m = _addon_json(u)
        except Exception:
            return jsonify({"error": "no_responde"}), 502
        if not m.get("id") or not m.get("name") or not isinstance(m.get("resources") or [], list):
            return jsonify({"error": "no_es"}), 400
        if (m.get("behaviorHints") or {}).get("configurationRequired"):
            return jsonify({"error": "configurar", "pagina": base[:-len("manifest.json")] + "configure"}), 400
        m = {k: m[k] for k in ("id", "name", "version", "description", "logo", "resources", "types", "idPrefixes", "catalogs") if k in m}
        m["name"] = _texto(m["name"])[:60] or "Add-on"
        with lock:
            lista = [a for a in addons_guardados() if a["url"] != u]
            perfil["addons"] = lista + [{"id": uuid.uuid4().hex[:8], "url": u, "manifest": m}]
            guardar()
        return jsonify(ok=True, nombre=m["name"], **_addons_lista())
    if accion == "quitar":
        with lock:
            perfil["addons"] = [a for a in addons_guardados() if a["id"] != d.get("id")]
            guardar()
        return jsonify(ok=True, **_addons_lista())
    return jsonify({"error": "accion"}), 404


@app.get("/api/addons/filas")
def api_addons_filas():
    """Los catálogos de cada add-on que se pueden mostrar sin escribir nada."""
    pares = []
    for a in addons_guardados():                        # de cada add-on unos cuantos, para que salgan todos
        suyos = [(a, c, ex) for c, ex in _addon_catalogos(a)]
        pares += [(a, c, e) for a, c, e in ((a, c, _addon_abrir(c, ex)) for a, c, ex in suyos) if e is not None][:6]
    pares = pares[:40]
    res = _en_paralelo(lambda p: _addon_metas(p[0], p[1]["type"], p[1]["id"], p[2] or None), pares)
    return jsonify([{"addon": a["id"], "nombre": a["manifest"]["name"], "tipo": c["type"], "cat": c["id"],
                     "titulo": _texto(c.get("name")), "da": _da(a, "stream"), "videos": v[:24]} for (a, c, _), v in zip(pares, res) if v])


@app.get("/api/addons/catalogo")
def api_addons_catalogo():
    a = next((x for x in addons_guardados() if x["id"] == request.args.get("a")), None)
    tipo, cat, salto = request.args.get("tipo") or "", request.args.get("cat") or "", request.args.get("salto", 0, type=int)
    par = next(((c, ex) for c, ex in _addon_catalogos(a) if c["type"] == tipo and c["id"] == cat), None) if a else None
    if not par:
        return jsonify({"error": "catalogo"}), 404
    sigue = "skip" in par[1]
    if salto and not sigue:
        return jsonify({"videos": [], "sigue": False})
    try:
        v = _addon_metas(a, tipo, cat, {**(_addon_abrir(*par) or {}), **({"skip": salto} if salto else {})} or None)
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502
    return jsonify({"nombre": a["manifest"]["name"], "titulo": _texto(par[0].get("name")), "videos": v, "sigue": sigue and bool(v)})


@app.get("/api/addons/buscar")
def api_addons_buscar():
    q = (request.args.get("q") or "").strip()[:120]
    if not q:
        return jsonify([])
    palabras = _norm_titulo(q).split()

    def en_catalogo(p):
        a, c, ex = p
        if "search" in ex:
            falta = _addon_abrir(c, {n: ob for n, ob in ex.items() if n != "search"})
            return None if falta is None else _addon_metas(a, c["type"], c["id"], {**falta, "search": q})
        abrir_ = _addon_abrir(c, ex)                     # no trae buscador: se busca dentro de su lista
        if abrir_ is None or not palabras:
            return None
        return [v for v in _addon_metas(a, c["type"], c["id"], abrir_ or None)
                if all(w in _norm_titulo(v["titulo"]) for w in palabras)]
    # primero lo de tus complementos y al final el catálogo de fábrica
    res = _en_paralelo(en_catalogo, [(a, c, ex) for a in addons_con_base() for c, ex in _addon_catalogos(a)][:80])
    out, vistos = [], set()
    for v in (v for lista in res for v in lista or []):
        if (v["tipo"], v["id"]) not in vistos:          # la misma película en dos add-ons sale una vez
            vistos.add((v["tipo"], v["id"]))
            out.append(dict(v))
    # ¿Cuáles se pueden ver de verdad aquí? Se pregunta por cada una antes de mostrarlas.
    try:
        n = _norm_titulo(q)
        gratis = con_cache(("adiaq", n), lambda: archive_buscar(f"title:({n}) AND {_CINE_IA}", 150), ttl=12 * 3600) if n else []
    except Exception:
        gratis = []

    def revisar(v):
        if v["tipo"] == "movie" and (_archive_gratis(v["titulo"], v["anio"][:4], gratis)
                                     or (_es_libre(v["id"]) and _archive_libre(v["titulo"], v["anio"][:4]))):
            return "si"
        if v["tipo"] not in ("movie", "tv"):            # con episodios: las fuentes se ven al abrirla
            return "quiza" if v["tipo"] != "series" or any(_addon_ofrece(a, "stream", "series", v["id"]) for a in addons_guardados()) else "no"
        for a in addons_guardados():
            if _addon_ofrece(a, "stream", v["tipo"], v["id"]):
                try:
                    if any(_http(s.get("url")) or s.get("ytId") for s in _streams_de(a, v["tipo"], v["id"], 8)):
                        return "si"
                except Exception:
                    pass
        return "no"
    for v, r in zip(out[:40], _en_paralelo(revisar, out[:40])):
        v["ver"] = r or "no"
    return jsonify(out)


def _streams_de(a, tipo, ident, espera=20):
    return con_cache(("ads", a["url"], tipo, ident),
                     lambda: _dicts(_addon_json(_addon_url(a, "stream", tipo, ident), espera).get("streams")), ttl=600)


@app.get("/api/addons/ficha")
def api_addons_ficha():
    tipo, ident = request.args.get("tipo") or "", request.args.get("id") or ""
    if not tipo or not ident:
        return jsonify({"error": "id"}), 400

    def leer(a):
        return con_cache(("adm", a["url"], tipo, ident),
                         lambda: _addon_json(_addon_url(a, "meta", tipo, ident)).get("meta"), ttl=12 * 3600)
    m = next((x for x in _en_paralelo(leer, [a for a in addons_con_base() if _addon_ofrece(a, "meta", tipo, ident)])
              if isinstance(x, dict) and x.get("name")), None)
    if not m:                                           # sin add-on de fichas: basta con lo que trajo el catálogo
        for clave, (_, metas) in list(cache.items()):
            if isinstance(clave, tuple) and clave[0] == "adc":
                x = next((v for v in metas if v["id"] == ident and v["tipo"] == tipo), None)
                if x:
                    m = {"name": x["titulo"], "releaseInfo": x["anio"], "poster": x["miniatura"]}
                    break
    if not m:
        return jsonify({"error": "ficha"}), 404
    eps = []
    for v in _dicts(m.get("videos")) if tipo != "movie" else []:
        if v.get("id"):
            eps.append({"id": str(v["id"]), "t": v.get("season") if isinstance(v.get("season"), int) else 1,
                        "e": v.get("episode") or v.get("number"), "titulo": _texto(v.get("name") or v.get("title"))})
    eps.sort(key=lambda e: (e["t"] == 0, e["t"], e["e"] if isinstance(e["e"], int) else 9999))
    trailer = next((x.get("ytId") or x.get("source") for x in _dicts(m.get("trailerStreams")) + _dicts(m.get("trailers"))
                    if re.fullmatch(r"[\w-]{11}", str(x.get("ytId") or x.get("source") or ""))), None)
    generos = m.get("genres") or m.get("genre") or []
    reparto = m.get("cast") or []
    return jsonify({"titulo": _texto(m["name"]), "anio": str(m.get("releaseInfo") or m.get("year") or "")[:9],
                    "miniatura": _http(m.get("poster")), "descripcion": _texto(m.get("description"))[:3000],
                    "duracion": _texto(m.get("runtime")), "nota": str(m.get("imdbRating") or "")[:4], "trailer": trailer,
                    "generos": [_texto(g) for g in generos[:5]] if isinstance(generos, list) else [],
                    "reparto": [_texto(g) for g in reparto[:6]] if isinstance(reparto, list) else [], "episodios": eps[:3000],
                    "directo": str((m.get("behaviorHints") or {}).get("defaultVideoId") or ident)
                    if isinstance(m.get("behaviorHints") or {}, dict) else ident})


def _streams_en_ficha(ident):
    """Algunos add-ons traen el enlace dentro de la propia ficha, no aparte."""
    for clave, (_, m) in list(cache.items()):
        if isinstance(clave, tuple) and clave[0] == "adm" and isinstance(m, dict):
            for v in _dicts(m.get("videos")):
                if str(v.get("id")) == ident and v.get("streams"):
                    return next((a for a in addons_guardados() if a["url"] == clave[1]), None), _dicts(v["streams"])
    return None, []


@app.get("/api/addons/subs")
def api_addons_subs():
    """Subtítulos que dan los add-ons. El idioma va al final del enlace (#/spa.srt) para que la página sepa cuál es."""
    tipo, ident = request.args.get("tipo") or "", request.args.get("id") or ""
    if not tipo or not ident:
        return jsonify([])
    lista = [a for a in addons_guardados() if _addon_ofrece(a, "subtitles", tipo, ident)]
    res = _en_paralelo(lambda a: con_cache(("adsub", a["url"], tipo, ident),
                       lambda: _dicts(_addon_json(_addon_url(a, "subtitles", tipo, ident), 8).get("subtitles")), ttl=3600), lista)
    out = [(re.sub(r"[^a-z-]", "", str(s.get("lang") or "").lower())[:12], s["url"].split("#")[0])
           for ss in res for s in ss or [] if _http(s.get("url"))]
    out.sort(key=lambda x: not x[0].startswith("en"))
    return jsonify([f"{u}#/{l or 'x'}.srt" for l, u in out[:200]])


_CINE_IA = "collection:(feature_films OR silent_films)"


def _norm_titulo(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _es_libre(ident):
    """¿Está en el catálogo de dominio público? Entonces se busca en todo el Internet Archive, no solo en su colección de cine."""
    a = next((a for a in addons_guardados() if a["url"] == ADDONS_SUGERIDOS[1]["url"]), None)
    try:
        return bool(a) and any(v["id"] == ident for c, ex in _addon_catalogos(a)
                               for v in _addon_metas(a, c["type"], c["id"], _addon_abrir(c, ex) or None))
    except Exception:
        return False


def _archive_libre(titulo, anio):
    n = _norm_titulo(titulo)
    if not n or not re.fullmatch(r"\d{4}", anio):
        return []
    out = []
    for v in con_cache(("adial", n, anio), lambda: archive_buscar(f'title:("{n}") AND (title:({anio}) OR year:({anio}))', 40), ttl=12 * 3600):
        suyo = _norm_titulo(v["titulo"])
        if suyo.startswith(n) and not re.search(r"\b(trailer|clip|review|resena|podcast|commentary|part|parte|scene|soundtrack|remake|reaction)\b", suyo[len(n):]):
            out.append({"addon": "Internet Archive", "nombre": v["titulo"], "detalle": "", "video": v["id"]})
    return out[:4]


def _archive_gratis(titulo, anio, videos=None):
    """La misma película en el Internet Archive: mismo título y mismo año (con uno de diferencia)."""
    norm, n = _norm_titulo, _norm_titulo(titulo)
    if not n or not re.fullmatch(r"\d{4}", anio):
        return []
    out = []
    if videos is None:
        videos = con_cache(("adia", n, anio), lambda: archive_buscar(f'title:("{n}") AND {_CINE_IA}', 30), ttl=12 * 3600)
    for v in videos:
        enano = re.search(r"\b(18|19|20)\d\d\b", v["titulo"])
        suyo = v["anio"] or (enano.group(0) if enano else "")
        limpio = norm(re.sub(r"[(\[].*?[)\]]|\b(18|19|20)\d\d\b", " ", v["titulo"]))
        if limpio == n and suyo.isdigit() and abs(int(suyo) - int(anio)) <= 1:
            out.append({"addon": "Internet Archive", "nombre": v["titulo"], "detalle": "", "video": v["id"]})
    return out[:4]


@app.get("/api/addons/fuentes")
def api_addons_fuentes():
    """Dónde ver la película o el episodio. Los torrents solo se cuentan: aquí no se reproducen."""
    tipo, ident = request.args.get("tipo") or "", request.args.get("id") or ""
    if not tipo or not ident:
        return jsonify({"error": "id"}), 400
    lista = [a for a in addons_guardados() if _addon_ofrece(a, "stream", tipo, ident)]
    res = _en_paralelo(lambda a: _streams_de(a, tipo, ident), lista)
    fuentes, torrents, caidos = [], 0, []
    duena, dentro = _streams_en_ficha(ident)
    if duena and dentro:
        lista, res = lista + [duena], list(res) + [dentro]
    if tipo == "movie":
        fuentes += (_en_paralelo(lambda x: _archive_gratis(*x),
                                 [(request.args.get("titulo") or "", (request.args.get("anio") or "")[:4])])[0] or [])
        if not fuentes and _es_libre(ident):
            fuentes += _en_paralelo(lambda x: _archive_libre(*x),
                                    [(request.args.get("titulo") or "", (request.args.get("anio") or "")[:4])])[0] or []
    for a, ss in zip(lista, res):
        if ss is None:
            caidos.append(a["manifest"]["name"])
        for s in ss or []:
            f = {"addon": a["manifest"]["name"], "nombre": _texto(s.get("name")),
                 "detalle": _texto(s.get("description") or s.get("title"))[:300]}
            if _http(s.get("url")):
                f["video"] = id_web(s["url"])
                pistas = s.get("behaviorHints") if isinstance(s.get("behaviorHints"), dict) else {}
                f["dudosa"] = bool(pistas.get("notWebReady"))
            elif re.fullmatch(r"[\w-]{11}", str(s.get("ytId") or "")):
                f["video"] = s["ytId"]
            elif (dentro_ := re.match(r"stremio:///detail/([^/]+)/([^/?#]+)", str(s.get("externalUrl") or ""))):
                f["ficha"] = urllib.parse.unquote(dentro_.group(1)) + ":" + urllib.parse.unquote(dentro_.group(2))
            elif _http(s.get("externalUrl")):
                f["fuera"] = s["externalUrl"]
            else:
                torrents += bool(s.get("infoHash"))
                continue
            fuentes.append(f)
    return jsonify({"fuentes": fuentes[:80], "torrents": torrents, "caidos": caidos, "con_fuentes": len(lista)})


# ------------------------------------------------------------------ deportes (resúmenes oficiales + enlaces a lo en vivo)
DEPORTES_BASE = [
    {"id": "f1", "nombre": "Fórmula 1", "canal": "https://www.youtube.com/@Formula1", "busqueda": "",
     "envivo": [["F1 TV", "https://f1tv.formula1.com"], ["Disney+ (ESPN)", "https://www.disneyplus.com"]]},
    {"id": "ufc", "nombre": "UFC", "canal": "https://www.youtube.com/@ufc", "busqueda": "",
     "envivo": [["UFC Fight Pass", "https://ufcfightpass.com"]]},
]


def deportes_guardados():
    if "deportes" not in perfil:
        perfil["deportes"] = json.loads(json.dumps(DEPORTES_BASE))
    return perfil["deportes"]


def videos_deporte(d):
    if d.get("canal"):
        try:
            r = con_cache(("dep", d["canal"]), lambda: extraer(d["canal"].rstrip("/") + "/videos", n=16), ttl=1800)
            for v in r:
                v["canal"] = v["canal"] or d["nombre"]
                v["canal_url"] = v["canal_url"] or d["canal"]
            if r:
                return r
        except Exception:
            pass
    q = d.get("busqueda") or (d["nombre"] + " highlights")
    return con_cache(("depb", q.lower()), lambda: extraer(f"ytsearch16:{q}"), ttl=1800)


@app.get("/api/deportes")
def api_deportes():
    lista = deportes_guardados()
    def seguro(d):
        try:
            return videos_deporte(d)
        except Exception:
            return []
    with ThreadPoolExecutor(max_workers=6) as ex:
        res = list(ex.map(seguro, lista))
    return jsonify([dict(d, videos=r) for d, r in zip(lista, res)])


@app.post("/api/deportes/<accion>")
def api_deportes_editar(accion):
    d = request.get_json(force=True)
    with lock:
        lista = deportes_guardados()
        if accion == "agregar":
            nombre = (d.get("nombre") or "").strip()[:60]
            fuente = (d.get("fuente") or "").strip()
            if not nombre:
                return jsonify({"error": "nombre"}), 400
            es_canal = bool(re.match(r"https?://(www\.|m\.)?youtube\.com/(@|channel/|c/|user/)", fuente))
            enlace = (d.get("envivo") or "").strip()
            lista.append({"id": uuid.uuid4().hex[:8], "nombre": nombre,
                          "canal": fuente.split("?")[0] if es_canal else "",
                          "busqueda": "" if es_canal else (fuente or nombre + " highlights"),
                          "envivo": [["Ver en vivo", enlace]] if re.match(r"https?://", enlace) else []})
        elif accion == "quitar":
            perfil["deportes"] = [x for x in lista if x["id"] != d.get("id")]
        elif accion == "restaurar":
            perfil["deportes"] = json.loads(json.dumps(DEPORTES_BASE))
        guardar()
    return jsonify(ok=True)


# ------------------------------------------------------------------ identificar temas de un set (Shazam)
# POST /api/identificar {url, paso}: baja el audio del set y reconoce un trozo cada `paso` segundos.
# GET /api/identificar: avance y resultado. Usa un Python aparte (.venv_shazam) para no tocar el de YOTENGO.
_ident = {"estado": "libre"}


def _parar_identificar():
    if ES_WIN:
        orden = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*identificar.py*' } | "
                 "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
        subprocess.run(["powershell", "-NoProfile", "-Command", orden], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    else:
        subprocess.run(["pkill", "-f", str(BASE / "identificar.py")], capture_output=True)


def _uv():
    for c in [shutil.which("uv"), str(Path.home() / ".local/bin/uv"), str(Path.home() / ".local/bin/uv.exe")]:
        if c and Path(c).exists():
            return c
    return None


def _trabajo_identificar(url, paso, largo=12, inicio=20, fin=0, retomar=True):
    carpeta = BASE / "_para_borrar" / "identificar"
    carpeta.mkdir(parents=True, exist_ok=True)
    try:
        py = python_de(BASE / ".venv_shazam")
        if not py.exists() or subprocess.run([str(py), "-c", "import shazamio"], capture_output=True).returncode:
            _ident["estado"] = "instalando shazamio"
            uv = _uv()
            if not py.exists():
                subprocess.run([uv, "venv", "--python", "3.12", str(BASE / ".venv_shazam")], capture_output=True, timeout=600)
            r = subprocess.run([uv, "pip", "install", "-q", "--python", str(py), "shazamio"], capture_output=True, text=True, timeout=900)
            if r.returncode:
                raise Exception("no se pudo instalar shazamio: " + (r.stderr or "")[-300:])
        _ident["estado"] = "bajando audio"
        nombre = re.sub(r"\W+", "_", url)[-60:]
        existentes = [p for p in carpeta.glob(nombre + ".*") if p.suffix not in (".part", ".json", ".ytdl")]
        if existentes:
            archivo = existentes[0]
        else:
            opts = {"quiet": True, "no_warnings": True, "format": "bestaudio/best",
                    "outtmpl": str(carpeta / (nombre + ".%(ext)s"))}
            try:
                with yt_dlp.YoutubeDL(opts) as y:
                    info = y.extract_info(url, download=True)
                    archivo = Path(y.prepare_filename(info))
            except Exception:
                # videos con restricción de edad o verificación: reintenta con la sesión de Chrome
                opts.update({k: v for k, v in opciones_base(True).items() if k == "cookiesfrombrowser"})
                with yt_dlp.YoutubeDL(opts) as y:
                    info = y.extract_info(url, download=True)
                    archivo = Path(y.prepare_filename(info))
        _ident["estado"] = "reconociendo"
        _parar_identificar()   # no dejar dos a la vez
        salida = carpeta / (nombre + f"_{int(time.time())}.json")
        _ident["salida"] = str(salida)
        r = subprocess.run([str(py), str(BASE / "identificar.py"), str(archivo), str(salida), str(paso), str(largo), str(inicio), str(fin), "1" if retomar else "0"],
                           capture_output=True, text=True, timeout=6 * 3600, env=os.environ.copy())
        if r.returncode:
            raise Exception((r.stderr or "")[-400:])
        _ident["estado"] = "listo"
    except Exception as e:
        _ident["estado"] = "error"
        _ident["error"] = str(e)[-500:]


@app.post("/api/identificar")
def api_identificar_iniciar():
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify(error="solo local"), 403
    d = request.get_json(force=True) or {}
    if _ident.get("estado") in ("instalando shazamio", "bajando audio", "reconociendo"):
        return jsonify(error="ya hay uno en curso", **{k: v for k, v in _ident.items() if k != "salida"})
    _ident.clear()
    _ident.update(estado="empezando", url=d.get("url"))
    threading.Thread(target=_trabajo_identificar, args=(d["url"], int(d.get("paso") or 60), int(d.get("largo") or 12), int(d.get("inicio") or 20), int(d.get("fin") or 0), bool(d.get("retomar", True))), daemon=True).start()
    return jsonify(ok=True)


@app.post("/api/identificar/parar")
def api_identificar_parar():
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify(error="solo local"), 403
    _parar_identificar()
    _ident.update(estado="libre")
    return jsonify(ok=True)


@app.get("/api/identificar")
def api_identificar_estado():
    out = {"estado": _ident.get("estado"), "error": _ident.get("error"), "url": _ident.get("url")}
    s = _ident.get("salida")
    if s and Path(s).exists():
        try:
            out["resultado"] = json.loads(Path(s).read_text())
        except Exception:
            pass
    return jsonify(out)


@app.get("/api/version")
def api_version():
    # "pagina" cambia cada vez que se actualiza la página: la app abierta se recarga sola
    try:
        pagina = int((BASE / "static" / "index.html").stat().st_mtime)
    except OSError:
        pagina = 0
    return jsonify(version=VERSION, pagina=pagina)


# ---- Sin censura: el video oficial suele venir "limpio" (le quitan las groserías). Si el disco tiene la
# versión explícita, la página pone ESE audio encima del video, alineado tramo por tramo.
SINCENSURA = BASE / "sincensura"
_sinc_estado = {}                      # vid -> "buscando"
_sinc_candado = threading.Semaphore(2)  # dos a la vez como mucho (es bajar dos audios y compararlos)
_SINC_FPS = 100


def _ytm_canciones(q):
    """Canciones de YouTube Music, con la marca E (explícita) que YouTube Music pone a cada una."""
    cuerpo = {"context": {"client": {"clientName": "WEB_REMIX", "clientVersion": "1.20241127.01.00",
                                     "hl": (perfil["config"].get("idioma") or "es")[:2]}},
              "query": q, "params": "EgWKAQIIAWoKEAkQBRAKEAMQBA%3D%3D"}      # filtro: solo canciones
    req = urllib.request.Request("https://music.youtube.com/youtubei/v1/search?prettyPrint=false",
                                 data=json.dumps(cuerpo).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": NAV_UA,
                                          "Origin": "https://music.youtube.com"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    out = []

    def rec(o):
        if isinstance(o, dict):
            r_ = o.get("musicResponsiveListItemRenderer")
            if r_:
                vid = (r_.get("playlistItemData") or {}).get("videoId")
                cols = ["".join(x.get("text", "") for x in
                                ((c.get("musicResponsiveListItemFlexColumnRenderer") or {}).get("text") or {}).get("runs") or [])
                        for c in r_.get("flexColumns") or []]
                if vid and cols:
                    sub = cols[1] if len(cols) > 1 else ""
                    m = re.search(r"(\d+):(\d\d)\s*$", sub)
                    out.append({"id": vid, "titulo": cols[0], "datos": sub,
                                "duracion": int(m.group(1)) * 60 + int(m.group(2)) if m else None,
                                "explicito": "MUSIC_EXPLICIT_BADGE" in json.dumps(r_)})
                return
            for v in o.values():
                rec(v)
        elif isinstance(o, list):
            for v in o:
                rec(v)
    rec(d)
    return out


_SIN_FEAT = re.compile(r"\s*[\(\[](ft\.?|feat\.?|featuring|con|with)\s[^\)\]]*[\)\]]|\s+(ft\.?|feat\.?|featuring)\s.*$", re.I)
_RUIDO_VIDEO = re.compile(r"\s*[\(\[][^\)\]]*\b(official|oficial|video|v[ií]deo|audio|lyrics?|letra|hd|4k|explicit|"
                          r"expl[ií]cit[oa]|clean|uncensored|dirty)\b[^\)\]]*[\)\]]", re.I)


def _artista_y_cancion(info):
    titulo = info.get("title") or ""
    canal = re.sub(r"\s*(-\s*Topic|VEVO|Official|Oficial)$", "", info.get("channel") or info.get("uploader") or "", flags=re.I).strip()
    artista, cancion = info.get("artist") or info.get("creator"), info.get("track")
    if not (artista and cancion):
        t = _RUIDO_VIDEO.sub(" ", titulo)
        for sep in (" - ", " – ", " — ", " | "):
            if sep in t:
                izq, der = t.split(sep, 1)
                artista, cancion = izq, der
                if canal and sim(der, canal) >= 0.6 and sim(izq, canal) < 0.6:
                    artista, cancion = der, izq
                break
        else:
            artista, cancion = canal, t
    artista = _SIN_FEAT.sub(" ", artista.split(",")[0]).strip()
    cancion = " ".join(_SIN_FEAT.sub(" ", _RUIDO_VIDEO.sub(" ", cancion)).split())
    return artista, cancion


def _sinc_bandas(ruta):
    """Huella del audio: 29 bandas de frecuencia, 100 veces por segundo."""
    import numpy as np
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(ruta), "-vn", "-ac", "1", "-ar", "8000",
                        "-f", "s16le", "-"], capture_output=True, timeout=600)
    a = np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768
    W, hop = 512, 80
    n = (len(a) - W) // hop
    if n <= 0:
        return np.zeros((0, 29), np.float32)
    S = np.empty((n, W // 2 + 1), np.float32)
    win = np.hanning(W).astype(np.float32)
    for k in range(0, n, 4000):
        idx = np.arange(k, min(n, k + 4000))[:, None] * hop + np.arange(W)[None, :]
        S[k:k + len(idx)] = np.abs(np.fft.rfft(a[idx] * win, axis=1))
    e = np.unique(np.geomspace(3, 256, 30).astype(int))
    B = np.log1p(np.stack([S[:, e[i]:e[i + 1]].mean(1) for i in range(len(e) - 1)], 1) * 100)
    B = B - B.mean(0)
    return B / (B.std(0) + 1e-9)


def _sinc_tramos(Bv, Bi, minimo=0.6, salto=0.25):
    """En qué partes del video suena el disco, y con qué desfase: [desde, hasta, desfase_al_inicio, desfase_al_final, parecido].
    Ventanas de 3 s; el video puede tener intros, escenas habladas o el coro repetido: se sigue el hilo con Viterbi."""
    import numpy as np
    W, F = 3 * _SINC_FPS, _SINC_FPS
    n = len(Bi)
    if n < W or len(Bv) < W:
        return []
    N = 1 << int(np.ceil(np.log2(n + W)))
    FI = np.fft.rfft(Bi, N, axis=0)
    c2 = np.cumsum(np.r_[np.zeros((1, Bi.shape[1])), Bi * Bi], 0)
    e = (c2[W:] - c2[:-W]).sum(1)
    d = []
    for t0 in range(0, len(Bv) - W, F):
        x = Bv[t0:t0 + W]
        c = np.fft.irfft(FI * np.fft.rfft(x[::-1], N, axis=0), N, axis=0)[W - 1:n].sum(1)
        r = c / np.sqrt((x * x).sum() * e[:len(c)] + 1e-9)
        j = int(np.argmax(r))
        d.append((t0 / F, (j - t0) / F, float(r[j])))
    seguros = sorted(o for _, o, r in d if r >= 0.85)
    grupos = []
    for o in seguros:
        if not grupos or o - grupos[-1][-1] > 0.3:
            grupos.append([o])
        else:
            grupos[-1].append(o)
    cand = [float(np.median(g)) for g in grupos if len(g) >= 3]
    if not cand:
        return []

    def r_en(t, off):
        a, b = int(t * F), int(round((t + off) * F))
        if b < 0 or b + W > len(Bi) or a + W > len(Bv):
            return -1.0
        X, Y = Bv[a:a + W], Bi[b:b + W]
        return float((X * Y).sum() / np.sqrt((X * X).sum() * (Y * Y).sum() + 1e-9))
    T, K = len(d), len(cand)
    R = np.full((T, K + 1), minimo)               # el último estado: "aquí no" (queda el audio del video)
    O = np.zeros((T, K))
    for i, (t, _, _) in enumerate(d):
        for k, c in enumerate(cand):
            mejor = max((r_en(t, c + dd), c + dd) for dd in np.arange(-0.1, 0.11, 0.02))
            R[i, k], O[i, k] = mejor
    P = np.zeros((T, K + 1))
    atras = np.zeros((T, K + 1), int)
    P[0] = R[0]
    for i in range(1, T):
        for k in range(K + 1):
            s = P[i - 1] - salto
            s[k] += salto
            atras[i, k] = int(np.argmax(s))
            P[i, k] = s[atras[i, k]] + R[i, k]
    camino = [int(np.argmax(P[-1]))]
    for i in range(T - 1, 0, -1):
        camino.append(atras[i, camino[-1]])
    camino = camino[::-1]
    res, i = [], 0
    while i < T:
        k, j = camino[i], i
        while j + 1 < T and camino[j + 1] == k:
            j += 1
        if k < K and j - i + 1 >= 3:
            t = np.array([d[x][0] for x in range(i, j + 1)])
            o = O[i:j + 1, k]
            a, b = np.polyfit(t, o, 1) if len(t) > 3 else (0.0, float(np.median(o)))   # deriva lenta
            ini = t[0] + 1.5 if i > 0 else 0.0
            fin = t[-1] + 1.5 if j < T - 1 else len(Bv) / F
            res.append([round(float(ini), 2), round(float(fin), 2), round(float(a * ini + b), 3),
                        round(float(a * fin + b), 3), round(float(R[i:j + 1, k].mean()), 2)])
        i = j + 1
    return res


def _sinc_hacer(vid):
    archivo = SINCENSURA / f"{vid}.json"
    tmp = []
    try:
        info = info_video(vid)
        dur = info.get("duration") or 0
        canal = info.get("channel") or info.get("uploader") or ""
        res = {"estado": "no", "t": time.time()}
        if "Music" not in (info.get("categories") or []) or canal.endswith(" - Topic") or info.get("is_live") \
                or not (60 <= dur <= 1200):
            res["motivo"] = "no es un video de música"
        else:
            artista, cancion = _artista_y_cancion(info)
            res.update(artista=artista, cancion=cancion)
            cands = []
            for x in _ytm_canciones(f"{artista} {cancion}")[:10]:
                if not x["explicito"] or x["id"] == vid:
                    continue
                if sim(_SIN_FEAT.sub(" ", x["titulo"]), cancion) < 0.75 or _versiones(x["titulo"]) != _versiones(cancion):
                    continue
                if not (nombre_dentro(artista, x["datos"]) or sim(x["datos"].split("•")[0], artista) >= 0.6):
                    continue
                if x["duracion"] and dur and x["duracion"] > dur + 20:
                    continue                          # el disco no puede durar más que el video
                cands.append(x)
            res["candidatos"] = [c["id"] for c in cands]
            if not cands:
                res["motivo"] = "el disco no tiene versión explícita"
            else:
                SINCENSURA.mkdir(exist_ok=True)
                rv = SINCENSURA / f"_{vid}.audio"
                tmp.append(rv)
                _bajar_audio_youtube(vid, rv)
                Bv = _sinc_bandas(rv)
                for c in cands[:2]:
                    ra = SINCENSURA / f"_{c['id']}.audio"
                    tmp.append(ra)
                    _bajar_audio_youtube(c["id"], ra)
                    tr = _sinc_tramos(Bv, _sinc_bandas(ra))
                    cubierto = sum(x[1] - x[0] for x in tr)
                    if tr and cubierto >= 0.25 * max(dur, 1) and max(x[4] for x in tr) >= 0.85:
                        res = {"estado": "listo", "id": c["id"], "titulo": c["titulo"], "tramos": [x[:4] for x in tr],
                               "parecido": [x[4] for x in tr], "t": time.time(), "artista": artista, "cancion": cancion}
                        break
                else:
                    res["motivo"] = "el audio del disco no coincide con el del video"
        SINCENSURA.mkdir(exist_ok=True)
        archivo.write_text(json.dumps(res, ensure_ascii=False))
    except Exception as e:
        print("sin censura", vid, e)
    finally:
        for f in tmp:
            try:
                f.unlink()
            except Exception:
                pass
        _sinc_estado.pop(vid, None)


def _sinc_tarea(vid):
    with _sinc_candado:
        _sinc_hacer(vid)


@app.get("/api/sincensura/<vid>")
def api_sincensura(vid):
    """Si el video viene censurado y el disco tiene la versión explícita: qué audio poner encima y en qué tramos."""
    if not re.fullmatch(r"[\w-]{11}", vid):
        return jsonify({"estado": "no"})
    archivo = SINCENSURA / f"{vid}.json"
    if archivo.exists():
        try:
            d = json.loads(archivo.read_text())
            if d.get("estado") == "listo" or time.time() - d.get("t", 0) < 7 * 86400:
                return jsonify(d)
        except Exception:
            pass
    if vid not in _sinc_estado:
        _sinc_estado[vid] = "buscando"
        HiloConCuenta(target=_sinc_tarea, args=(vid,), daemon=True).start()
    return jsonify({"estado": "buscando"})


# ------------------------------------------------------------------ VER EN EL TV (Chromecast / Google TV)
# El Chromecast no puede abrir los enlaces de YouTube que usa la app (están atados a esta Mac y vienen con
# el video y el audio por separado). Por eso la Mac los junta con ffmpeg en un MP4 (H.264 + AAC, hasta
# 1080p) y se lo pasa al TV por el Wi-Fi de la casa, en un puerto aparte que SOLO sirve esto y pide una clave.
TV_PUERTO = 5056
TV_CLAVE = secrets.token_urlsafe(16)          # cambia cada vez que abre YOTENGO
tv_app = Flask("yotengo_tv")


def _ip_casa():
    s_ = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s_.connect(("8.8.8.8", 80))
        return s_.getsockname()[0]
    except Exception:
        return None
    finally:
        s_.close()


@app.get("/api/tv/<vid>")
def api_tv(vid):
    """Le da a la página el enlace que va a abrir el TV."""
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"error": "solo desde la Mac"}), 403
    ip = _ip_casa()
    if not ip:
        return jsonify({"error": "sin red"}), 503
    try:
        info = info_video(vid)
        if es_vivo(info):
            return jsonify({"error": "en vivo"}), 400
        elegir_fuentes(info, "1080", compat=True)       # que haya algo que mandar
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502
    try:
        t = max(0, int(float(request.args.get("t") or 0)))
    except ValueError:
        t = 0
    cal = request.args.get("calidad") or "max"
    cal = "1080" if cal in ("", "max") or not cal.isdigit() else str(min(int(cal), 1080))
    return jsonify({"url": f"http://{ip}:{TV_PUERTO}/tv/{TV_CLAVE}/{vid}.mp4?t={t}&calidad={cal}",
                    "tipo": "video/mp4", "duracion": info.get("duration"), "desde": t})


def _cabeceras_ff(cab):
    cab = dict(cab or {})
    cab.setdefault("User-Agent", "Mozilla/5.0")
    cab.pop("Accept-Encoding", None)
    return "".join(f"{k}: {v}\r\n" for k, v in cab.items())


@tv_app.route("/tv/<clave>/<vid>.mp4", methods=["GET", "HEAD"])
def tv_flujo(clave, vid):
    if not secrets.compare_digest(clave, TV_CLAVE):
        return Response(status=404)
    try:
        t = max(0.0, float(request.args.get("t") or 0))
    except ValueError:
        t = 0.0
    cal = request.args.get("calidad") or "1080"
    cab = {"Content-Type": "video/mp4", "Cache-Control": "no-store", "Access-Control-Allow-Origin": "*"}
    if request.method == "HEAD":
        return Response(status=200, headers=cab)
    try:
        r = elegir_fuentes(info_video(vid), cal, compat=True)
    except Exception as e:
        print(f"  [YOTENGO] TV {vid}: {str(e)[:150]}", flush=True)
        return Response(status=502)
    orden = ["ffmpeg", "-nostdin", "-loglevel", "error"]
    if r.get("separado"):
        orden += ["-headers", _cabeceras_ff(r.get("_cab_v")), "-ss", str(t), "-i", r["video"],
                  "-headers", _cabeceras_ff(r.get("_cab")), "-ss", str(t), "-i", r["audio"],
                  "-map", "0:v:0", "-map", "1:a:0"]
    else:
        orden += ["-headers", _cabeceras_ff(r.get("_cab")), "-ss", str(t), "-i", r["video"]]
    orden += ["-c", "copy", "-movflags", "frag_keyframe+empty_moov+default_base_moof", "-f", "mp4", "pipe:1"]

    def trozos():
        # YouTube rechaza los enlaces recién hechos durante unos segundos: si ffmpeg no saca nada, se reintenta
        for intento in range(5):
            proc = subprocess.Popen(orden, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            primero = proc.stdout.read(64 * 1024)
            if primero:
                break
            proc.wait()
            time.sleep((1, 1.5, 2, 3, 0)[intento])
        else:
            return
        yield primero
        try:
            while True:
                b_ = proc.stdout.read(64 * 1024)
                if not b_:
                    break
                yield b_
        finally:
            proc.kill()                      # el TV cortó (cambió de canción, se adelantó o lo apagaron)
            proc.wait()
    return Response(trozos(), status=200, headers=cab)


def _servir_tv():
    from werkzeug.serving import make_server
    try:
        make_server("0.0.0.0", TV_PUERTO, tv_app, threaded=True).serve_forever()
    except Exception as e:
        print(f"  [YOTENGO] no pude abrir el puerto {TV_PUERTO} para el TV: {e}", flush=True)


# ------------------------------------------------------------------ CELULAR POR EL WI-FI DE LA CASA
# Puerto aparte que sirve la misma app a los celulares del mismo Wi-Fi. Está APAGADO hasta que se activa desde
# la Mac (En tu celular), y solo entra quien trae la clave del código QR (queda guardada como cookie).
WIFI_PUERTO = 5057
WIFI_FILE = BASE / "wifi.json"
_wifi = {"clave": None, "sirviendo": False, "error": None}
_wifi_candado = threading.Lock()
_WIFI_SUENA = ("/api/fuentes/", "/api/archivo/", "/api/flujo/", "/api/hls/", "/api/vivo/", "/api/web/", "/api/offline/", "/api/album/")
_despierta = {"t": 0.0, "proc": None}


def _wifi_cargar():
    try:
        _wifi["clave"] = json.loads(WIFI_FILE.read_text("utf-8")).get("clave") or None
    except Exception:
        _wifi["clave"] = None
    return _wifi["clave"]


def _mantener_despierta():
    """Mientras el celular pone música, la Mac no se duerme sola (20 min desde la última canción)."""
    if sys.platform != "darwin" or time.time() - _despierta["t"] < 120:
        return
    _despierta["t"] = time.time()
    viejo = _despierta["proc"]
    try:
        _despierta["proc"] = subprocess.Popen(["caffeinate", "-i", "-t", "1200"])
        if viejo:
            viejo.terminate()
            viejo.wait(timeout=2)
    except Exception:
        pass


_WIFI_NO = """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>YOTENGO</title><body style="font:18px/1.5 system-ui;padding:40px 24px;background:#f3efe6;color:#222">
<h1 style="color:#c2410c">YOTENGO</h1><p>Para entrar, escanea el código QR que sale en tu computadora:
YOTENGO › En tu celular.</p></body></html>"""


def _wifi_app(environ, start_response):
    from werkzeug.wrappers import Request
    req, ruta, clave = Request(environ), environ.get("PATH_INFO") or "/", _wifi["clave"]

    def vale(x):
        return bool(clave) and secrets.compare_digest((x or "").encode(), clave.encode())
    if ruta.startswith("/c/") and req.method in ("GET", "HEAD"):
        partes = ruta.split("/")
        if vale(partes[2]):
            base = f"/c/{clave}"
            if partes[3:] == ["manifest.json"]:
                # El ícono de la pantalla de inicio no comparte cookies con el navegador: abre con la clave puesta
                m = json.loads((BASE / "static" / "manifest.json").read_text("utf-8"))
                m["start_url"] = base
                r = Response(json.dumps(m, ensure_ascii=False), mimetype="application/manifest+json")
            else:
                pagina = (BASE / "static" / "index.html").read_text("utf-8")
                r = Response(pagina.replace('href="/manifest.json"', f'href="{base}/manifest.json"', 1), mimetype="text/html")
                r.set_cookie("yt_wifi", clave, max_age=10 * 365 * 24 * 3600, httponly=True, samesite="Lax")
            r.headers["Cache-Control"] = "no-store"
            r.headers["Referrer-Policy"] = "no-referrer"
            return r(environ, start_response)
    elif vale(req.cookies.get("yt_wifi")):
        if ruta.startswith(_WIFI_SUENA):
            _mantener_despierta()
        return app.wsgi_app(environ, start_response)
    elif re.fullmatch(r"/icono-\d+\.png", ruta):
        return app.wsgi_app(environ, start_response)
    return Response(_WIFI_NO, status=403, mimetype="text/html")(environ, start_response)


def _servir_wifi():
    from werkzeug.serving import make_server
    with _wifi_candado:
        if _wifi["sirviendo"] or not _wifi["clave"]:
            return
        try:
            servidor = make_server("0.0.0.0", WIFI_PUERTO, _wifi_app, threaded=True)
        except (Exception, SystemExit) as e:
            _wifi["error"] = str(e)[:200]
            print(f"  [YOTENGO] no pude abrir el puerto {WIFI_PUERTO} para el celular: {e}", flush=True)
            return
        _wifi.update(sirviendo=True, error=None)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()


def _nombre_casa():
    """Nombre fijo de la Mac en el Wi-Fi (algo.local): no cambia aunque el router le dé otra dirección."""
    if sys.platform != "darwin":
        return None
    try:
        n = subprocess.run(["scutil", "--get", "LocalHostName"], capture_output=True, text=True, timeout=5).stdout.strip()
        return n + ".local" if n else None
    except Exception:
        return None


@app.post("/api/movil/wifi")
def api_movil_wifi():
    """Activa la entrada por Wi-Fi y da los códigos QR. {"nueva": true} cambia la clave y saca a todos."""
    if request.remote_addr not in ("127.0.0.1", "::1") or (request.host or "").split(":")[0] not in ("127.0.0.1", "localhost"):
        return jsonify(error="solo desde la Mac"), 403
    d = request.get_json(force=True) or {}
    if d.get("nueva") or not (_wifi["clave"] or _wifi_cargar()):
        clave = secrets.token_urlsafe(12)
        fd = os.open(WIFI_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({"clave": clave}, f)
        _wifi["clave"] = clave
    _servir_wifi()
    ip, nombre = _ip_casa(), _nombre_casa()
    if not _wifi["sirviendo"] or not ip:
        return jsonify({"estado": "error", "aviso": _wifi["error"] or "sin red"})
    por_ip = f"http://{ip}:{WIFI_PUERTO}/c/{_wifi['clave']}"
    url = f"http://{nombre}:{WIFI_PUERTO}/c/{_wifi['clave']}" if nombre else por_ip
    return jsonify({"estado": "listo", "url": url, "qr": qr_svg(url),
                    "url2": por_ip if nombre else None, "qr2": qr_svg(por_ip) if nombre else None})


# ---- Botón Actualizar: mira si en GitHub hay una versión más nueva y la instala con un clic (sin cuenta).
# La versión lleva números al principio (año.mes.día.vuelta-nombre): solo se ofrece si es MAYOR que la de aquí.
ACT_VERSION = "https://raw.githubusercontent.com/anggeloberdejo1-byte/YOTENGO/main/server.py"
ACT_ZIP = "https://github.com/anggeloberdejo1-byte/YOTENGO/archive/refs/heads/main.zip"
_act = {"vista": None, "t": 0.0, "ocupado": False}
_act_lock = threading.Lock()


def _num_version(v):
    return tuple(int(n) for n in re.findall(r"\d+", (v or "").split("-")[0]))


def _version_en(texto, pagina=False):
    m = re.search(r"const VERSION='([^']+)'" if pagina else r'^VERSION = "([^"]+)"', texto, re.M)
    return m.group(1) if m else None


def _act_bajar(url, tope, espera):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "YOTENGO"}), timeout=espera) as r:
        return r.read(tope)


def _act_local():
    """Solo desde esta misma computadora y desde la propia página de YOTENGO."""
    casa = (request.host or "").split(":")[0]
    origen = request.headers.get("Origin")
    return (request.remote_addr in ("127.0.0.1", "::1") and casa in ("127.0.0.1", "localhost")
            and (not origen or origen == f"http://{request.host}"))


@app.get("/api/actualizacion")
def api_actualizacion():
    if not _act_local():
        return jsonify(hay=False)
    if time.time() - _act["t"] > (20 if request.args.get("ya") else 600):
        try:
            _act["vista"] = _version_en(_act_bajar(ACT_VERSION, 12000, 10).decode("utf-8", "ignore"))
            _act["t"] = time.time()
        except Exception:
            return jsonify(hay=False, actual=VERSION, error="sin_red")
    v = _act["vista"]
    return jsonify(hay=bool(v) and _num_version(v) > _num_version(VERSION), nueva=v, actual=VERSION)


def _act_poner(origen, destino):
    """Cambia un archivo de una vez (nunca queda a medias). En Windows puede estar ocupado un momento."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    paso = destino.with_name(destino.name + ".nuevo")
    shutil.copyfile(origen, paso)
    if destino.suffix in (".sh", ".command"):
        paso.chmod(0o755)
    for i in range(20):
        try:
            os.replace(paso, destino)
            return
        except PermissionError:
            if i == 19:
                raise
            time.sleep(0.25)


def _act_instalar():
    """Baja, revisa, guarda una copia de lo de ahora y cambia el programa. Devuelve la versión puesta."""
    import io
    import tempfile
    import zipfile
    propios = ["identificar.py", "LEEME.txt"] + (["iniciar-windows.ps1", "Iniciar YOTENGO.cmd"] if ES_WIN
                                                 else ["servidor.sh", "Iniciar YOTENGO.command"])
    try:
        paquete = _act_bajar(ACT_ZIP, 60_000_000, 60)
    except Exception:
        raise RuntimeError("sin_red")
    with tempfile.TemporaryDirectory(prefix="yotengo-", ignore_cleanup_errors=True) as tmp:
        tmp, lista = Path(tmp), []
        try:
            with zipfile.ZipFile(io.BytesIO(paquete)) as z:
                for info in z.infolist():
                    partes = info.filename.split("/")[1:]          # sin la carpeta YOTENGO-main
                    rel = "/".join(partes)
                    if info.is_dir() or any(p in ("", ".", "..") or "\\" in p or ":" in p for p in partes):
                        continue
                    if rel == "server.py" or rel in propios or partes[0] == "static":
                        (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                        (tmp / rel).write_bytes(z.read(info))
                        lista.append(rel)
            nueva = _version_en((tmp / "server.py").read_text("utf-8"))
            sirve = nueva and nueva == _version_en((tmp / "static/index.html").read_text("utf-8"), True)
        except Exception:
            sirve = False
        if not sirve:
            raise RuntimeError("no_sirve")
        if _num_version(nueva) <= _num_version(VERSION):
            raise RuntimeError("al_dia")
        # Se prende la nueva aparte, sin tocar nada, para saber que arranca en esta computadora
        try:
            prueba = subprocess.run([sys.executable, "-c", "import server, os; os._exit(0)"], cwd=tmp, timeout=120,
                                    env={**os.environ, "YOTENGO_SIN_APPLE_MUSIC": "1", "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"},
                                    stdin=subprocess.DEVNULL, capture_output=True,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if prueba.returncode:
                print("Actualizar: la nueva no arranca aquí:", prueba.stderr.decode("utf-8", "ignore")[-800:])
        except Exception as e:
            print("Actualizar:", e)
            prueba = None
        if prueba is None or prueba.returncode:
            raise RuntimeError("no_arranca")
        # Copia de lo de ahora (el programa y los datos)
        copia = BASE / "_versiones_anteriores" / f"{VERSION}_{time.strftime('%Y%m%d-%H%M%S')}"
        copia.mkdir(parents=True)
        shutil.copytree(BASE / "static", copia / "static")
        for f in ["server.py", "perfil.json"] + propios:
            if (BASE / f).exists():
                shutil.copy2(BASE / f, copia / f)
        # server.py e index.html al final; si algo falla, vuelve todo a como estaba
        lista.sort(key=lambda r: (r == "server.py", r == "static/index.html", r))
        try:
            for rel in lista:
                _act_poner(tmp / rel, BASE / rel)
        except Exception as e:
            print("Actualizar: no se pudo copiar, vuelvo a la anterior:", e)
            for rel in lista:
                try:                               # cada uno por su lado: uno trabado no frena a los demás
                    (BASE / (rel + ".nuevo")).unlink(missing_ok=True)
                    if (copia / rel).exists():
                        if (copia / rel).read_bytes() != (BASE / rel).read_bytes():
                            _act_poner(copia / rel, BASE / rel)
                    else:
                        (BASE / rel).unlink(missing_ok=True)
                except Exception as e2:
                    print("Actualizar: no volvió", rel, e2)
            raise RuntimeError("no_pude")
    return nueva


@app.post("/api/actualizar")
def api_actualizar():
    if not _act_local():
        return jsonify(error="solo_local"), 403
    if not _act_lock.acquire(blocking=False):
        return jsonify(error="ya_va"), 409
    _act["ocupado"] = True                     # mientras tanto, el servidor no se reinicia a medias
    try:
        return jsonify(ok=True, version=_act_instalar())
    except RuntimeError as e:
        return jsonify(error=str(e)), 500
    except Exception as e:
        print("Actualizar:", e)
        return jsonify(error="no_pude"), 500
    finally:
        def suelta():
            time.sleep(0.7)                    # que la respuesta alcance a llegar a la página
            _act["ocupado"] = False
        threading.Thread(target=suelta, daemon=True).start()
        _act_lock.release()


if __name__ == "__main__":
    # El servidor se reinicia solo cuando se actualizan sus archivos (no hace falta cerrarlo a mano)
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        print("\n  YOTENGO listo →  http://127.0.0.1:5055\n")
        if not os.environ.get("YOTENGO_SIN_ABRIR"):
            threading.Timer(2.0, lambda: abrir_en_sistema("http://127.0.0.1:5055")).start()
    else:
        threading.Thread(target=_seguir_auditoria, daemon=True).start()
        threading.Thread(target=_seguir_discos, daemon=True).start()
        threading.Thread(target=_servir_tv, daemon=True).start()
        if _wifi_cargar():
            _servir_wifi()
    # Al reiniciarse por un cambio, sale de golpe: si hay trabajos largos corriendo (revisión de discos,
    # espectros), un cierre normal se queda esperándolos y el servidor deja de contestar.
    import werkzeug._reloader as _recarga

    def _reinicio_forzado(self, filename):
        try:
            while _act["ocupado"]:
                time.sleep(0.1)
            self.log_reload(filename)
            lock.acquire(timeout=3)            # que no lo agarre a mitad de guardar el perfil
        finally:
            os._exit(3)
    _recarga.ReloaderLoop.trigger_reload = _reinicio_forzado
    app.run(host="127.0.0.1", port=5055, threaded=True, use_reloader=True, reloader_type="stat",
            extra_files=[str(BASE / "static" / "index.html")])
