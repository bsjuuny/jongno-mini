@echo off
cd /d "%~dp0"
python -B vault.py
if errorlevel 1 pause
