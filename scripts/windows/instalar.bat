@echo off
REM Prepara el minero en tu PC (una sola vez). Requiere Python 3.11+ y Git instalados.
cd /d "%~dp0\..\.."
python -m venv .venv
call .venv\Scripts\activate.bat
pip install -r requirements.txt yfinance
if "%MINERO_DATA%"=="" set MINERO_DATA=%USERPROFILE%\minero_datos
setx MINERO_DATA "%MINERO_DATA%"
python -m minero.data.descargar
python -m minero.data.build NQ ES YM
echo.
echo Listo. Para correr el trabajador: scripts\windows\correr_trabajador.bat
pause
