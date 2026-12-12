@echo off
rem Agent Du lieu thi truong: thu thap so lieu (ADR-0010). Windows Task Scheduler goi tep nay.
rem Nhat ky: backend\logs\market-collect.log (khong dua len git).
setlocal
cd /d "%~dp0.."
if not exist logs mkdir logs
set PYTHONIOENCODING=utf-8
echo ===== %date% %time% >> logs\market-collect.log
.venv\Scripts\python.exe -m app.cli market-collect >> logs\market-collect.log 2>&1
exit /b %errorlevel%
