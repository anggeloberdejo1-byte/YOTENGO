# Reconoce los temas de un set/mix con Shazam (lo usa YOTENGO: /api/identificar)
import asyncio, json, re, subprocess, sys, time

archivo, salida = sys.argv[1], sys.argv[2]
paso = int(sys.argv[3]) if len(sys.argv) > 3 else 60
largo = int(sys.argv[4]) if len(sys.argv) > 4 else 12
inicio = int(sys.argv[5]) if len(sys.argv) > 5 else 20
fin = int(sys.argv[6]) if len(sys.argv) > 6 else 0
retomar = (sys.argv[7] == "1") if len(sys.argv) > 7 else True


def duracion(ruta):
    r = subprocess.run(["ffmpeg", "-nostdin", "-i", ruta], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.?\d*)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0


def trozo(ruta, ini):
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", str(ini), "-t", str(largo), "-i", ruta,
                        "-vn", "-ac", "2", "-ar", "44100", "-b:a", "192k", "-f", "mp3", "-"], capture_output=True, timeout=120)
    return r.stdout


async def main():
    from shazamio import Shazam
    sz = Shazam()
    dur = duracion(archivo)
    marcas = list(range(inicio, max(int(fin or dur) - largo, inicio + 1), paso))
    res = {"duracion": dur, "total": len(marcas), "hechos": 0, "trozos": [], "listo": False}
    # retoma lo ya reconocido en corridas anteriores del mismo set
    import glob, os
    previos = {}
    base = re.sub(r"\.[^.]+$", "", archivo)
    for f in (glob.glob(base + "_*.json") if retomar else []):
        if os.path.abspath(f) == os.path.abspath(salida):
            continue
        try:
            for x in json.load(open(f)).get("trozos", []):
                if x.get("titulo"):
                    previos[x["t"]] = x
        except Exception:
            pass
    for t in marcas:
        if t in previos:
            res["trozos"].append(previos[t]); res["hechos"] += 1
            continue
        item = {"t": t}
        for intento in range(3):
            try:
                datos = trozo(archivo, t)
                sz = Shazam()
                fn = getattr(sz, "recognize", None) or getattr(sz, "recognize_song")
                out = await asyncio.wait_for(fn(datos), timeout=25)
                tr = (out or {}).get("track") or {}
                item.pop("error", None)
                if tr:
                    item.update(titulo=tr.get("title"), artista=tr.get("subtitle"), key=tr.get("key"))
                break
            except Exception as e:
                item["error"] = (type(e).__name__ + " " + str(e))[:120]
                await asyncio.sleep(25 * (intento + 1))   # Shazam frena si se le consulta muy seguido
        res["trozos"].append(item)
        res["hechos"] += 1
        open(salida, "w").write(json.dumps(res, ensure_ascii=False))
        await asyncio.sleep(4)
    res["listo"] = True
    open(salida, "w").write(json.dumps(res, ensure_ascii=False))

asyncio.run(main())
