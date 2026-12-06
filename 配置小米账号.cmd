@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONUNBUFFERED=1"
if "%~1"=="--check" (
  "%~dp0.venv\Scripts\python.exe" -c "import xiaomi_credentials; print('XIAOMI_CONFIG_ENTRY_CHECK_OK')"
  exit /b
)
if not exist "%~dp0.venv\Scripts\python.exe" (
  echo Python environment missing. See README.md to restore it.
  pause
  exit /b 1
)
"%~dp0.venv\Scripts\python.exe" "%~dp0xiaomi_credentials.py"
echo.
pause
