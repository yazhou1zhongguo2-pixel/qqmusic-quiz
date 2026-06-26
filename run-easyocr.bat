@echo off
chcp 65001 >nul
title QQ音乐猜歌 — EasyOCR

cd /d "%~dp0"

if not exist venv-easyocr\NUL (
    echo ❌ 未检测到虚拟环境，请先运行 setup-easyocr.bat
    pause
    exit /b
)

call venv-easyocr\Scripts\activate.bat
python -m realtime.main
pause
