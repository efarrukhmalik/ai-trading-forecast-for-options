@echo off
setlocal
cd /d "%~dp0"
start "AI Trading Forecast for Options" powershell.exe -STA -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_app.ps1"
