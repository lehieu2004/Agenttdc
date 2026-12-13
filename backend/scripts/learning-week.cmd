@echo off
rem Agent Hoc hoi (Agent E): ban chay hang tuan, 21:00 Chu nhat (ADR-0014).
rem Windows Task Scheduler goi tep nay. Nhat ky: backend\logs\learning-week.log.
setlocal
cd /d "%~dp0.."
if not exist logs mkdir logs
set PYTHONIOENCODING=utf-8
echo ===== %date% %time% >> logs\learning-week.log
.venv\Scripts\python.exe -m app.cli learning-run >> logs\learning-week.log 2>&1
exit /b %errorlevel%
