@echo off
chcp 65001 >nul
cd /d "%~dp0"
venv\Scripts\python fb_auta.py test
pause
