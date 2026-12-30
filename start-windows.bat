@echo off
cd /d "%~dp0"
if not exist .venv\ready (
  py -3 -m venv .venv || (echo Install Python 3.12 from python.org first, then run this again. & pause & exit /b)
  .venv\Scripts\python -m pip install -r requirements.txt && .venv\Scripts\python -m playwright install chromium && echo ok> .venv\ready
)
if not exist .venv\ready (echo Installation did not finish. Check your internet connection and run this again. & pause & exit /b)
set ENABLE_SCHEDULER=1
set AUTO_RUN=1
start "" /b cmd /c "timeout /t 6 >nul & start http://localhost:8000"
.venv\Scripts\python -m uvicorn backend.main:app
pause
