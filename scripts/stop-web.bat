@echo off
chcp 65001 >nul
setlocal
call "%~dp0lib-common.bat"

echo [SK] 停止前端 (port %WEB_PORT%)...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%WEB_PORT% " ^| findstr "LISTENING"') do (
  echo [SK] 结束 PID %%a
  taskkill /F /PID %%a >nul 2>&1
)
taskkill /FI "WINDOWTITLE eq SK-WEB*" /F >nul 2>&1
echo [SK] 前端已停止
endlocal
