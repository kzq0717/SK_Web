@echo off
chcp 65001 >nul
call "%~dp0stop-web.bat"
timeout /t 2 /nobreak >nul
call "%~dp0start-web.bat"
