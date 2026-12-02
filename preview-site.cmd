@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 goto fallback
py -3 -B scripts\build_site.py --serve --open-browser
goto finish
:fallback
where python >nul 2>&1
if errorlevel 1 (
  echo Python 3.10+ is required. Install Python and enable PATH.
  pause
  exit /b 1
)
python -B scripts\build_site.py --serve --open-browser
:finish
if errorlevel 1 (
  echo Preview failed. Check Python version, port and build output.
  pause
  exit /b 1
)
exit /b 0
