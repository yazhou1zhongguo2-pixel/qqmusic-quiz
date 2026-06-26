"""
ADB 截图模块
============

通过 ADB 连接手机截取屏幕。
复用自 `old_ways/collect_data.py` 的已验证逻辑。
"""

import subprocess
import io
import sys
from PIL import Image

from .config import ADB_PATH, SCREENSHOT_TIMEOUT


def check_adb():
    """检查 ADB 是否可用、手机是否连接。返回 (ok, msg)。"""
    try:
        # 检查 adb 可执行
        result = subprocess.run(
            [ADB_PATH, "devices"],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode != 0:
            return False, f"ADB 执行失败: {result.stderr.strip()}"

        lines = result.stdout.strip().split("\n")
        # 查找设备行（不含 "List of devices attached" 和空行）
        devices = [l for l in lines if l.strip() and "device" in l and "attached" not in l]

        if not devices:
            return False, "未检测到手机设备。请：\n  1. 用 USB 连接手机\n  2. 开启 USB 调试\n  3. 允许此电脑的调试授权"

        for d in devices:
            if "device" in d and "unauthorized" in d:
                return False, f"手机 {d.split()[0]} 未授权！请在手机上点击「允许 USB 调试」"

        return True, f"已检测到设备: {devices[0]}"

    except FileNotFoundError:
        return False, f"未找到 ADB: {ADB_PATH}\n请检查 config.py 中的 ADB_PATH 配置"
    except Exception as e:
        return False, f"ADB 检查异常: {e}"


def take_screenshot():
    """
    通过 ADB 截取手机屏幕。

    Returns:
        PIL.Image: 手机屏幕截图

    Raises:
        RuntimeError: ADB 截图失败
        FileNotFoundError: ADB 未找到
    """
    result = subprocess.run(
        [ADB_PATH, "exec-out", "screencap", "-p"],
        capture_output=True, timeout=SCREENSHOT_TIMEOUT
    )
    if result.returncode != 0:
        err = result.stderr.decode(errors="ignore").strip()
        raise RuntimeError(f"ADB 截图失败: {err}")

    if not result.stdout:
        raise RuntimeError("ADB 截图返回空数据")

    try:
        return Image.open(io.BytesIO(result.stdout))
    except Exception as e:
        raise RuntimeError(f"截图数据解析失败: {e}")


if __name__ == "__main__":
    """独立测试：检查 ADB 并截取一张测试截图"""
    ok, msg = check_adb()
    print(msg)
    if ok:
        print("正在截图...")
        img = take_screenshot()
        test_path = "test_screenshot.png"
        img.save(test_path)
        print(f"截图已保存: {test_path} ({img.size})")
