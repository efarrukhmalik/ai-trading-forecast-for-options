@echo off
setlocal

cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    set "PYTHON_EXE=.venv\Scripts\python.exe"
) else if exist "..\py312\python.exe" (
    set "BASE_PYTHON=..\py312\python.exe"
) else (
    where py >nul 2>nul
    if not errorlevel 1 (
        set "BASE_PYTHON=py -3.12"
    ) else (
        where python >nul 2>nul
        if not errorlevel 1 (
            set "BASE_PYTHON=python"
        ) else (
            echo Python was not found. Install Python 3.12, then run setup_windows.bat again.
            exit /b 1
        )
    )
)

if not exist ".venv\Scripts\python.exe" (
    %BASE_PYTHON% -m venv .venv
    if errorlevel 1 exit /b 1
    set "PYTHON_EXE=.venv\Scripts\python.exe"
)

"%PYTHON_EXE%" -m pip install --upgrade pip
"%PYTHON_EXE%" -m pip install -r requirements.txt
"%PYTHON_EXE%" -m pip install -e .

echo.
echo Setup complete. Run the app with START_HERE_RUN_VISIBLE_APP.cmd or run_app.bat
