@echo off
chcp 65001 >nul
echo ========================================
echo   SK Platform 一键停止
echo ========================================
call "%~dp0stop-web.bat"
call "%~dp0stop-api.bat"
echo [SK] 前后端均已停止
