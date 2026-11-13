@echo off
rem One-click launcher for Windows: installs dependencies, then starts backend and frontend.
setlocal
cd /d "%~dp0"

echo [1/4] Python environment
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate
pip install -r requirements.txt

echo [2/4] C++ risk engine (optional: a Python fallback is used if the build fails)
pushd cpp_core
python setup.py build_ext --inplace
popd

echo [3/4] Frontend dependencies
pushd frontend_ui
if not exist node_modules ( call npm install )
popd

echo [4/4] Starting services
start "Backend" cmd /k "cd /d %~dp0 && call .venv\Scripts\activate && uvicorn python_backend.api:app --port 8000"
start "Frontend" cmd /k "cd /d %~dp0frontend_ui && npm run dev"
timeout /t 6 >nul
start http://localhost:5173
