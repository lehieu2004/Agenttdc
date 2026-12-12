# TDC AI Enterprise - bat tat ca cong khi mo may (moi truong phat trien).
#   5432 PostgreSQL, 9000/9001 kho tep (Docker)
#   8000 Backend (FastAPI), 3000 Frontend (Next.js)
# Cong nao dang chay roi thi bo qua, nen chay lai nhieu lan cung khong sao.
# Nhat ky: logs\start-all.log, backend\logs\backend.log, frontend\logs\frontend.log

$ErrorActionPreference = 'Continue'
$root     = Split-Path -Parent $PSScriptRoot
$backend  = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$logDir   = Join-Path $root 'logs'
New-Item -ItemType Directory -Force $logDir, (Join-Path $backend 'logs'), (Join-Path $frontend 'logs') | Out-Null
$log = Join-Path $logDir 'start-all.log'

function Write-Log($msg) {
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $msg" | Out-File -Append -Encoding utf8 $log
}

function Test-Port($port) {
    [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

Write-Log '===== Bat dau ====='

# 1. Docker Desktop: mo len neu chua chay, doi toi khi san sang (toi da 3 phut)
$dockerExe = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\Docker Desktop.exe'
if (-not (Test-Path $dockerExe)) { $dockerExe = 'C:\Program Files\Docker\Docker\Docker Desktop.exe' }
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    if (-not (Get-Process 'Docker Desktop' -ErrorAction SilentlyContinue)) {
        Write-Log "Mo Docker Desktop: $dockerExe"
        Start-Process $dockerExe
    }
    $deadline = (Get-Date).AddMinutes(3)
    do {
        Start-Sleep -Seconds 5
        docker info *> $null
    } while ($LASTEXITCODE -ne 0 -and (Get-Date) -lt $deadline)
}

if ($LASTEXITCODE -eq 0) {
    Write-Log 'Docker san sang -> bat PostgreSQL + kho tep'
    $compose = Join-Path $PSScriptRoot 'docker-compose.yml'
    $out = cmd /c "docker compose -f `"$compose`" up -d 2>&1"
    Write-Log ("docker: " + (($out | ForEach-Object { "$_".Trim() }) -join ' | '))
} else {
    Write-Log 'LOI: Docker chua san sang sau 3 phut, bo qua co so du lieu'
}

# 2. Backend cong 8000
if (Test-Port 8000) {
    Write-Log 'Cong 8000 da chay, bo qua'
} else {
    Write-Log 'Bat Backend cong 8000'
    Start-Process -WindowStyle Hidden -WorkingDirectory $backend -FilePath 'cmd.exe' `
        -ArgumentList '/c', 'set PYTHONIOENCODING=utf-8&& .venv\Scripts\uvicorn.exe app.main:app --reload --port 8000 >> logs\backend.log 2>&1'
}

# 3. Frontend cong 3000
if (Test-Port 3000) {
    Write-Log 'Cong 3000 da chay, bo qua'
} else {
    Write-Log 'Bat Frontend cong 3000'
    Start-Process -WindowStyle Hidden -WorkingDirectory $frontend -FilePath 'cmd.exe' `
        -ArgumentList '/c', 'npm run dev >> logs\frontend.log 2>&1'
}

Write-Log 'Xong'
