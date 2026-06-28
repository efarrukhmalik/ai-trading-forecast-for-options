@echo off
setlocal

cd /d "%~dp0"

powershell.exe -STA -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_app.ps1"
