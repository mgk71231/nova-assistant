@echo off
title NOVA
cd /d "%~dp0"
if not exist nova.py goto zip
set PY=
py -3 -V >nul 2>nul
if not errorlevel 1 set PY=py -3
if defined PY goto run
python -V >nul 2>nul
if not errorlevel 1 set PY=python
if defined PY goto run
for /d %%p in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*" "C:\Python3*") do if exist "%%~p\python.exe" set PY="%%~p\python.exe"
if defined PY goto run
start "" "need-python.html"
exit /b
:run
%PY% nova.py
if errorlevel 1 pause
exit /b
:zip
powershell -NoProfile -Command "Add-Type -AssemblyName System.Windows.Forms;[void][Windows.Forms.MessageBox]::Show([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('7JWV7LaV7J2EIOuovOyggCDtkoDslrQg7KO87IS47JqULgoK7JWV7LaVIO2MjOydvOydhCDrp4jsmrDsiqQg7Jik66W47Kq9IOuyhO2KvOycvOuhnCDriITrpbTqs6AgIuyVley2lSDtkoDquLAi66W8IO2VnCDri6TsnYwsIO2SgOumsCDtj7TrjZQg7JWI7J2YIE5PVkEuYmF07J2EIOyLpO2Wie2VmOuptCDrj7zsmpQu')),'NOVA')"
