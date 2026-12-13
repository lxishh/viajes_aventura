@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt >nul 2>&1
    start "" ".venv\Scripts\pythonw.exe" app_grafica.py
) else (
    python -m pip install -q -r requirements.txt >nul 2>&1
    start "" pythonw app_grafica.py
)
