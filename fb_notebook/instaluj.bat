@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Instalacia prezeraca Facebooku ===

set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY ( where python >nul 2>nul && set PY=python )
if not defined PY (
  echo Python nie je nainstalovany, instalujem ho...
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  echo.
  echo Python je nainstalovany. ZATVOR toto okno a spusti instaluj.bat ESTE RAZ.
  pause
  exit /b
)

%PY% -m venv venv || ( echo Nepodarilo sa vytvorit prostredie. & pause & exit /b )
venv\Scripts\python -m pip install --upgrade pip
venv\Scripts\python -m pip install -r poziadavky.txt || ( echo Instalacia balickov zlyhala. & pause & exit /b )
venv\Scripts\python -m playwright install chromium || ( echo Instalacia prehliadaca zlyhala. & pause & exit /b )

echo.
echo === Prihlasenie do Facebooku ===
venv\Scripts\python fb_auta.py prihlasenie

echo.
echo === Automaticke spustanie po zapnuti ===
schtasks /create /tn "FB auta" /tr "\"%~dp0spusti.bat\"" /sc onlogon /f
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0

echo.
echo === Skusobne kolo (nic sa neposiela) ===
venv\Scripts\python fb_auta.py test

echo.
echo Spustam prezerac na pozadi...
call "%~dp0spusti.bat"
echo HOTOVO. Notebook nechaj zapnuty v nabijacke. Zaznam najdes v log.txt
pause
