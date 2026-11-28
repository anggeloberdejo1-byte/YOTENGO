#!/bin/bash
# YOTENGO — instala o actualiza con un solo renglón en la Terminal:
#   curl -fsSL https://anggeloberdejo1-byte.github.io/YOTENGO/instalar.sh | bash
# Lo que se baja así no queda bloqueado por macOS (no hace falta "Abrir de todas formas").
# Tus Me gusta, playlists e historial no se tocan al actualizar.

instalar() {
  set -e
  local REPO="anggeloberdejo1-byte/YOTENGO"
  local DEST="${YOTENGO_DIR:-$HOME/Documents/YOTENGO}"
  echo "== YOTENGO =="
  if [ "$(uname)" != "Darwin" ]; then
    echo "YOTENGO por ahora funciona solo en Mac."
    exit 1
  fi

  local TMP
  TMP="$(mktemp -d)"
  echo "Bajando YOTENGO..."
  curl -fsSL "https://github.com/$REPO/archive/refs/heads/main.tar.gz" | tar -xz -C "$TMP"
  local SRC="$TMP/YOTENGO-main"

  mkdir -p "$DEST"
  # Solo se cambia el programa; lo tuyo (perfil, historial, descargas) se queda igual.
  cp -R "$SRC/static" "$DEST/"
  for f in server.py identificar.py servidor.sh "Iniciar YOTENGO.command" LEEME.txt; do
    cp "$SRC/$f" "$DEST/"
  done
  chmod +x "$DEST/servidor.sh" "$DEST/Iniciar YOTENGO.command"
  rm -rf "$TMP"
  xattr -cr "$DEST" 2>/dev/null || true
  echo "YOTENGO quedó en: $DEST"
  echo "Para abrirla después: Documentos > YOTENGO > doble clic en \"Iniciar YOTENGO\"."

  [ -n "$YOTENGO_SOLO_INSTALAR" ] && return 0
  bash "$DEST/Iniciar YOTENGO.command"
}

# Todo va dentro de una función: si el internet se corta a medias, no se ejecuta nada incompleto.
instalar
