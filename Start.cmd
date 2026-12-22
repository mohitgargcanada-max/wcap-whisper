@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" goto :setup
if not exist "wcap-x64.exe" goto :setup
start "" ".venv\Scripts\pythonw.exe" "panel.py"
exit /b
:setup
echo Run Setup.cmd first.
pause
