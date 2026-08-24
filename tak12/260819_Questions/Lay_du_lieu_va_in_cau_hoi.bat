@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

where py >nul 2>1
if %ERRORLEVEL% EQU 0 (
    set "PYTHON_CMD=py -3"
) else (
    where python >nul 2>1
    if %ERRORLEVEL% EQU 0 (
        set "PYTHON_CMD=python"
    ) else (
        echo Python 3 was not found in PATH.
        echo Please install Python 3 or ensure either "py" or "python" is available.
        pause
        exit /b 1
    )
)

echo [0/3] Installing Playwright browser if needed...
%PYTHON_CMD% -m playwright install chromium
if errorlevel 1 (
    echo Playwright browser install failed.
    echo Run this manually if needed:
    echo   %PYTHON_CMD% -m pip install playwright
    echo   %PYTHON_CMD% -m playwright install chromium
    pause
    exit /b %errorlevel%
)

echo [1/3] Refreshing browser cookies from TAK12...
%PYTHON_CMD% get_cookies.py --url https://school.tak12.com --output cookies.txt
if errorlevel 1 (
    echo Failed to get fresh cookies.
    pause
    exit /b %errorlevel%
)

echo [2/3] Fetching questions from TAK12...
%PYTHON_CMD% fetch_questions.py --cookies cookies.txt --query query.sql --output questions.json
if errorlevel 1 (
    echo Failed to fetch questions.
    pause
    exit /b %errorlevel%
)

echo [3/3] Converting questions to HTML...
%PYTHON_CMD% convert_json_to_html.py --input questions.json --output questions.html
if errorlevel 1 (
    echo Failed to convert JSON to HTML.
    pause
    exit /b %errorlevel%
)

echo.
echo Success! Output files created:
 echo   - cookies.txt
 echo   - questions.json
 echo   - questions.html
pause
exit /b 0
