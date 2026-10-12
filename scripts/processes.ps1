function Get-OwnedServiceProcesses([string]$Service, [string]$ProjectRoot, [string]$BinaryPath) {
    $configPath = Join-Path $ProjectRoot '.data\gitea\app.ini'
    $pythonPath = Join-Path $ProjectRoot 'backend\.venv\Scripts\python.exe'
    foreach ($entry in Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'gitea.exe'") {
        $command = [string]$entry.CommandLine
        $owned = if ($Service -eq 'gitea') {
            $entry.ExecutablePath -eq $BinaryPath -and $command.Contains($configPath, [StringComparison]::OrdinalIgnoreCase) -and $command -match '\bweb\b'
        } else {
            $command.Contains($pythonPath, [StringComparison]::OrdinalIgnoreCase) -and $command -match 'uvicorn\s+app\.main:app'
        }
        if ($owned) { Get-Process -Id $entry.ProcessId -ErrorAction SilentlyContinue }
    }
}

function Save-ServiceProcesses($Processes, [string]$RecordPath) {
    $records = @($Processes | ForEach-Object {
        @{ pid = $_.Id; started = $_.StartTime.ToUniversalTime().ToString('o'); executable = $_.Path }
    })
    if ($records.Count) { ConvertTo-Json -InputObject $records | Set-Content -LiteralPath $RecordPath -Encoding utf8 }
}

function Get-GiteaBinary([string]$ProjectRoot) {
    $binaryPath = 'E:\Software_after2026\Gitea\gitea.exe'
    $envPath = Join-Path $ProjectRoot '.env'
    if (Test-Path -LiteralPath $envPath) {
        $line = Get-Content -LiteralPath $envPath | Where-Object { $_ -match '^GITEA_BINARY=' } | Select-Object -First 1
        if ($line) { $binaryPath = $line.Substring(13) }
    }
    [IO.Path]::GetFullPath($binaryPath)
}
