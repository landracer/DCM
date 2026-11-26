@echo off
REM DayZConfigMaster - one-click launcher (Windows)
REM
REM First run: creates .venv and installs dependencies automatically.
REM Every run afterwards: just launches.
REM
REM   start.bat            -> open the GUI
REM   start.bat cli ...    -> run the CLI (e.g. start.bat cli instance drift -i 1)
REM   start.bat test       -> run the test suite
setlocal
cd /d "%~dp0"

set "PY=.venv\Scripts\python.exe"

if not exist "%PY%" (
    echo First run: setting up the virtual environment ^(one time, ~1 min^)...
    where py >nul 2>nul
    if %errorlevel%==0 (
        py -3.13 -m venv .venv 2>nul && goto :venvok
        py -3.12 -m venv .venv 2>nul && goto :venvok
        py -3.11 -m venv .venv 2>nul && goto :venvok
        py -3.10 -m venv .venv 2>nul && goto :venvok
        py -3    -m venv .venv 2>nul && goto :venvok
    )
    where python >nul 2>nul
    if %errorlevel%==0 (
        python -m venv .venv 2>nul && goto :venvok
    )
    echo ERROR: Python 3.10+ was not found.
    echo Install it from https://www.python.org/downloads/ ^(tick "Add python.exe to PATH"^).
    echo Make sure it includes the "tkinter and IDLE" component ^(included by default^).
    exit /b 1
)

:venvok
if not exist .venv\.dcm_installed (
    echo Installing dependencies ^(one time^)...
    "%PY%" -m pip install --quiet --upgrade pip
    "%PY%" -m pip install --quiet -e . || exit /b 1
    echo done> .venv\.dcm_installed
)

set "CMD=%~1"
if "%CMD%"=="" set "CMD=gui"
shift

if /i "%CMD%"=="gui" (
    "%PY%" -c "import tkinter" 2>nul || (
        echo ERROR: tkinter is missing from the Python in .venv.
        echo Reinstall Python from python.org and keep the default ^(full^) install.
        exit /b 1
    )
    "%PY%" main.py
    exit /b %errorlevel%
)

if /i "%CMD%"=="cli" (
    "%PY%" -m dayzconfigmaster %*
    exit /b %errorlevel%
)

if /i "%CMD%"=="test" (
    "%PY%" -m pip install --quiet -e ".[dev]"
    "%PY%" -m pytest -q
    exit /b %errorlevel%
)

echo usage: start.bat [gui ^| cli ... ^| test] 1>&2
exit /b 2
