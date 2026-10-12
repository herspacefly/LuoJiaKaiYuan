#Requires -Version 7.2
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
. (Join-Path $PSScriptRoot 'processes.ps1')
$binaryPath = Get-GiteaBinary $projectRoot
foreach ($serviceName in @('api','gitea')) {
    $recordPath = Join-Path $projectRoot ".data/$serviceName-process.json"
    # 找回属于本项目的子进程，处理 Windows venv 启动器产生的实际服务进程。
    $owned = @(Get-OwnedServiceProcesses $serviceName $projectRoot $binaryPath)
    $records = @($owned | ForEach-Object { @{ pid = $_.Id; started = $_.StartTime.ToUniversalTime().ToString('o'); executable = $_.Path } })
    if (Test-Path -LiteralPath $recordPath) {
        $records += @(Get-Content -LiteralPath $recordPath -Raw | ConvertFrom-Json)
    }
    # 子进程较晚创建，先停止；每个 PID 都复核开始时间和可执行路径。
    foreach ($record in $records | Group-Object pid | ForEach-Object { $_.Group[0] } | Sort-Object started -Descending) {
        $serviceProcess = Get-Process -Id $record.pid -ErrorAction SilentlyContinue
        if ($serviceProcess -and $serviceProcess.StartTime.ToUniversalTime().Ticks -eq ([datetime]$record.started).ToUniversalTime().Ticks -and $serviceProcess.Path -eq $record.executable) {
            Stop-Process -Id $serviceProcess.Id -ErrorAction SilentlyContinue
        }
    }
    if (Test-Path -LiteralPath $recordPath) { Remove-Item -LiteralPath $recordPath }
}
Write-Host '本项目启动的服务已停止。'

