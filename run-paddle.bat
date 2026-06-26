@echo off
chcp 65001 >nul
title QQ音乐猜歌 — PaddleOCR

cd /d "%~dp0"

:: 检查虚拟环境是否存在
if not exist venv-paddle\NUL (
    echo ❌ 未检测到虚拟环境，请先运行 setup-paddle.bat
    pause
    exit /b
)

:: 激活虚拟环境并启动
call venv-paddle\Scripts\activate.bat
python -m realtime.main
pause
