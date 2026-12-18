@echo off
chcp 65001 >nul
cd /d "%~dp0..\.."
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=.runtime\python311_full\python.exe"
if not exist "%PY%" set "PY=python"
echo.
echo [Group] static  -  ruff / vulture / radon / xenon / complexipy / tryceratops / refurb / deadcode / pylint / vermin / lizard / pygount / eradicate / cohesion / wemake
echo.
"%PY%" tools\code_quality_scan.py --groups static
echo.
echo Report: code_fix_report\code_quality_report.md
pause
