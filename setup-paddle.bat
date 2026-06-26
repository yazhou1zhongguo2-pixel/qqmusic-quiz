@echo off
chcp 65001 >nul
title QQ音乐猜歌 — PaddleOCR 环境安装

echo ╔════════════════════════════════════════════════╗
echo ║   QQ音乐「鸣潮猜歌」· 环境安装（PaddleOCR）   ║
echo ╠════════════════════════════════════════════════╣
echo ║  正在为您配置运行环境，请稍候...              ║
echo ╚════════════════════════════════════════════════╝
echo.

:: ─── 检查 Python ───
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ 未检测到 Python！
    echo.
    echo 请先安装 Python 3.11：
    echo   1. 访问 https://www.python.org/downloads/release/python-3119/
    echo   2. 下载 Windows installer (64-bit)
    echo   3. 安装时勾选「Add Python to PATH」
    echo.
    pause
    exit /b 1
)

:: ─── 显示 Python 版本 ───
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set pyver=%%i
echo ✅ 检测到 Python %pyver%
echo.

:: ─── 创建虚拟环境 ───
if exist venv-paddle\ (
    echo 📁 检测到已有虚拟环境，跳过创建
) else (
    echo 📦 创建虚拟环境...
    python -m venv venv-paddle
    if %errorlevel% neq 0 (
        echo ❌ 虚拟环境创建失败
        pause
        exit /b 1
    )
    echo ✅ 虚拟环境已创建
)
echo.

:: ─── 激活虚拟环境 ───
call venv-paddle\Scripts\activate.bat

:: ─── 升级 pip ───
echo ⬆️  升级 pip...
python -m pip install --upgrade pip -q
echo ✅ pip 已升级
echo.

:: ─── 安装 PaddlePaddle（2.6.1 稳定版）───
echo 📥 安装 PaddlePaddle（约 2~5 分钟，请耐心等待）...
pip install paddlepaddle==2.6.1 -f https://www.paddlepaddle.org.cn/whl/windows/mkl/avx/stable.html
if %errorlevel% neq 0 (
    echo ⚠️ PaddlePaddle 安装失败，请检查网络后重试
    pause
    exit /b 1
)
echo ✅ PaddlePaddle 安装完成
echo.

:: ─── 安装 PaddleOCR ───
echo 📥 安装 PaddleOCR（约 2~5 分钟）...
pip install "paddleocr>=2.7.0" -i https://pypi.tuna.tsinghua.edu.cn/simple
if %errorlevel% neq 0 (
    echo ⚠️ PaddleOCR 安装失败
    pause
    exit /b 1
)
echo ✅ PaddleOCR 安装完成
echo.

:: ─── 验证安装 ───
echo 🔍 验证安装...
python -c "import paddle; print('✅ PaddlePaddle', paddle.__version__)"
python -c "from paddleocr import PaddleOCR; print('✅ PaddleOCR', PaddleOCR.__module__)"
echo.

echo ╔════════════════════════════════════════════════╗
echo ║              🎉 安装完成！                      ║
echo ╠════════════════════════════════════════════════╣
echo ║  接下来：                                      ║
echo ║  1. 解压 ADB 到 C:\platform-tools\             ║
echo ║  2. 修改 config.py 中的 ADB_PATH               ║
echo ║  3. 手机开启 USB 调试并连接电脑                ║
echo ║  4. 双击 run-paddle.bat 启动                   ║
echo ╚════════════════════════════════════════════════╝
echo.
pause
