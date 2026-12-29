@echo off
setlocal
cd /d "%~dp0"
py -3 -B -m jblibre
if errorlevel 1 (
    echo Install Python 3.10 or newer with Tk and run py -3 -m pip install pyserial
    pause
)
