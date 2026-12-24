#!/bin/bash
# Doble clic para abrir YOTENGO
cd "$(dirname "$0")"
echo "== YOTENGO =="
export PATH="$HOME/.local/bin:$HOME/.deno/bin:$PATH"

# 1) uv: instala un Python moderno solo para esta app (no toca el Python del sistema)
if ! command -v uv >/dev/null; then
  echo "Instalando uv (gestor de Python)..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

# 2) deno: YouTube ahora exige un motor de JavaScript para leer los videos
if ! command -v deno >/dev/null; then
  echo "Instalando deno (necesario para los videos)..."
  curl -fsSL https://deno.land/install.sh | sh -s -- -y >/dev/null
  export PATH="$HOME/.deno/bin:$PATH"
fi

# 3) Entorno con Python 3.12 + yt-dlp al día + ffmpeg portátil
if [ ! -x .venv312/bin/python ]; then
  echo "Preparando Python 3.12 (solo la primera vez)..."
  uv venv --python 3.12 .venv312
fi
echo "Actualizando yt-dlp..."
uv pip install -q --python .venv312/bin/python -U "yt-dlp[default]" flask static-ffmpeg qrcode
# Traductor sin internet (respaldo cuando Google no deja traducir)
.venv312/bin/python -c "import argostranslate" 2>/dev/null || uv pip install -q --python .venv312/bin/python argostranslate || true
# Whisper: escribe subtítulos cuando el video no trae (solo Mac con chip Apple; si no se puede, YOTENGO sigue igual)
if [ "$(uname -m)" = "arm64" ]; then
  .venv312/bin/python -c "import mlx_whisper" 2>/dev/null || uv pip install -q --python .venv312/bin/python mlx-whisper || true
fi

# 4) Cierra cualquier versión anterior y deja YOTENGO prendido por su cuenta:
#    puedes cerrar esta ventana sin que se apague.
#    Si YOTENGO está instalado como servicio de la Mac (siempre prendido), solo se reinicia el servicio.
if launchctl print "gui/$(id -u)/com.yotengo.servidor" >/dev/null 2>&1; then
  launchctl kickstart -k "gui/$(id -u)/com.yotengo.servidor"
else
  chmod +x servidor.sh
  lsof -ti tcp:5055 | xargs kill 2>/dev/null; sleep 1
  nohup ./servidor.sh >/dev/null 2>&1 &
  disown
fi
echo "Abriendo YOTENGO..."
for i in $(seq 1 40); do curl -s -o /dev/null http://127.0.0.1:5055/api/version && break; sleep 0.5; done
open "http://127.0.0.1:5055/"
echo "YOTENGO está prendido. Ya puedes cerrar esta ventana."
