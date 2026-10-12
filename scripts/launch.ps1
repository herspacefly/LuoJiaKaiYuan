#Requires -Version 7.2
param([switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$projectRoot = Split-Path $PSScriptRoot -Parent
$dataDirectory = Join-Path $projectRoot '.data'
$loginUrl = 'http://127.0.0.1:8000/login'
$lockHash = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData(
    [Text.Encoding]::UTF8.GetBytes($projectRoot.ToLowerInvariant())))
$launchMutex = [Threading.Mutex]::new($false, "Local\LuojiaLaunch_$lockHash")
$ownsLock = $false
$exitCode = 0

try {
    Write-Host '正在启动珞珈开源；重复点击会复用服务，请稍候…'
    # 同一项目同时双击时串行启动，避免创建重复服务或竞争初始化文件。
    try { $ownsLock = $launchMutex.WaitOne(120000) }
    catch [Threading.AbandonedMutexException] { $ownsLock = $true }
    if (-not $ownsLock) { throw '另一次启动仍在进行。请稍后重试，并查看 .data 中的日志。' }
    New-Item -ItemType Directory -Force -Path $dataDirectory | Out-Null
    if (-not (Test-Path -LiteralPath (Join-Path $projectRoot 'backend\.venv\Scripts\python.exe'))) {
        throw '后端依赖尚未安装。请按 README 先运行 scripts/setup.ps1。'
    }
    if (-not (Test-Path -LiteralPath (Join-Path $projectRoot 'frontend\dist\index.html'))) {
        throw '前端尚未构建。请按 README 先运行 scripts/setup.ps1。'
    }
    # 双击时不会继承开发终端的 PATH；复用本机已经安装在 E 盘的 Git。
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        $gitDirectory = 'E:\Software_after2026\Git\cmd'
        if (-not (Test-Path -LiteralPath (Join-Path $gitDirectory 'git.exe'))) {
            throw '未找到 Git。请把已有 Git 加入 PATH，或安装到 E:\Software_after2026\Git。'
        }
        $env:PATH = "$gitDirectory;$env:PATH"
    }
    if (-not (Get-Command bash -ErrorAction SilentlyContinue)) {
        $gitRoot = Split-Path (Split-Path (Get-Command git).Source -Parent) -Parent
        foreach ($gitBin in @((Join-Path $gitRoot 'bin'), 'E:\Software_after2026\Git\bin')) {
            if (Test-Path -LiteralPath (Join-Path $gitBin 'bash.exe')) {
                $env:PATH = "$gitBin;$env:PATH"
                break
            }
        }
    }
    & (Join-Path $PSScriptRoot 'start.ps1')
    $health = Invoke-RestMethod -NoProxy -Uri 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 10
    if (-not $health.gitea.available) { throw 'Git 服务未连接，暂时无法验证账号密码。请检查 .data/gitea.stderr.log。' }
    $loginPage = Invoke-WebRequest -NoProxy -Uri $loginUrl -TimeoutSec 10
    if ($loginPage.StatusCode -ne 200 -or $loginPage.Content -notmatch '<div\s+id="root"') {
        throw '登录页面未正确加载，请重新构建前端。'
    }
    $assets = [regex]::Matches($loginPage.Content, '(?:src|href)="(/assets/[^"?]+\.(?:js|css))"')
    if (-not $assets.Count) { throw '登录页面缺少前端资源，请重新构建前端。' }
    foreach ($asset in $assets) {
        $resource = Invoke-WebRequest -NoProxy -Uri ('http://127.0.0.1:8000' + $asset.Groups[1].Value) -TimeoutSec 10
        if ($resource.StatusCode -ne 200) { throw '登录页面资源加载失败，请重新构建前端。' }
    }
    # 此请求不携带用户凭据或 Cookie；401 表示身份接口正常且没有自动登录。
    $sessionProbe = Invoke-WebRequest -NoProxy -SkipHttpErrorCheck -Uri 'http://127.0.0.1:8000/api/v1/auth/me' -TimeoutSec 10
    if ($sessionProbe.StatusCode -ne 401) { throw '登录会话接口状态异常，请检查 .data/api.stderr.log。' }
    Add-Content -LiteralPath (Join-Path $dataDirectory 'launch.log') -Encoding utf8 -Value "$(Get-Date -Format o) READY $loginUrl"
    Write-Host '网站、Git、登录页面及会话接口已就绪。请使用自己的平台账号登录。'
    if (-not $health.ai.available) { Write-Host 'AI 模型尚未配置，不影响登录和课程、仓库功能。' }
    if (-not $NoBrowser) {
        Start-Process -FilePath $loginUrl | Out-Null
        Write-Host "已打开浏览器：$loginUrl；关闭此窗口不会停止网站。"
    }
}
catch {
    $exitCode = 1
    $failure = $_.Exception.Message
    Write-Host "启动失败：$failure" -ForegroundColor Red
    Write-Host '可查看 .data/launch.log、.data/api.stderr.log 和 .data/gitea.stderr.log，然后重新双击。'
    if (Test-Path -LiteralPath $dataDirectory) {
        Add-Content -LiteralPath (Join-Path $dataDirectory 'launch.log') -Encoding utf8 -Value "$(Get-Date -Format o) FAILED $failure"
    }
}
finally {
    if ($ownsLock) { $launchMutex.ReleaseMutex() }
    $launchMutex.Dispose()
}
exit $exitCode
