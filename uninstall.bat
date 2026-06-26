@echo off
chcp 65001 >nul
title QQ音乐猜歌 — 卸载

echo ╔════════════════════════════════════════════════╗
echo ║      QQ音乐「鸣潮猜歌」· 卸载                  ║
echo ╠════════════════════════════════════════════════╣
echo ║  将删除虚拟环境和本程序的所有依赖包            ║
echo ╚════════════════════════════════════════════════╝
echo.

set /p confirm="确定要卸载吗？(y/n): "
if /i not "%confirm%"=="y" (
    echo 已取消
    pause
    exit /b
)

echo.

:: ─── 删除 PaddleOCR 虚拟环境 ───
if exist venv-paddle\ (
    echo 🗑️  删除 PaddleOCR 虚拟环境...
    rmdir /s /q venv-paddle
    echo ✅ 已删除
) else (
    echo ℹ️  PaddleOCR 虚拟环境不存在，跳过
)

:: ─── 删除 EasyOCR 虚拟环境 ───
if exist venv-easyocr\ (
    echo 🗑️  删除 EasyOCR 虚拟环境...
    rmdir /s /q venv-easyocr
    echo ✅ 已删除
) else (
    echo ℹ️  EasyOCR 虚拟环境不存在，跳过
)

:: ─── 删除 __pycache__ ───
if exist realtime\__pycache__\ (
    rmdir /s /q realtime\__pycache__
)

echo.
echo ✅ 本项目的所有依赖已清除。
echo.
echo ℹ️  如需彻底删除 Python 3.11 本身：
echo    控制面板 → 程序和功能 → Python 3.11.9 → 卸载
echo.
echo ℹ️  如需删除整个项目文件夹：
echo    在资源管理器中删除本文件夹即可
echo.
pause
