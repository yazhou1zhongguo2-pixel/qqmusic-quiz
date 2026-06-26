@echo off
chcp 65001 >nul
title QQ音乐猜歌 — EasyOCR 环境安装

echo ╔════════════════════════════════════════════════╗
echo ║   QQ音乐「鸣潮猜歌」· 环境安装（EasyOCR）    ║
echo ╠════════════════════════════════════════════════╣
echo ║  兼容方案，无需额外 Python，适合快速体验      ║
echo ╚════════════════════════════════════════════════╝
echo.

:: ─── 检查 Python ───
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ 未检测到 Python！
    echo.
    echo 请先安装 Python 3.8 或更高版本：
    echo   1. 访问 https://www.python.org/downloads/
    echo   2. 下载最新版 Windows installer
    echo   3. 安装时勾选「Add Python to PATH」
    echo.
    pause
    exit /b 1
)

for /f "tokens=2" %%i in ('python --version 2^>^&1') do set pyver=%%i
echo ✅ 检测到 Python %pyver%
echo.

:: ─── 创建虚拟环境 ───
if exist venv-easyocr\ (
    echo 📁 检测到已有虚拟环境，跳过创建
) else (
    echo 📦 创建虚拟环境...
    python -m venv venv-easyocr
    if %errorlevel% neq 0 (
        echo ❌ 虚拟环境创建失败
        pause
        exit /b 1
    )
    echo ✅ 虚拟环境已创建
)
echo.

:: ─── 激活 ───
call venv-easyocr\Scripts\activate.bat

:: ─── 升级 pip ───
echo ⬆️  升级 pip...
python -m pip install --upgrade pip -q
echo ✅ pip 已升级
echo.

:: ─── 安装 EasyOCR ───
echo 📥 安装 EasyOCR（约 3~8 分钟，需下载模型）...
pip install easyocr pillow numpy -i https://pypi.tuna.tsinghua.edu.cn/simple
if %errorlevel% neq 0 (
    echo ⚠️ 安装失败，请检查网络后重试
    pause
    exit /b 1
)
echo ✅ EasyOCR 安装完成
echo.

echo ╔════════════════════════════════════════════════╗
echo ║              🎉 安装完成！                      ║
echo ╠════════════════════════════════════════════════╣
echo ║  接下来：                                      ║
echo ║  1. 解压 ADB 到 C:\platform-tools\             ║
echo ║  2. 修改 config.py 中的 ADB_PATH               ║
echo ║  3. 手机开启 USB 调试并连接电脑                ║
echo ║  4. 修改 config.py 中 OCR_ENGINE = "easyocr"  ║
echo ║  5. 双击 run-paddle.bat 启动                   ║
echo ╚════════════════════════════════════════════════╝
echo.
pause
