@echo off
chcp 65001 >nul
setlocal
call "%~dp0lib-common.bat"

echo ===================================================
echo   SK Platform 生产环境一键发包（源码隐藏与压缩）
echo ===================================================

REM 优先使用 api 虚拟环境中的 python
set "PY=%API_DIR%\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

"%PY%" "%~dp0package_release.py" %*

if errorlevel 1 (
    echo.
    echo [错误] 发包过程中发生异常，请检查上方日志！
) else (
    echo.
    echo [SK] 一键发包已顺利完成！
)

echo.
pause
endlocal
