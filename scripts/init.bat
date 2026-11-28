@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "PYTHON_CMD=python.exe"
set "PYTHON_ARGS="
if exist "%~dp0..\.venv\Scripts\python.exe" (
    set "PYTHON_CMD=%~dp0..\.venv\Scripts\python.exe"
) else (
    where py.exe >nul 2>&1
    if not errorlevel 1 (
        set "PYTHON_CMD=py.exe"
        set "PYTHON_ARGS=-3"
    )
)

"%PYTHON_CMD%" %PYTHON_ARGS% "%~dp0organize_problems.py"
if not "%errorlevel%"=="0" exit /b %errorlevel%

"%PYTHON_CMD%" %PYTHON_ARGS% "%~dp0update_readme.py"
if not "%errorlevel%"=="0" exit /b %errorlevel%

"%PYTHON_CMD%" %PYTHON_ARGS% "%~dp0generate_streak.py"
exit /b %errorlevel%
