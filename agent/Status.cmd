@echo off
schtasks.exe /Query /TN "RoboCoach Replay OCR"
if exist "%~dp0..\local\status.json" type "%~dp0..\local\status.json"
echo.
pause
