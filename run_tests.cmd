@echo off
setlocal
cd /d "%~dp0"

echo [INFO] Project root: %CD%

where py >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    py -m pytest -q
) else (
    python -m pytest -q
)

set EXIT_CODE=%ERRORLEVEL%
if NOT %EXIT_CODE% EQU 0 (
    echo.
    echo [ERROR] Tests failed with exit code %EXIT_CODE%.
    echo [HINT] Install dependencies first: python -m pip install -r requirements.txt
)
exit /b %EXIT_CODE%
