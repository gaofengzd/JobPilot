@echo off
setlocal
cd /d "%~dp0"
where uv >nul 2>nul
if errorlevel 1 (echo Install uv first: https://docs.astral.sh/uv/ & exit /b 1)
where npm >nul 2>nul
if errorlevel 1 (echo Install Node.js LTS first. & exit /b 1)
if not exist .env (copy .env.example .env >nul & echo No .env found: local history and export mode only. Set LLM_API_KEY for model analysis.)
call uv sync --locked
if errorlevel 1 exit /b 1
pushd frontend
call npm ci
if errorlevel 1 (popd & exit /b 1)
call npm run build
if errorlevel 1 (popd & exit /b 1)
popd
if not defined JOBPILOT_PORT set JOBPILOT_PORT=8000
if /i "%1"=="--full" (
  call uv run --locked python -m scripts.doctor --port %JOBPILOT_PORT%
) else (
  call uv run --locked python -m scripts.doctor --local --port %JOBPILOT_PORT%
)
if errorlevel 1 exit /b 1
echo Open http://127.0.0.1:%JOBPILOT_PORT% - press Ctrl+C to stop.
call uv run --locked uvicorn app.api.main:app --host 127.0.0.1 --port %JOBPILOT_PORT%
