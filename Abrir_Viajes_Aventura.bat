@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" app_grafica.py
) else (
    python -m pip install -q -r requirements.txt
    start "" pythonw app_grafica.py
)
