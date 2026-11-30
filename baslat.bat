@echo off
chcp 65001 >nul
set "DIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$listen = Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue; if (-not $listen) { Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*app.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Start-Process -FilePath '%DIR%.venv_work\Scripts\python.exe' -ArgumentList 'app.py' -WorkingDirectory '%DIR%' -WindowStyle Hidden; for ($i=0; $i -lt 60; $i++) { Start-Sleep -Milliseconds 500; if (Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue) { break } } }"
start "" http://127.0.0.1:5000/
