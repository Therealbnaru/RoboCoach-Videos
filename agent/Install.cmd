@echo off
setlocal
set "PYW=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\pythonw.exe"
if exist "%~dp0..\.venv\Scripts\pythonw.exe" set "PYW=%~dp0..\.venv\Scripts\pythonw.exe"
powershell.exe -NoProfile -File "%~dp0install.ps1" -Pythonw "%PYW%"
if errorlevel 1 echo Installation could not be confirmed. Check the error above.
pause
