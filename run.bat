@echo off
REM Ruta MBA - levanta el servidor local con el codigo ACTUAL y abre el navegador.
REM Si ya habia un servidor en 8120, lo reinicia (para no seguir viendo la version vieja).
REM Segunda ejecucion no duplica proceso: mata el anterior antes de arrancar.
cd /d "%~dp0"
set PORT=8120

echo Deteniendo el servidor anterior en %PORT%, si lo hay...
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":%PORT% " ^| findstr "LISTENING"') do taskkill /PID %%p /F >nul 2>&1
ping -n 2 127.0.0.1 >nul

echo Arrancando Ruta MBA...
REM pythonw = sin ventana de consola. RUTA_QUIET evita escribir al stderr inexistente.
set RUTA_QUIET=1
where pythonw >nul 2>&1
if errorlevel 1 (
  start "" /b python app\server.py --port %PORT%
) else (
  start "" /b pythonw app\server.py --port %PORT%
)

REM esperar a que /api/bootstrap responda
set /a tries=0
:wait
ping -n 2 127.0.0.1 >nul
curl -s -o nul -m 3 http://127.0.0.1:%PORT%/api/bootstrap
if not errorlevel 1 goto ready
set /a tries+=1
if %tries% lss 15 goto wait

echo.
echo No arranco. Para ver el error, ejecuta en esta carpeta:
echo     python app\server.py --port %PORT%
echo.
pause
exit /b 1

:ready
echo Listo. Abriendo http://127.0.0.1:%PORT%
start "" http://127.0.0.1:%PORT%
