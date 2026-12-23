# Windows helper for the local WSL installation or Docker Desktop.
param(
    [ValidateSet('start','test','status','stop','logs','demo','promote','db-stop','db-start')]
    [string]$Action = 'start',
    [string]$Email
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
& $python init_env.py
if ($LASTEXITCODE) { throw 'Check Python and .env' }

$distribution = 'RSP-Check-5-10'
$localWSL = $false
if (Get-Command wsl.exe -ErrorAction SilentlyContinue) {
    $linuxNames = (wsl.exe --list --quiet | Out-String) -replace '\x00',''
    $localWSL = ($linuxNames -split '\r?\n') -contains $distribution
}
function Test-LibraryEngine {
    $ErrorActionPreference = 'Continue'
    & wsl.exe @wslArgs docker info 2>&1 | Out-Null
    return ($LASTEXITCODE -eq 0)
}
if ($localWSL) {
    $wslArgs = @('--distribution', $distribution, '--user', 'root', '--cd', $PSScriptRoot, '--exec')
    if (-not (Test-LibraryEngine)) {
        Start-Process -FilePath 'wsl.exe' -WindowStyle Hidden -ArgumentList @(
            '-d', $distribution, '-u', 'root', '--exec', '/usr/bin/dockerd',
            '--host=unix:///var/run/docker.sock'
        )
        for ($i=0; $i -lt 30; $i++) {
            Start-Sleep -Seconds 1
            if (Test-LibraryEngine) { break }
        }
    }
}

function Invoke-LibraryCompose {
    if ($localWSL) { & wsl.exe @wslArgs docker compose @args }
    else { & docker compose @args }
    if ($LASTEXITCODE) { throw 'Docker Compose failed' }
}

switch ($Action) {
    'stop' { Invoke-LibraryCompose down }
    'status' { Invoke-LibraryCompose ps -a }
    'logs' { Invoke-LibraryCompose logs --tail 30 app }
    'db-stop' { Invoke-LibraryCompose stop db }
    'db-start' { Invoke-LibraryCompose start db }
    'promote' {
        if (-not $Email) { throw 'Specify -Email for an existing local demo account' }
        Invoke-LibraryCompose exec -T app python -m app.promote $Email
    }
    default {
        Invoke-LibraryCompose up --build -d
        $ready = $false
        $port = (Get-Content .env | Where-Object { $_ -match '^HTTP_PORT=' }) -replace '^HTTP_PORT=', ''
        if (-not $port) { $port = 8080 }
        if ($env:HTTP_PORT) { $port = $env:HTTP_PORT }
        for ($i=0; $i -lt 45; $i++) {
            try {
                $result = Invoke-RestMethod -Uri "http://127.0.0.1:$port/api/v1/health" -TimeoutSec 4
                if ($result.db -eq 'UP') { $ready=$true; break }
            } catch { }
            Start-Sleep -Seconds 1
        }
        if (-not $ready) { throw 'API did not start. Check .\run.ps1 logs' }
        Write-Host "Library API ready: http://127.0.0.1:$port/docs"
        if ($Action -eq 'test') { & $python -m pytest -q }
        if ($Action -eq 'demo') {
            foreach ($lab in 7,8,9) {
                Write-Host "Lab $lab"
                & $python -m "lab$lab.accept"
                if ($LASTEXITCODE) { throw "Lab $lab failed" }
            }
        }
        if ($LASTEXITCODE) { throw 'Check failed' }
    }
}
