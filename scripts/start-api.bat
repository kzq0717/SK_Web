@echo off
chcp 65001 >nul
setlocal
call "%~dp0lib-common.bat"

echo [SK] 启动后端 API (port %API_PORT%)...
if not exist "%API_DIR%" (
  echo [错误] 未找到目录: %API_DIR%
  exit /b 1
)

REM Prefer venv python
set "PY=%API_DIR%\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

if not exist "%API_DIR%\.env" (
  if exist "%API_DIR%\.env.example" (
    echo [SK] 复制 .env.example -^> .env
    copy /Y "%API_DIR%\.env.example" "%API_DIR%\.env" >nul
  )
)

cd /d "%API_DIR%"
start "SK-API" cmd /k "cd /d "%API_DIR%" && "%PY%" -m uvicorn app.main:app --reload --host 0.0.0.0 --port %API_PORT%"
echo [SK] 后端已在新窗口启动: http://127.0.0.1:%API_PORT%
echo [SK] API 文档: http://127.0.0.1:%API_PORT%/docs
endlocal
