@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "MPLBACKEND=Agg"
set "PYTHONPATH=%~dp0.local_packages;%~dp0..\..\work\python_packages"
set "BPDB_PYTHON=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%BPDB_PYTHON%" goto found
where py >nul 2>&1
if not errorlevel 1 (
  py -3 -m venv .venv
  if errorlevel 1 goto failed
  set "BPDB_PYTHON=%~dp0.venv\Scripts\python.exe"
  goto found
)
where python >nul 2>&1
if errorlevel 1 goto no_python
python -m venv .venv
if errorlevel 1 goto failed
set "BPDB_PYTHON=%~dp0.venv\Scripts\python.exe"
:found
"%BPDB_PYTHON%" -c "import pandas,numpy,openpyxl,pdfplumber,matplotlib" >nul 2>&1
if errorlevel 1 (
  "%BPDB_PYTHON%" -m pip install --target "%~dp0.local_packages" -r requirements.txt
  if errorlevel 1 goto failed
  set "PYTHONPATH=%~dp0.local_packages;%PYTHONPATH%"
)
"%BPDB_PYTHON%" -u run_bpdb.py --years 2020 2021 2022 2023 --ppb-scenario hybrid_best_available
if errorlevel 1 goto failed
echo Completed. Open the newest folder in results.
pause
exit /b 0
:no_python
echo Python is required. Install Python 3.12 or later, then run this file again.
:failed
echo Run failed. Read the error above and the logs in the newest results folder.
pause
exit /b 1
