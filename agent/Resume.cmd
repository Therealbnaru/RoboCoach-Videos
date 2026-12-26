@echo off
if exist "%~dp0..\local\PAUSE" del "%~dp0..\local\PAUSE"
schtasks.exe /Run /TN "RoboCoach Replay OCR"
pause
