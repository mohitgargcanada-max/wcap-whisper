@echo off
setlocal
cd /d "%~dp0"
py -3.12 -c "import tkinter,sys; assert sys.maxsize > 2**32" || goto :missing
py -3.12 -m venv .venv || goto :failed
.venv\Scripts\python.exe install.py || goto :failed
choice /m "Install local Whisper too (about 1.5 GB for model plus dependencies)"
if errorlevel 2 goto :done
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto :failed
.venv\Scripts\python.exe install.py --model || goto :failed
:done
echo Setup complete. Open Start.cmd to record.
pause
exit /b 0
:missing
echo Install 64-bit Python 3.12 with Tcl/Tk and the py launcher from python.org.
:failed
echo Setup did not finish. Review the error above.
pause
exit /b 1
