@echo off
chcp 65001 >nul
cd /d "%~dp0"
taskkill /f /im pythonw.exe >nul 2>nul
venv\Scripts\python fb_auta.py prihlasenie
call "%~dp0spusti.bat"
