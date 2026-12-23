@echo off
setlocal
REM Corre un ciclo del trabajador en tu PC y comparte el resultado con GitHub.
REM Uso:  correr_trabajador.bat            (ciclo normal)
REM       correr_trabajador.bat --semanal  (busqueda grande; aprovecha todos los nucleos de tu PC)
REM Antes de correr toma el candado del estado (scripts\candado.py): si GitHub u otra corrida esta
REM escribiendo estado\, no corre. Al final sube sin pisar a nadie: si hay conflicto, no sube nada a main.
cd /d "%~dp0\..\.."
if not exist ".venv\Scripts\activate.bat" (
  echo No esta el entorno .venv: corre primero scripts\windows\instalar.bat
  exit /b 1
)
call .venv\Scripts\activate.bat
if "%MINERO_DATA%"=="" set "MINERO_DATA=%USERPROFILE%\minero_datos"
set "PYTHONUTF8=1"
set "DUENO=pc %COMPUTERNAME%"

python scripts\candado.py tomar --dueno "%DUENO%"
if errorlevel 1 (
  echo No se corre: otra corrida tiene el candado del estado, o git fallo. Mira el mensaje de arriba.
  exit /b 1
)
python -m minero.data.build NQ ES YM
if errorlevel 1 goto fallo
python -m minero.trabajador --origen manual %*
if errorlevel 1 goto fallo
python scripts\candado.py guardar --dueno "%DUENO%" --mensaje "Trabajador: corrida en mi PC"
if errorlevel 1 (
  echo No se pudo subir el estado sin pisar otra corrida. Mira el mensaje de arriba.
  exit /b 1
)
echo Listo: estado guardado en GitHub.
exit /b 0

:fallo
echo Algo fallo; no se sube nada. Se suelta el candado.
python scripts\candado.py soltar --dueno "%DUENO%"
exit /b 1
