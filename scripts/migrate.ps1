#Requires -Version 7.2
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
& (Join-Path $PSScriptRoot 'backup.ps1')
Push-Location (Join-Path $projectRoot 'backend')
try {
    & '.\.venv\Scripts\python.exe' -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw '数据库迁移失败，原备份保留在 .backups。' }
} finally { Pop-Location }
& (Join-Path $PSScriptRoot 'start.ps1')
