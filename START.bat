@echo off
setlocal
cd /d "%~dp0"
title AI Student Study Planner

rem ---- find Python ----
set "PY=python"
where python >nul 2>nul
if errorlevel 1 (
  where py >nul 2>nul
  if errorlevel 1 (
    echo Python was not found. Install it from python.org and tick "Add python.exe to PATH".
    pause
    exit /b 1
  )
  set "PY=py"
)

rem ---- 1. virtual environment ----
if not exist "venv\Scripts\python.exe" (
  echo [1/4] Creating virtual environment...
  %PY% -m venv venv
  if errorlevel 1 goto fail
)

rem ---- 2. libraries, first run only ----
if not exist "venv\installed.txt" (
  echo [2/4] Installing libraries - first time only, takes 1 to 3 minutes...
  "venv\Scripts\python.exe" -m pip install --upgrade pip
  "venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto fail
  echo ok> "venv\installed.txt"
)

rem ---- 3. settings file ----
if exist ".env" (
  findstr /c:"your_password" ".env" >nul && del ".env"
)
if not exist ".env" (
  echo [3/4] Creating settings file .env
  > ".env" echo DATABASE_URL=sqlite:///./demo.db
  >> ".env" echo SECRET_KEY=local-%RANDOM%%RANDOM%%RANDOM%%RANDOM%
  >> ".env" echo TIMEZONE=Asia/Riyadh
  >> ".env" echo GEMINI_API_KEY=
  >> ".env" echo GEMINI_MODEL=gemini-2.5-flash
  >> ".env" echo AI_LANGUAGE=ar
)

rem ---- 4. demo data, first run only ----
if not exist "demo.db" (
  echo [4/4] Adding demo data...
  "venv\Scripts\python.exe" -m scripts.seed_demo
  if errorlevel 1 goto fail
)

echo.
echo ==========================================================
echo   The app is running:  http://127.0.0.1:8000
echo   Login:  demo@student.kau.edu.sa   /   Demo1234
echo   Keep this window open. Close it to stop the app.
echo ==========================================================
echo.
start "" cmd /c "timeout /t 4 >nul && start http://127.0.0.1:8000"
"venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
goto end

:fail
echo.
echo Something went wrong. Take a screenshot of this window and send it.
pause
exit /b 1

:end
pause
