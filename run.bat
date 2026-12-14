@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    where py >nul 2>nul
    if errorlevel 1 (
        echo Python Launcher (py) was not found. Install Python and enable the launcher.
        pause
        exit /b 1
    )
    py -3.14 -m venv .venv 2>nul
    if errorlevel 1 py -3 -m venv .venv
    if errorlevel 1 (
        echo Could not create the virtual environment.
        pause
        exit /b 1
    )
)

call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
if errorlevel 1 goto :error
python -m pip install -r requirements.txt
if errorlevel 1 goto :error
python main.py
set "APP_EXIT=%ERRORLEVEL%"
if not "%APP_EXIT%"=="0" echo JamPogeun exited with code %APP_EXIT%.
pause
exit /b %APP_EXIT%

:error
echo Dependency installation failed. Check your internet connection and Python version.
pause
exit /b 1
