@echo off
chcp 65001 >nul 2>&1
echo.
echo   ====================================
echo    手写体图片生成器 - Web 界面
echo   ====================================
echo.
echo   启动中...
echo.

python3 web_app.py 2>nul || python web_app.py

pause
