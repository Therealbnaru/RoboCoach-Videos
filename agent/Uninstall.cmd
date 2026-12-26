@echo off
type nul > "%~dp0..\local\PAUSE"
schtasks.exe /Delete /TN "RoboCoach Replay OCR"
echo Recordings and results stay on disk.
pause
