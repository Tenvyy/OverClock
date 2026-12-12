@echo off
setlocal
cd /d "%~dp0"

set PY=python
where py >nul 2>nul && set PY=py

echo Installing PyInstaller...
%PY% -m pip install --upgrade pyinstaller
if errorlevel 1 goto :fail

echo.
echo Building OverClock.exe...
%PY% -m PyInstaller --onefile --windowed --noconfirm --name OverClock launcher.py
if errorlevel 1 goto :fail

echo.
echo Building OverClock Updater.exe...
%PY% -m PyInstaller --onefile --windowed --noconfirm --name "OverClock Updater" updater.py
if errorlevel 1 goto :fail

echo.
if not exist "dist\app" mkdir "dist\app"
if not exist "dist\app\overclock.py" (
    copy /Y overclock.py "dist\app\overclock.py" >nul
    echo Copied overclock.py into dist\app
) else (
    echo dist\app\overclock.py already exists - leaving it alone so updates you installed are kept.
)

echo.
echo Done! Your OverClock folder is: %~dp0dist
echo   OverClock.exe          - the app
echo   OverClock Updater.exe  - installs new versions
echo   app\                   - the app code (updated by the Updater)
pause
exit /b 0

:fail
echo.
echo Something went wrong. Make sure Python 3 is installed (open Command Prompt and type: py --version).
echo Also close OverClock if it's running, then try again.
pause
exit /b 1
