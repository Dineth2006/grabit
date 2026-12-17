# Build GrabIt standalone (one-dir build -> dist\GrabIt\)
@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo [!] .venv not found - create it first:  python -m venv .venv ^&^& .venv\Scripts\pip install -r requirements.txt
  exit /b 1
)
.venv\Scripts\python.exe -m pip install --quiet pyinstaller
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean ^
  --onedir --windowed --name GrabIt ^
  --add-data "app;app" ^
  entry.py
if errorlevel 1 (
  echo [!] build failed
  exit /b 1
)
echo.
echo [OK] Built: dist\GrabIt\GrabIt.exe
echo [OK] Test:  dist\GrabIt\GrabIt.exe          (GUI)
echo [OK] Service: dist\GrabIt\GrabIt.exe --service   (headless)
endlocal
