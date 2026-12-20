@echo off
REM Corre un ciclo del trabajador en tu PC y comparte el resultado con GitHub.
REM Uso:  correr_trabajador.bat            (ciclo normal)
REM       correr_trabajador.bat --semanal  (búsqueda grande; aprovecha todos los núcleos de tu PC)
cd /d "%~dp0\..\.."
call .venv\Scripts\activate.bat
if "%MINERO_DATA%"=="" set MINERO_DATA=%USERPROFILE%\minero_datos
git pull --rebase
python -m minero.data.build NQ ES YM
python -m minero.trabajador %*
git add estado
git commit -m "Trabajador: corrida en mi PC"
git pull --rebase -X theirs
git push
