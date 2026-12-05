@echo off
setlocal enabledelayedexpansion

echo ============================================================
echo   SmokeTrace AI - Synthetic Environmental Intelligence
echo   SYNTHETIC DEMO ENVIRONMENT - ALL DATA IS SIMULATED
echo ============================================================

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    exit /b 1
)

where node >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Node.js is not installed or not in PATH.
    exit /b 1
)

for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000 " ^| findstr "LISTENING"') do (
    echo [ERROR] Port 8000 is already in use by PID %%a.
    echo Please stop the process using port 8000 before starting SmokeTrace AI.
    exit /b 1
)

if not exist "backend\.venv\Scripts\python.exe" (
    echo [1/4] Creating Python virtual environment...
    python -m venv backend\.venv
    if errorlevel 1 exit /b 1
)

echo [2/4] Checking Python dependencies...
backend\.venv\Scripts\python.exe -c "import fastapi, sqlalchemy, sklearn" >nul 2>nul
if errorlevel 1 (
    backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
    if errorlevel 1 exit /b 1
)

if not exist "frontend\node_modules" (
    echo [3/4] Installing frontend dependencies...
    pushd frontend
    call npm install
    if errorlevel 1 (
        popd
        exit /b 1
    )
    popd
)

echo [4/4] Building frontend production bundle...
pushd frontend
call npm run build
if errorlevel 1 (
    popd
    exit /b 1
)
popd

echo.
echo SmokeTrace AI is running -^> http://localhost:8000 (API docs: http://localhost:8000/docs)
echo.

set PYTHONPATH=%CD%\backend
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
