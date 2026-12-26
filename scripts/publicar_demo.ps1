<#
.SYNOPSIS
Publica la demo estática de TacticFox en la rama gh-pages (GitHub Pages).

.DESCRIPTION
Precalienta las respuestas, exporta la API a JSON, compila la app en modo estático y
publica app/dist en gh-pages. Solo hace commit y push en esa rama, nunca en main ni en
pre-deploy. No lee .env ni guarda secretos: usa la variable de entorno PIZARRA_DB_URL.
Se para en el primer error. Ver docs/adr/0009-demo-estatica.md.

.PARAMETER Partidos
Ids de los partidos de la demo. Por defecto, todos los que haya en Gold.

.EXAMPLE
./scripts/publicar_demo.ps1 -Partidos 3943043
#>
[CmdletBinding()]
param(
    [int[]]$Partidos
)

$ErrorActionPreference = 'Stop'

$Raiz = Split-Path -Parent $PSScriptRoot
# El Python del entorno del proyecto (.venv) si existe: el de Windows no tiene pandas.
$VenvPython = Join-Path $Raiz '.venv\Scripts\python.exe'
$Python = if (Test-Path $VenvPython) { $VenvPython } else { 'python' }
$Rama = 'gh-pages'
$Url = 'https://diaz2806.github.io/pizarra-ia/'

function Invoke-Paso {
    param([string]$Texto, [scriptblock]$Accion)
    Write-Host "==> $Texto"
    & $Accion
}

function Assert-Salida {
    param([string]$Comando)
    if ($LASTEXITCODE -ne 0) {
        throw "Falló '$Comando' (código de salida $LASTEXITCODE)."
    }
}

Set-Location $Raiz

Invoke-Paso '1/6 Comprobando PIZARRA_DB_URL' {
    if (-not $env:PIZARRA_DB_URL) {
        throw 'Define la variable de entorno PIZARRA_DB_URL (usuario de solo lectura).'
    }
}

if (-not $Partidos) {
    Invoke-Paso 'Listando los partidos de Gold' {
        # Sin comillas dobles: PowerShell 5 se las quita a los argumentos de un programa
        # externo y Python recibía os.environ[PIZARRA_DB_URL] (NameError).
        $codigo = 'from pizarra.consultas import Consultas; import os; ' +
            'print(*[p[''id''] for p in Consultas(os.environ[''PIZARRA_DB_URL'']).listar_partidos()[''datos'']])'
        $salida = & $Python -c $codigo
        Assert-Salida 'python -c (listar partidos)'
        $script:Partidos = @(("$salida").Trim() -split '\s+' | Where-Object { $_ } | ForEach-Object { [int]$_ })
        if ($script:Partidos.Count -eq 0) {
            throw 'Gold no tiene partidos: carga los datos con el DAG pizarra_ingesta.'
        }
    }
}

Invoke-Paso "2/6 Precalentando respuestas y alertas de $($Partidos.Count) partido(s) (puede tardar)" {
    foreach ($id in $Partidos) {
        Write-Host "    partido $id"
        & $Python scripts/precalentar.py --partido $id --alertas
        Assert-Salida "precalentar.py --partido $id"
    }
}

Invoke-Paso '3/6 Exportando la API a app/public/demo' {
    $argumentos = @('--destino', 'app/public/demo')
    foreach ($id in $Partidos) { $argumentos += @('--partido', $id) }
    & $Python scripts/exportar_estatico.py @argumentos
    Assert-Salida 'exportar_estatico.py'
}

Invoke-Paso '4/6 Compilando la app en modo estático' {
    $env:VITE_MODO = 'estatico'
    $env:VITE_BASE = '/pizarra-ia/'
    try {
        npm --prefix app run build
        Assert-Salida 'npm run build'
    }
    finally {
        Remove-Item Env:VITE_MODO, Env:VITE_BASE -ErrorAction SilentlyContinue
    }
}

Invoke-Paso "5/6 Publicando app/dist en la rama $Rama" {
    $dist = Join-Path $Raiz 'app/dist'
    if (-not (Test-Path (Join-Path $dist 'index.html'))) {
        throw 'No hay app/dist/index.html: la compilación no generó la app.'
    }
    $temporal = Join-Path ([System.IO.Path]::GetTempPath()) "pizarra-gh-pages-$([guid]::NewGuid().ToString('N'))"
    $creado = $false
    try {
        git ls-remote --exit-code --heads origin $Rama | Out-Null
        $existe = $LASTEXITCODE -eq 0
        if ($existe) {
            git fetch origin $Rama
            Assert-Salida 'git fetch'
            git worktree add -B $Rama $temporal "origin/$Rama"
            Assert-Salida 'git worktree add'
        }
        else {
            git worktree add --detach $temporal
            Assert-Salida 'git worktree add'
            git -C $temporal checkout --orphan $Rama
            Assert-Salida 'git checkout --orphan'
        }
        $creado = $true

        Get-ChildItem -Force $temporal | Where-Object { $_.Name -ne '.git' } | Remove-Item -Recurse -Force
        Copy-Item -Path (Join-Path $dist '*') -Destination $temporal -Recurse -Force
        New-Item -ItemType File -Path (Join-Path $temporal '.nojekyll') -Force | Out-Null

        git -C $temporal add --all
        Assert-Salida 'git add'
        git -C $temporal diff --cached --quiet
        if ($LASTEXITCODE -eq 0) {
            Write-Host '    Sin cambios respecto a la versión publicada.'
        }
        else {
            git -C $temporal commit -m 'Publica la demo estática'
            Assert-Salida 'git commit'
            git -C $temporal push origin "HEAD:refs/heads/$Rama"
            Assert-Salida "git push origin $Rama"
        }
    }
    finally {
        if ($creado -and (Test-Path $temporal)) {
            git worktree remove --force $temporal
        }
        git worktree prune
    }
}

Invoke-Paso '6/6 Hecho' {
    Write-Host "Demo publicada en: $Url"
    Write-Host "Si es la primera vez, activa Pages a mano: Ajustes -> Pages -> rama $Rama."
}
