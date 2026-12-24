@echo off
setlocal
cd /d "%~dp0"
py -3.14 --version
if errorlevel 1 goto error
if not exist ".venv314\Scripts\python.exe" py -3.14 -m venv .venv314
if errorlevel 1 goto error
if not exist ".venv314\acdiag_v06_installed" (
  ".venv314\Scripts\python.exe" -m pip install --upgrade pip
  if errorlevel 1 goto error
  ".venv314\Scripts\python.exe" -m pip install .
  if errorlevel 1 goto error
  echo installed> ".venv314\acdiag_v06_installed"
)
set "PYTHONPATH=%CD%\src"
".venv314\Scripts\python.exe" -m acdiag
if errorlevel 1 goto error
exit /b 0
:error
echo Installation or launch failed. See README.md for Python 3.14 and dependency instructions.
pause
exit /b 1
