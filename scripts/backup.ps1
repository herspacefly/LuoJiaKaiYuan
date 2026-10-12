#Requires -Version 7.2
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
& (Join-Path $PSScriptRoot 'stop.ps1')
Push-Location (Join-Path $projectRoot 'backend')
try {
    & '.\.venv\Scripts\python.exe' -m app.cli backup
    if ($LASTEXITCODE -ne 0) { throw '备份失败，未继续迁移。' }
} finally { Pop-Location }
Write-Host '备份完成，服务保持停止状态。使用 start.ps1 恢复启动。'
