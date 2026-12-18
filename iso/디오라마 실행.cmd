@echo off
cd /d "%~dp0"
python -B live.py --open
if errorlevel 1 pause
