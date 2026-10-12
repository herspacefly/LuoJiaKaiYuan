param([string]$SoftwareRoot = 'E:\Software_after2026', [string]$GiteaVersion = '28.1.0')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$toolDirectory = Join-Path $SoftwareRoot 'Gitea'
$cacheDirectory = Join-Path $SoftwareRoot 'LuojiaDevCache'
New-Item -ItemType Directory -Force -Path $toolDirectory,$cacheDirectory | Out-Null
$env:UV_CACHE_DIR = Join-Path $cacheDirectory 'uv'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $SoftwareRoot 'Python'
$env:TEMP = Join-Path $cacheDirectory 'temp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
$env:npm_config_cache = Join-Path $cacheDirectory 'npm'
$binaryPath = Join-Path $toolDirectory 'gitea.exe'
if (-not (Test-Path -LiteralPath $binaryPath)) {
    $assetName = "gitea-$GiteaVersion-windows-amd64.exe"
    $assetUrl = "https://dl.gitea.com/gitea/$GiteaVersion/$assetName"
    $partialPath = Join-Path $toolDirectory "$assetName.download"
    Write-Host "下载 Gitea $GiteaVersion 到 $toolDirectory"
    Invoke-WebRequest -Uri $assetUrl -OutFile $partialPath -TimeoutSec 600
    $checksumText = (Invoke-WebRequest -Uri "$assetUrl.sha256" -TimeoutSec 60).Content
    $checksumMatch = [regex]::Match($checksumText, '[a-fA-F0-9]{64}')
    $actualHash = (Get-FileHash -LiteralPath $partialPath -Algorithm SHA256).Hash
    if (-not $checksumMatch.Success -or $actualHash -ne $checksumMatch.Value) { throw 'Gitea SHA256 校验失败，下载文件未安装。' }
    Move-Item -LiteralPath $partialPath -Destination $binaryPath
    Set-Content -LiteralPath (Join-Path $toolDirectory 'version.txt') -Value $GiteaVersion
}
if (-not (Test-Path -LiteralPath (Join-Path $projectRoot '.env'))) {
    Copy-Item -LiteralPath (Join-Path $projectRoot '.env.example') -Destination (Join-Path $projectRoot '.env')
}
$envPath = Join-Path $projectRoot '.env'
$envContent = Get-Content -LiteralPath $envPath -Raw
$envContent = [regex]::Replace($envContent, '(?m)^GITEA_BINARY=.*$', 'GITEA_BINARY=' + $binaryPath.Replace('\','/'))
Set-Content -LiteralPath $envPath -Value $envContent -Encoding utf8
Push-Location (Join-Path $projectRoot 'backend')
try {
    uv sync --locked
    if ($LASTEXITCODE -ne 0) { throw 'Python 依赖安装失败' }
    uv run python -m app.cli prepare-db
    if ($LASTEXITCODE -ne 0) { throw '数据库迁移失败' }
    uv run python -m app.cli openapi
    if ($LASTEXITCODE -ne 0) { throw 'OpenAPI 导出失败' }
} finally { Pop-Location }
Push-Location (Join-Path $projectRoot 'frontend')
try {
    npm ci
    if ($LASTEXITCODE -ne 0) { throw '前端依赖安装失败' }
    npm run api:types
    if ($LASTEXITCODE -ne 0) { throw 'OpenAPI 类型生成失败' }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw '前端构建失败' }
} finally { Pop-Location }
Write-Host '依赖已准备好。运行 .\scripts\start.ps1，示例数据使用 .\scripts\seed.ps1。'

#Requires -Version 7.2
