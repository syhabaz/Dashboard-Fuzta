@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Virtual environment .venv belum ada.
  echo Buat dengan: py -m venv .venv
  echo Lalu install: .venv\Scripts\python -m pip install -r requirements-all.txt
  pause
  exit /b 1
)
set PYTHONPATH=%CD%\PR
".venv\Scripts\python.exe" -m streamlit run "PR\dashboard\app.py"
pause
