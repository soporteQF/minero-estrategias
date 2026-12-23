@echo off
setlocal
REM Prepara el minero en tu PC (una sola vez). Requiere Python 3.11+ y Git instalados.
cd /d "%~dp0\..\.."
set "PYTHONUTF8=1"
python -m venv .venv
if errorlevel 1 goto fallo
call .venv\Scripts\activate.bat
pip install -r requirements.txt yfinance
if errorlevel 1 goto fallo
if "%MINERO_DATA%"=="" set "MINERO_DATA=%USERPROFILE%\minero_datos"
setx MINERO_DATA "%MINERO_DATA%"
python -m minero.data.descargar
if errorlevel 1 goto fallo
python -m minero.data.build NQ ES YM
if errorlevel 1 goto fallo
echo.
echo Listo. Para correr el trabajador: scripts\windows\correr_trabajador.bat
pause
exit /b 0

:fallo
echo.
echo Algo fallo en la preparacion. Mira el mensaje de arriba.
pause
exit /b 1
