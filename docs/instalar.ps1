# YOTENGO para Windows: instala o actualiza con un solo renglon en PowerShell:
#   irm https://anggeloberdejo1-byte.github.io/YOTENGO/instalar.ps1 | iex
# Tus Me gusta, playlists e historial no se tocan al actualizar.

& {
  $ErrorActionPreference = "Stop"
  $ProgressPreference = "SilentlyContinue"
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  Write-Host "== YOTENGO ==" -ForegroundColor Red

  $docs = [Environment]::GetFolderPath("MyDocuments")
  $dest = if ($env:YOTENGO_DIR) { $env:YOTENGO_DIR } else { Join-Path $docs "YOTENGO" }
  $tmp = Join-Path $env:TEMP ("yotengo-" + [guid]::NewGuid().ToString("N"))
  New-Item -ItemType Directory -Force -Path $tmp | Out-Null

  Write-Host "Bajando YOTENGO..."
  $zip = Join-Path $tmp "yotengo.zip"
  Invoke-WebRequest -UseBasicParsing "https://github.com/anggeloberdejo1-byte/YOTENGO/archive/refs/heads/main.zip" -OutFile $zip
  Expand-Archive -Path $zip -DestinationPath $tmp -Force
  $src = Join-Path $tmp "YOTENGO-main"

  # Solo se cambia el programa; lo tuyo (perfil, historial, descargas) se queda igual.
  New-Item -ItemType Directory -Force -Path $dest | Out-Null
  Copy-Item -Path (Join-Path $src "static") -Destination $dest -Recurse -Force
  foreach ($f in @("server.py", "identificar.py", "iniciar-windows.ps1", "Iniciar YOTENGO.cmd", "LEEME.txt")) {
    Copy-Item -LiteralPath (Join-Path $src $f) -Destination $dest -Force
  }
  Get-ChildItem -LiteralPath $dest -Recurse -File | Unblock-File -ErrorAction SilentlyContinue
  Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue

  # Acceso directo "YOTENGO" en el Escritorio, con su icono
  try {
    $ico = Join-Path $dest "static\icono.ico"
    $sh = New-Object -ComObject WScript.Shell
    $lnk = $sh.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "YOTENGO.lnk"))
    $lnk.TargetPath = Join-Path $dest "Iniciar YOTENGO.cmd"
    $lnk.WorkingDirectory = $dest
    $lnk.WindowStyle = 1
    if (Test-Path $ico) { $lnk.IconLocation = $ico }
    $lnk.Save()
  } catch { }

  Write-Host "YOTENGO quedo en: $dest"
  Write-Host "Para abrirla despues: doble clic en YOTENGO en tu Escritorio."
  if ($env:YOTENGO_SOLO_INSTALAR) { return }
  powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dest "iniciar-windows.ps1")
}
