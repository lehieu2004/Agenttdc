@echo off
rem Agent Du lieu thi truong: thu thap lan cuoi roi soan ban tin tuan, gui vao Approval Engine (ADR-0010).
rem Windows Task Scheduler goi tep nay 17:00 thu Sau. Nhat ky: backend\logs\market-bulletin.log.
setlocal
cd /d "%~dp0.."
if not exist logs mkdir logs
set PYTHONIOENCODING=utf-8
echo ===== %date% %time% >> logs\market-bulletin.log
.venv\Scripts\python.exe -m app.cli market-collect >> logs\market-bulletin.log 2>&1
.venv\Scripts\python.exe -m app.cli market-bulletin >> logs\market-bulletin.log 2>&1
exit /b %errorlevel%
