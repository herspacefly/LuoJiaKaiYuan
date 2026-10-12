param([switch]$NativeGit, [switch]$Browser)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$env:PYTHONUTF8 = '1'
$env:PLAYWRIGHT_BROWSERS_PATH = 'E:\Software_after2026\Playwright'
$cacheDirectory = 'E:\Software_after2026\LuojiaDevCache'
$env:UV_CACHE_DIR = Join-Path $cacheDirectory 'uv'
$env:npm_config_cache = Join-Path $cacheDirectory 'npm'
$env:TEMP = Join-Path $cacheDirectory 'temp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
if ($NativeGit) { $env:RUN_NATIVE_GIT = '1' } else { Remove-Item Env:RUN_NATIVE_GIT -ErrorAction SilentlyContinue }
Push-Location (Join-Path $projectRoot 'backend')
try { & '.\.venv\Scripts\python.exe' -m pytest -q; if ($LASTEXITCODE -ne 0) { throw '后端测试失败' } } finally { Pop-Location }
Push-Location (Join-Path $projectRoot 'frontend')
try {
    npm run typecheck
    if ($LASTEXITCODE -ne 0) { throw '类型检查失败' }
    if ($Browser) {
        npx playwright install chromium
        if ($LASTEXITCODE -ne 0) { throw '浏览器安装失败' }
        npm run test:e2e
        if ($LASTEXITCODE -ne 0) { throw '浏览器验收失败' }
    }
} finally { Pop-Location }
#Requires -Version 7.2
