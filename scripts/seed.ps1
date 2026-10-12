$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$env:PYTHONUTF8 = '1'
Push-Location (Join-Path $projectRoot 'backend')
try {
    & '.\.venv\Scripts\python.exe' -m app.cli seed
    if ($LASTEXITCODE -ne 0) { throw '示例初始化失败，请检查 Gitea 是否已启动。' }
} finally { Pop-Location }
