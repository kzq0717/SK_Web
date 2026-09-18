@echo off
chcp 65001 >nul
setlocal
call "%~dp0lib-common.bat"

echo [SK] 停止后端 (port %API_PORT%)...
REM Kill process listening on API port
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%API_PORT% " ^| findstr "LISTENING"') do (
  echo [SK] 结束 PID %%a
  taskkill /F /PID %%a >nul 2>&1
)
REM Also close dedicated window if still open
taskkill /FI "WINDOWTITLE eq SK-API*" /F >nul 2>&1
echo [SK] 后端已停止
endlocal
