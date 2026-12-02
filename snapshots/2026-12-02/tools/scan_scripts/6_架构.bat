@echo off
chcp 65001 >nul
cd /d "%~dp0..\.."
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=.runtime\python311_full\python.exe"
if not exist "%PY%" set "PY=python"
echo.
echo [Group] architecture  -  import-linter / pycycle / pydeps / importtime
echo.
"%PY%" tools\code_quality_scan.py --groups architecture
echo.
echo Report: code_fix_report\code_quality_report.md
pause
