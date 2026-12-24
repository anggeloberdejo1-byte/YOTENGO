# YOTENGO en Windows: prepara lo que hace falta (solo la primera vez) y deja YOTENGO prendido.
# Lo abre "Iniciar YOTENGO.cmd" (o el acceso directo YOTENGO del Escritorio).
$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"
Set-Location -LiteralPath $PSScriptRoot
Write-Host "== YOTENGO ==" -ForegroundColor Red

function Agregar-Ruta($r) { if ((Test-Path $r) -and ($env:Path -notlike "*$r*")) { $env:Path = "$r;$env:Path" } }
Agregar-Ruta "$HOME\.local\bin"
Agregar-Ruta "$HOME\.deno\bin"
Agregar-Ruta "$HOME\.cargo\bin"

# 1) uv: instala un Python moderno solo para esta app (no toca nada más de la computadora)
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
  Write-Host "Instalando uv (gestor de Python)..."
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
  Agregar-Ruta "$HOME\.local\bin"
  Agregar-Ruta "$HOME\.cargo\bin"
}
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
  Write-Host "No se pudo instalar uv. Revisa el internet y vuelve a abrir YOTENGO." -ForegroundColor Yellow
  Read-Host "Enter para cerrar"; exit 1
}

# 2) deno: YouTube exige un motor de JavaScript para leer los videos
if (-not (Get-Command deno -ErrorAction SilentlyContinue)) {
  Write-Host "Instalando deno (necesario para los videos)..."
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://deno.land/install.ps1 | iex"
  Agregar-Ruta "$HOME\.deno\bin"
}

# 3) Entorno con Python 3.12 + yt-dlp al día + ffmpeg portátil
$py = Join-Path $PSScriptRoot ".venv312\Scripts\python.exe"
if (-not (Test-Path $py)) {
  Write-Host "Preparando Python 3.12 (solo la primera vez)..."
  uv venv --python 3.12 .venv312
}
Write-Host "Actualizando yt-dlp (puede tardar unos minutos la primera vez)..."
uv pip install -q --python $py -U "yt-dlp[default]" flask static-ffmpeg qrcode numpy
if (-not (Get-Command deno -ErrorAction SilentlyContinue)) {
  # Plan B: deno también viene como paquete de Python
  uv pip install -q --python $py deno
}
Agregar-Ruta (Join-Path $PSScriptRoot ".venv312\Scripts")
& $py -c "import static_ffmpeg; static_ffmpeg.add_paths()" 2>$null   # baja ffmpeg ahora y no al primer uso

# 4) Cierra cualquier YOTENGO anterior y lo deja prendido aparte (puedes cerrar esta ventana)
Get-NetTCPConnection -LocalPort 5055 -State Listen -ErrorAction SilentlyContinue |
  ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 800
$env:YOTENGO_SIN_ABRIR = "1"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
Start-Process -FilePath $py -ArgumentList "-u", "server.py" -WorkingDirectory $PSScriptRoot -WindowStyle Hidden `
  -RedirectStandardOutput (Join-Path $PSScriptRoot "yotengo.log") -RedirectStandardError (Join-Path $PSScriptRoot "yotengo-errores.log")

Write-Host "Abriendo YOTENGO..."
$listo = $false
for ($i = 0; $i -lt 60; $i++) {
  try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:5055/api/version" | Out-Null; $listo = $true; break } catch { Start-Sleep -Milliseconds 500 }
}
if (-not $listo) {
  Write-Host "YOTENGO no arrancó. Mándale una foto de esto a quien te la pasó:" -ForegroundColor Yellow
  Get-Content (Join-Path $PSScriptRoot "yotengo-errores.log") -Tail 15 -ErrorAction SilentlyContinue
  Read-Host "Enter para cerrar"; exit 1
}

# En Chrome si está instalado; si no, en el navegador de siempre
$chrome = @("$env:ProgramFiles\Google\Chrome\Application\chrome.exe", "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
            "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($chrome) { Start-Process $chrome "http://127.0.0.1:5055/" } else { Start-Process "http://127.0.0.1:5055/" }
Write-Host "YOTENGO está prendido. Ya puedes cerrar esta ventana." -ForegroundColor Green
Start-Sleep -Seconds 3
