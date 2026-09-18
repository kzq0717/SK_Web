@echo off
chcp 65001 >nul
call "%~dp0stop-api.bat"
timeout /t 2 /nobreak >nul
call "%~dp0start-api.bat"
