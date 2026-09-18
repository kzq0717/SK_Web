@echo off
chcp 65001 >nul
setlocal
call "%~dp0lib-common.bat"

echo [SK] 启动前端 (port %WEB_PORT%)...
if not exist "%WEB_DIR%" (
  echo [错误] 未找到目录: %WEB_DIR%
  exit /b 1
)

where npm >nul 2>&1
if errorlevel 1 (
  echo [错误] 未找到 npm，请先安装 Node.js
  exit /b 1
)

if not exist "%WEB_DIR%\node_modules" (
  echo [SK] 首次运行，执行 npm install...
  cd /d "%WEB_DIR%"
  call npm install
)

cd /d "%WEB_DIR%"
start "SK-WEB" cmd /k "cd /d "%WEB_DIR%" && npm run dev -- --host 0.0.0.0 --port %WEB_PORT%"
echo [SK] 前端已在新窗口启动: http://127.0.0.1:%WEB_PORT%
endlocal
