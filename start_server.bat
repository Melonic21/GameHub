@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv (
    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
)
.venv\Scripts\python -m uvicorn main:app --host 0.0.0.0 --port 8000
pause
