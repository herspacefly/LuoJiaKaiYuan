@echo off
setlocal
set "LUOJIA_PWSH="
if exist "E:\Software_after2026\PowerShell\pwsh.exe" set "LUOJIA_PWSH=E:\Software_after2026\PowerShell\pwsh.exe"
if not defined LUOJIA_PWSH for %%I in (pwsh.exe) do set "LUOJIA_PWSH=%%~$PATH:I"
if not defined LUOJIA_PWSH if exist "%ProgramFiles%\PowerShell\7\pwsh.exe" set "LUOJIA_PWSH=%ProgramFiles%\PowerShell\7\pwsh.exe"
if not defined LUOJIA_PWSH if exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\native\powershell\pwsh.exe" set "LUOJIA_PWSH=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\native\powershell\pwsh.exe"
if not defined LUOJIA_PWSH (
    echo PowerShell 7.2+ was not found. Install it in E:\Software_after2026\PowerShell or add pwsh.exe to PATH.
    pause
    exit /b 1
)
"%LUOJIA_PWSH%" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\launch.ps1" %*
set "LUOJIA_EXIT=%ERRORLEVEL%"
if not "%LUOJIA_EXIT%"=="0" pause
exit /b %LUOJIA_EXIT%
