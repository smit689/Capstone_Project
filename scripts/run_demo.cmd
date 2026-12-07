@echo off
setlocal
set "PROJECT_ROOT=%~dp0.."
for %%I in ("%PROJECT_ROOT%") do set "PROJECT_ROOT=%%~fI"
set "PYTHON=%PROJECT_ROOT%\.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo Project virtual environment not found.
    echo First run: python -m venv .venv
    echo Then run:  .venv\Scripts\python.exe -m pip install -e ".[dev]"
    exit /b 1
)

pushd "%PROJECT_ROOT%" || exit /b 1
set "PYTHONPATH=%PROJECT_ROOT%\src"

"%PYTHON%" -m self_healing_cicd.cli check-runbook
if errorlevel 1 goto failed

"%PYTHON%" -m self_healing_cicd.cli offline-demo --audit-path "data\simple_demo.sqlite3"
if errorlevel 1 goto failed

"%PYTHON%" -m self_healing_cicd.cli audit-report --audit-path "data\simple_demo.sqlite3"
if errorlevel 1 goto failed

popd
exit /b 0

:failed
set "RESULT=%ERRORLEVEL%"
popd
exit /b %RESULT%
