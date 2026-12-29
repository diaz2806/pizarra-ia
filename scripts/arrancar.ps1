# Arranca TacticFox en local: base de datos (Docker), API y app, cada una en su ventana.
# Uso, desde la carpeta del repo:
#   powershell -ExecutionPolicy Bypass -File scripts\arrancar.ps1
# Lee las contraseñas de .env; no las escribe en ningún sitio.

# 'Continue': en Windows PowerShell 5.1, con 'Stop', lo que docker escribe en stderr corta el script.
$ErrorActionPreference = 'Continue'
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

# 1. Contraseñas de .env
if (-not (Test-Path .env)) { throw 'No hay .env en la carpeta del repo.' }
$entorno = @{}
foreach ($linea in Get-Content .env) {
    if ($linea -match '^\s*([A-Z_]+)\s*=\s*(.*)\s*$') { $entorno[$Matches[1]] = $Matches[2].Trim('"') }
}
$usuario = if ($entorno['POSTGRES_USER']) { $entorno['POSTGRES_USER'] } else { 'pizarra' }
foreach ($clave in 'POSTGRES_PASSWORD', 'LECTOR_PASSWORD') {
    if (-not $entorno[$clave]) { throw "Falta $clave en .env." }
}
$env:PIZARRA_DB_URL = "postgresql+psycopg://pizarra_lector:$($entorno['LECTOR_PASSWORD'])@localhost:5433/pizarra"
$env:PIZARRA_DB_URL_ESCRITURA = "postgresql+psycopg://${usuario}:$($entorno['POSTGRES_PASSWORD'])@localhost:5433/pizarra"
$env:VITE_API_URL = 'http://localhost:8000'

# 2. Docker: base de datos y Airflow
Write-Host '1/4  Arrancando Docker (base de datos y Airflow)...'
docker info *> $null
if ($LASTEXITCODE -ne 0) { throw 'Docker no responde: abre Docker Desktop, espera a que diga «Engine running» y vuelve a lanzar el script.' }
docker compose up -d
if ($LASTEXITCODE -ne 0) { throw 'docker compose up ha fallado (mira el mensaje de arriba).' }

Write-Host '2/4  Esperando a la base de datos...'
$lista = $false
for ($i = 0; $i -lt 30; $i++) {
    docker compose exec -T postgres pg_isready -U $usuario *> $null
    if ($LASTEXITCODE -eq 0) { $lista = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $lista) { throw 'La base de datos no responde tras 60 s: mira «docker compose logs postgres».' }

# 3. Si quedó una API o una app de otra vez, se cierra (solo si es python o node).
foreach ($puerto in 8000, 5173) {
    $conexion = Get-NetTCPConnection -LocalPort $puerto -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($conexion) {
        $proceso = Get-Process -Id $conexion.OwningProcess -ErrorAction SilentlyContinue
        if ($proceso -and $proceso.ProcessName -match '^(python|node)') {
            Write-Host "     Cerrando lo que quedaba en el puerto $puerto ($($proceso.ProcessName))."
            Stop-Process -Id $proceso.Id -Force
        } elseif ($proceso) {
            throw "El puerto $puerto lo usa $($proceso.ProcessName); ciérralo y vuelve a lanzar el script."
        }
    }
}

# 4. API y app, cada una en su ventana (heredan las variables de arriba).
Write-Host '3/4  Abriendo la API en otra ventana (http://localhost:8000)...'
Start-Process powershell -WorkingDirectory $raiz -ArgumentList '-NoExit', '-Command', '.\.venv\Scripts\python.exe -m uvicorn pizarra.api.app:app'
Write-Host '4/4  Abriendo la app en otra ventana (http://localhost:5173)...'
Start-Process powershell -WorkingDirectory $raiz -ArgumentList '-NoExit', '-Command', 'npm --prefix app run dev'

# Ollama (el Analista): solo se avisa.
try {
    Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 http://localhost:11434 *> $null
} catch {
    Write-Host ''
    Write-Host 'Aviso: Ollama no está abierto. Sin él, el «¿Por qué?» y el chat del Analista no responden.'
}

Start-Sleep -Seconds 6
Start-Process 'http://localhost:5173'
Write-Host ''
Write-Host 'Listo. Para pararlo todo: cierra las dos ventanas nuevas y ejecuta «docker compose stop».'
