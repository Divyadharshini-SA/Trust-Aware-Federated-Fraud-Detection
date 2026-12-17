@echo off
TITLE Trust-FL Launcher

set PYTHONNOUSERSITE=1

echo.
echo =====================================
echo   Trust-FL: Federated Fraud Detection
echo =====================================
echo.

:: Launch the backend
echo [1/2] Starting FastAPI backend on http://localhost:8000 ...
start "Trust-FL Backend" cmd /k ".venv\Scripts\python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload"

:: Wait a moment for backend to start
timeout /t 3 /nobreak >nul

:: Launch the frontend dev server
echo [2/2] Starting Vite frontend on http://localhost:3000 ...
start "Trust-FL Frontend" cmd /k "cd frontend && npm run dev"

echo.
echo Both servers started in separate windows.
echo   Backend:  http://localhost:8000
echo   Frontend: http://localhost:3000
echo   API Docs: http://localhost:8000/docs
echo.
echo Press any key to exit this launcher...
pause >nul
