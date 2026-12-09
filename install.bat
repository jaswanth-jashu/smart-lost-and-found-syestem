@echo off
REM Installs the Smart Lost and Found System on Windows.
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
  echo Python is not installed. Download it from https://www.python.org/downloads/
  echo During setup, tick "Add python.exe to PATH", then run this file again.
  pause & exit /b 1
)
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 ( echo Installation failed. & pause & exit /b 1 )
echo.
echo Installation finished.
echo   Website : double-click start_web.bat   (open http://127.0.0.1:5000)
echo   Desktop : double-click start_desktop.bat
pause
