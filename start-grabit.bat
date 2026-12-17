@echo off
rem GrabIt launcher — double-click to run
cd /d %~dp0
if not exist .venv (
    echo Creating virtualenv...
    python -m venv .venv || goto :err
    .venv\Scripts\python.exe -m pip install -q -r requirements.txt || goto :err
)
start "" .venv\Scripts\python.exe -m app.main
exit /b 0

:err
echo Failed to start GrabIt. See message above.
pause
