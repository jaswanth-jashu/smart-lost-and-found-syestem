@echo off
cd /d "%~dp0"
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
python --version >nul 2>&1 || ( echo Python is not installed or not on PATH. See INSTALL.md. & pause & exit /b 1 )
python -c "import customtkinter, PIL" >nul 2>&1 || ( echo Packages are missing. Run install.bat first. & pause & exit /b 1 )
python main.py
if errorlevel 1 pause
