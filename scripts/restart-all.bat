@echo off
chcp 65001 >nul
echo ========================================
echo   SK Platform 一键重启
echo ========================================
call "%~dp0stop-all.bat"
timeout /t 2 /nobreak >nul
call "%~dp0start-api.bat"
timeout /t 2 /nobreak >nul
call "%~dp0start-web.bat"
echo.
echo [SK] 重启完成
echo   前端: http://127.0.0.1:5173
echo   后端: http://127.0.0.1:8000/docs
echo.
pause
