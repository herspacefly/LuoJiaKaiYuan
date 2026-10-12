#Requires -Version 7.2
param([switch]$NoBackend)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
. (Join-Path $PSScriptRoot 'processes.ps1')
$pythonPath = Join-Path $projectRoot 'backend\.venv\Scripts\python.exe'
Push-Location (Join-Path $projectRoot 'backend')
try { & $pythonPath -m app.cli prepare-db; if ($LASTEXITCODE -ne 0) { throw '迁移前需要停止旧服务；请运行 scripts/migrate.ps1 自动备份并迁移。' } } finally { Pop-Location }
$dataDirectory = Join-Path $projectRoot '.data'
$giteaDirectory = Join-Path $dataDirectory 'gitea'
New-Item -ItemType Directory -Force -Path $dataDirectory,$giteaDirectory | Out-Null
$env:PYTHONUTF8 = '1'
$binaryPath = Get-GiteaBinary $projectRoot
if (-not (Test-Path -LiteralPath $binaryPath)) { throw '请先运行 scripts/setup.ps1 下载 Gitea 到 E 盘。' }
$iniPath = Join-Path $giteaDirectory 'app.ini'
function New-Secret { [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLower() }
$hookSecretPath = Join-Path $dataDirectory 'gitea-webhook-secret'
if (-not (Test-Path -LiteralPath $hookSecretPath)) { New-Secret | Set-Content -LiteralPath $hookSecretPath -Encoding utf8 -NoNewline }
if (-not (Test-Path -LiteralPath $iniPath)) {
    $secretKey = New-Secret
    $internalToken = New-Secret
    $repositoryPath = (Join-Path $giteaDirectory 'repositories').Replace('\','/')
    $databasePath = (Join-Path $giteaDirectory 'gitea.db').Replace('\','/')
    $appDataPath = (Join-Path $giteaDirectory 'data').Replace('\','/')
    @"
APP_NAME = 珞珈开源 Git
RUN_MODE = prod
[server]
DOMAIN = 127.0.0.1
HTTP_ADDR = 127.0.0.1
HTTP_PORT = 3001
ROOT_URL = http://127.0.0.1:3001/
DISABLE_SSH = true
APP_DATA_PATH = $appDataPath
[database]
DB_TYPE = sqlite3
PATH = $databasePath
[repository]
ROOT = $repositoryPath
DEFAULT_BRANCH = main
[security]
INSTALL_LOCK = true
SECRET_KEY = $secretKey
INTERNAL_TOKEN = $internalToken
EGRESS_MODE = strict
ALLOWED_HOST_LIST = 127.0.0.1:8000
[service]
DISABLE_REGISTRATION = true
REQUIRE_SIGNIN_VIEW = false
[migrations]
EGRESS_MODE = strict
ALLOWED_HOST_LIST = 127.0.0.1:3001
[repository.release]
FILE_MAX_SIZE = 100
[actions]
ENABLED = false
[log]
MODE = console
LEVEL = Warn
"@ | Set-Content -LiteralPath $iniPath -Encoding utf8
    & $binaryPath --work-path $giteaDirectory --config $iniPath migrate
    if ($LASTEXITCODE -ne 0) { throw 'Gitea 数据库初始化失败' }
}
# Keep anonymous public Git browsing enabled; self-registration stays disabled.
$iniContent = Get-Content -LiteralPath $iniPath -Raw
$iniContent = $iniContent -replace '(?im)^REQUIRE_SIGNIN_VIEW\s*=.*$', 'REQUIRE_SIGNIN_VIEW = false'
if ($iniContent -notmatch '\[repository.release\]') { $iniContent += "`n[repository.release]`nFILE_MAX_SIZE = 100`n" }
if ($iniContent -notmatch '\[migrations\]') { $iniContent += "`n[migrations]`nEGRESS_MODE = strict`nALLOWED_HOST_LIST = 127.0.0.1:3001`n" }
$iniContent | Set-Content -LiteralPath $iniPath -Encoding utf8
$servicePath = Join-Path $dataDirectory 'gitea-service-account.json'
if (-not (Test-Path -LiteralPath $servicePath)) {
    $servicePassword = 'Lj!' + (New-Secret)
    & $binaryPath --work-path $giteaDirectory --config $iniPath admin user create --username luojia-service --password $servicePassword --email service@luojia.local --admin --must-change-password=false
    if ($LASTEXITCODE -ne 0) { throw 'Gitea 服务账号创建失败' }
    @{ username = 'luojia-service'; password = $servicePassword } | ConvertTo-Json | Set-Content -LiteralPath $servicePath -Encoding utf8
}
$giteaAvailable = $false
try { $probe = Invoke-WebRequest -Uri 'http://127.0.0.1:3001/api/v1/version' -NoProxy -SkipHttpErrorCheck -TimeoutSec 2; $giteaAvailable = $probe.StatusCode -in @(200,401,403) } catch { }
if ($giteaAvailable -and -not @(Get-OwnedServiceProcesses 'gitea' $projectRoot $binaryPath).Count) { throw '3001 端口已有其他服务，本项目不会接管。请先释放端口。' }
if (-not $giteaAvailable) {
    $giteaProcess = Start-Process -FilePath $binaryPath -ArgumentList @('--work-path',"`"$giteaDirectory`"",'--config',"`"$iniPath`"",'web') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $dataDirectory 'gitea.stdout.log') -RedirectStandardError (Join-Path $dataDirectory 'gitea.stderr.log')
    Save-ServiceProcesses @($giteaProcess) (Join-Path $dataDirectory 'gitea-process.json')
    for ($attempt = 0; $attempt -lt 45; $attempt++) {
        try { $probe = Invoke-WebRequest -Uri 'http://127.0.0.1:3001/api/v1/version' -NoProxy -SkipHttpErrorCheck -TimeoutSec 2; if ($probe.StatusCode -in @(200,401,403)) { $giteaAvailable = $true; break } } catch { }
        Start-Sleep -Seconds 1
    }
    if (-not $giteaAvailable) { throw 'Gitea 启动失败，请查看 .data 中的日志。' }
}
Save-ServiceProcesses @(Get-OwnedServiceProcesses 'gitea' $projectRoot $binaryPath) (Join-Path $dataDirectory 'gitea-process.json')
$tokenPath = Join-Path $dataDirectory 'gitea-admin-token'
if (-not (Test-Path -LiteralPath $tokenPath)) {
    $service = Get-Content -LiteralPath $servicePath -Raw | ConvertFrom-Json
    $basicToken = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($service.username + ':' + $service.password))
    $tokenResponse = Invoke-RestMethod -Method Post -NoProxy -Uri ('http://127.0.0.1:3001/api/v1/users/' + $service.username + '/tokens') -Headers @{Authorization = 'Basic ' + $basicToken} -ContentType 'application/json' -Body (@{name = 'luojia-platform-' + [DateTimeOffset]::UtcNow.ToUnixTimeSeconds(); scopes = @('all')} | ConvertTo-Json)
    Set-Content -LiteralPath $tokenPath -Value $tokenResponse.sha1 -Encoding utf8 -NoNewline
}
$pythonPath = Join-Path $projectRoot 'backend\.venv\Scripts\python.exe'
Push-Location (Join-Path $projectRoot 'backend')
try { & $pythonPath -m app.cli init-admin; if ($LASTEXITCODE -ne 0) { throw '平台管理员初始化失败' }; & $pythonPath -m app.cli migrate-workspaces; if ($LASTEXITCODE -ne 0) { throw '工作区登记或 Git 可见范围同步失败' } } finally { Pop-Location }
if (-not $NoBackend) {
    $apiAvailable = $false
    try { Invoke-RestMethod -NoProxy -Uri 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 2 | Out-Null; $apiAvailable = $true } catch { }
    if ($apiAvailable -and -not @(Get-OwnedServiceProcesses 'api' $projectRoot $binaryPath).Count) { throw '8000 端口已有其他服务，本项目不会接管。请先释放端口。' }
    if (-not $apiAvailable) {
        $apiProcess = Start-Process -FilePath $pythonPath -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000','--workers','1') -WorkingDirectory (Join-Path $projectRoot 'backend') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $dataDirectory 'api.stdout.log') -RedirectStandardError (Join-Path $dataDirectory 'api.stderr.log')
        Save-ServiceProcesses @($apiProcess) (Join-Path $dataDirectory 'api-process.json')
        for ($attempt = 0; $attempt -lt 30; $attempt++) {
            try { Invoke-RestMethod -NoProxy -Uri 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 2 | Out-Null; $apiAvailable = $true; break } catch { }
            Start-Sleep -Seconds 1
        }
        if (-not $apiAvailable) { throw '平台启动失败，请查看 .data/api.stderr.log。' }
    }
    Save-ServiceProcesses @(Get-OwnedServiceProcesses 'api' $projectRoot $binaryPath) (Join-Path $dataDirectory 'api-process.json')
    Write-Host '平台地址：http://127.0.0.1:8000；管理员凭据见 .data/admin-account.json。'
}

