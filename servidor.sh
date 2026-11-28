#!/bin/bash
# Lo usa el servicio de la Mac (launchd): mantiene YOTENGO prendido aunque cierres la Terminal.
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$HOME/.deno/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export YOTENGO_SIN_ABRIR=1
exec .venv312/bin/python -u server.py >> yotengo.log 2>&1
