@echo off
setlocal EnableExtensions EnableDelayedExpansion

rem ============================================================
rem Enterprise Knowledge Assistant project launcher
rem Root entrypoint for backend, frontend, and Ollama startup.
rem ============================================================

rem Use a consistent color for success, warning, and error output.
color 0A

rem Keep every path relative to this script so the launcher is portable.
set "PROJECT_ROOT=%~dp0"
set "BACKEND_DIR=%PROJECT_ROOT%backend"
set "FRONTEND_DIR=%PROJECT_ROOT%frontend"
set "BACKEND_VENV=%BACKEND_DIR%\.venv"
set "BACKEND_ACTIVATE=%BACKEND_VENV%\Scripts\activate.bat"
set "BACKEND_REQUIREMENTS=%BACKEND_DIR%\requirements.txt"
set "FRONTEND_PACKAGE=%FRONTEND_DIR%\package.json"
set "FRONTEND_NODE_MODULES=%FRONTEND_DIR%\node_modules"
set "SWAGGER_URL=http://127.0.0.1:8000/docs"
set "FRONTEND_URL=http://localhost:5173"
set "OLLAMA_MODEL_QWEN=qwen2.5:3b"
set "OLLAMA_MODEL_EMBED=bge-m3:latest"

rem Track startup state for the final summary.
set "BACKEND_STARTED=No"
set "FRONTEND_STARTED=No"
set "OLLAMA_READY=No"
set "SWAGGER_OPENED=No"

echo.
echo ============================================================
echo   Enterprise Knowledge Assistant
echo   Project Startup Launcher
echo ============================================================
echo.

rem ------------------------------------------------------------
rem Step 1: Verify Python is installed.
rem ------------------------------------------------------------
echo [INFO] Checking Python...
where python >nul 2>&1
if errorlevel 1 (
    where py >nul 2>&1
    if errorlevel 1 (
        color 0C
        echo [ERROR] Python was not found on PATH.
        echo [HELP] Install Python 3 and rerun start_project.bat.
        pause
        exit /b 1
    )
    set "PYTHON_CMD=py -3"
) else (
    set "PYTHON_CMD=python"
)
echo [OK] Python is available.

rem ------------------------------------------------------------
rem Step 2: Verify Node.js and npm are installed.
rem ------------------------------------------------------------
echo [INFO] Checking Node.js and npm...
where node >nul 2>&1
if errorlevel 1 (
    color 0C
    echo [ERROR] Node.js was not found on PATH.
    echo [HELP] Install Node.js and rerun start_project.bat.
    pause
    exit /b 1
)
where npm >nul 2>&1
if errorlevel 1 (
    color 0C
    echo [ERROR] npm was not found on PATH.
    echo [HELP] Install Node.js with npm and rerun start_project.bat.
    pause
    exit /b 1
)
echo [OK] Node.js and npm are available.

rem ------------------------------------------------------------
rem Step 3: Verify Ollama is installed.
rem ------------------------------------------------------------
echo [INFO] Checking Ollama...
where ollama >nul 2>&1
if errorlevel 1 (
    color 0C
    echo [ERROR] Ollama was not found on PATH.
    echo [HELP] Install Ollama and rerun start_project.bat.
    pause
    exit /b 1
)
echo [OK] Ollama CLI is available.

rem ------------------------------------------------------------
rem Step 4: Prepare the backend virtual environment.
rem ------------------------------------------------------------
echo [INFO] Preparing backend environment...
if not exist "%BACKEND_DIR%" (
    color 0C
    echo [ERROR] Backend folder not found at backend\.
    pause
    exit /b 1
)
if not exist "%BACKEND_ACTIVATE%" (
    echo [INFO] backend\.venv was not found. Creating it now...
    pushd "%BACKEND_DIR%"
    if errorlevel 1 (
        color 0C
        echo [ERROR] Could not enter the backend directory.
        pause
        exit /b 1
    )
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 (
        color 0C
        echo [ERROR] Failed to create backend\.venv.
        popd
        pause
        exit /b 1
    )
    popd
    echo [OK] Backend virtual environment created.
) else (
    echo [OK] Backend virtual environment already exists.
)

rem Activate the virtual environment in this session for dependency installation.
pushd "%BACKEND_DIR%"
if errorlevel 1 (
    color 0C
    echo [ERROR] Could not enter the backend directory.
    pause
    exit /b 1
)
call ".venv\Scripts\activate.bat"
if errorlevel 1 (
    color 0C
    echo [ERROR] Failed to activate backend\.venv.
    popd
    pause
    exit /b 1
)
echo [OK] Backend virtual environment activated.

rem Set up local environment file if it does not exist
if not exist "%PROJECT_ROOT%.env" (
    echo [INFO] .env file was not found in project root. Creating from template...
    if exist "%BACKEND_DIR%\.env.example" (
        copy "%BACKEND_DIR%\.env.example" "%PROJECT_ROOT%.env" >nul
        powershell -Command "(Get-Content '%PROJECT_ROOT%.env') -replace 'OLLAMA_LLM_MODEL=qwen3', 'OLLAMA_LLM_MODEL=%OLLAMA_MODEL_QWEN%' -replace 'OLLAMA_EMBEDDING_MODEL=bge-m3', 'OLLAMA_EMBEDDING_MODEL=%OLLAMA_MODEL_EMBED%' | Set-Content '%PROJECT_ROOT%.env'"
        echo [OK] .env file created and configured.
    ) else (
        echo [WARN] .env.example was not found in backend\. .env file could not be created automatically.
    )
) else (
    echo [OK] .env configuration file already exists.
)

rem Check for the Visual C++ build tools before installing packages that may need compilation.
where cl >nul 2>&1
if errorlevel 1 (
    color 0E
    echo [WARN] Microsoft Visual C++ build tools were not found on PATH.
    echo [WARN] Some Python packages may need them to build native extensions on Windows.
    echo [WARN] If pip fails on chroma-hnswlib, install the Microsoft C++ Build Tools and rerun this script.
)

rem Install backend dependencies only if requirements.txt exists.
if exist "%BACKEND_REQUIREMENTS%" (
    echo [INFO] Installing backend dependencies from requirements.txt...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        color 0C
        echo [ERROR] Backend dependency installation failed.
        echo [HELP] The chroma-hnswlib package needs Microsoft Visual C++ Build Tools on Windows.
        echo [HELP] Install them from: https://visualstudio.microsoft.com/visual-cpp-build-tools/
        echo [HELP] Then rerun start_project.bat.
        popd
        pause
        exit /b 1
    )
    echo [OK] Backend dependencies are installed.
) else (
    color 0E
    echo [WARN] requirements.txt was not found in backend\.
    echo [WARN] Backend dependencies were not installed.
)
popd

rem ------------------------------------------------------------
rem Step 5: Prepare the frontend dependencies.
rem ------------------------------------------------------------
echo [INFO] Preparing frontend environment...
if not exist "%FRONTEND_DIR%" (
    color 0C
    echo [ERROR] Frontend folder not found at frontend\.
    pause
    exit /b 1
)
if not exist "%FRONTEND_PACKAGE%" (
    color 0C
    echo [ERROR] package.json was not found in frontend\.
    pause
    exit /b 1
)
if not exist "%FRONTEND_NODE_MODULES%" (
    echo [INFO] node_modules was not found. Running npm install...
    pushd "%FRONTEND_DIR%"
    if errorlevel 1 (
        color 0C
        echo [ERROR] Could not enter the frontend directory.
        pause
        exit /b 1
    )
    npm install
    if errorlevel 1 (
        color 0C
        echo [ERROR] Frontend dependency installation failed.
        popd
        pause
        exit /b 1
    )
    popd
    echo [OK] Frontend dependencies are installed.
) else (
    echo [OK] Frontend dependencies already exist.
)

rem ------------------------------------------------------------
rem Step 6: Verify Ollama models and warn if missing.
rem ------------------------------------------------------------
echo [INFO] Checking required Ollama models...
set "MODEL_QWEN_PRESENT=No"
set "MODEL_EMBED_PRESENT=No"
for /f "usebackq delims=" %%M in (`ollama list`) do (
    echo %%M | findstr /i /c:"%OLLAMA_MODEL_QWEN%" >nul && set "MODEL_QWEN_PRESENT=Yes"
    echo %%M | findstr /i /c:"%OLLAMA_MODEL_EMBED%" >nul && set "MODEL_EMBED_PRESENT=Yes"
)
if /i not "%MODEL_QWEN_PRESENT%"=="Yes" (
    color 0E
    echo [WARN] Missing Ollama model: %OLLAMA_MODEL_QWEN%
    echo [WARN] Download it manually with: ollama pull %OLLAMA_MODEL_QWEN%
)
if /i not "%MODEL_EMBED_PRESENT%"=="Yes" (
    color 0E
    echo [WARN] Missing Ollama model: %OLLAMA_MODEL_EMBED%
    echo [WARN] Download it manually with: ollama pull %OLLAMA_MODEL_EMBED%
)
if /i "%MODEL_QWEN_PRESENT%"=="Yes" if /i "%MODEL_EMBED_PRESENT%"=="Yes" (
    echo [OK] Required Ollama models are available.
) else (
    echo [WARN] One or more required Ollama models are missing.
)

rem ------------------------------------------------------------
rem Step 7: Start Ollama if it is not already running.
rem ------------------------------------------------------------
echo [INFO] Checking whether the Ollama service is running...
set "OLLAMA_RUNNING=No"
tasklist /FI "IMAGENAME eq ollama.exe" 2>nul | find /I "ollama.exe" >nul && set "OLLAMA_RUNNING=Yes"
if /i "%OLLAMA_RUNNING%"=="Yes" (
    echo [OK] Ollama is already running.
    set "OLLAMA_READY=Yes"
) else (
    echo [INFO] Starting Ollama in a new Command Prompt window...
    pushd "%PROJECT_ROOT%"
    start "Ollama" cmd /k "ollama serve"
    popd
    timeout /t 3 /nobreak >nul
    set "OLLAMA_READY=Yes"
)

rem ------------------------------------------------------------
rem Step 7.5: Run bulk dataset ingestion to process any new PDFs.
rem ------------------------------------------------------------
echo [INFO] Running bulk dataset ingestion...
"%BACKEND_VENV%\Scripts\python.exe" "%PROJECT_ROOT%scripts\ingest_dataset.py"

rem ------------------------------------------------------------
rem Step 8: Start the backend in a new Command Prompt window.
rem ------------------------------------------------------------
echo [INFO] Starting FastAPI backend in a new Command Prompt window...
pushd "%BACKEND_DIR%"
start "Backend" cmd /k "call .venv\Scripts\activate.bat && set PYTHONPATH=.&& python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
popd
set "BACKEND_STARTED=Yes"

rem ------------------------------------------------------------
rem Step 9: Start the frontend in another Command Prompt window.
rem ------------------------------------------------------------
echo [INFO] Starting React frontend in a new Command Prompt window...
pushd "%FRONTEND_DIR%"
start "Frontend" cmd /k "npm run dev"
popd
set "FRONTEND_STARTED=Yes"

rem ------------------------------------------------------------
rem Step 10: Wait a few seconds before opening the browser.
rem ------------------------------------------------------------
echo [INFO] Waiting for services to initialize...
timeout /t 5 /nobreak >nul

rem ------------------------------------------------------------
rem Step 11: Open Frontend and Swagger UI automatically.
rem ------------------------------------------------------------
echo [INFO] Opening React Frontend...
start "" "%FRONTEND_URL%"
echo [INFO] Opening Swagger UI...
start "" "%SWAGGER_URL%"
set "SWAGGER_OPENED=Yes"

rem ------------------------------------------------------------
rem Step 12: Print a concise startup summary.
rem ------------------------------------------------------------
color 0A
echo.
echo ============================================================
echo   Startup Summary
echo ============================================================
echo   ^✓ Backend Started      : %BACKEND_STARTED%
echo   ^✓ Frontend Started     : %FRONTEND_STARTED%
echo   ^✓ Ollama Ready         : %OLLAMA_READY%
echo   ^✓ Swagger URL          : %SWAGGER_URL%
echo   ^✓ Frontend URL         : %FRONTEND_URL%
echo ============================================================
echo.
echo [INFO] If a window shows an error, leave it open and review the message.
echo [INFO] Close the launcher only after you are done using the project.
endlocal
exit /b 0
