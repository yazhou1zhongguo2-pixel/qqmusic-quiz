"""
QQ音乐「鸣潮猜歌」实时答题辅助 — 系统配置
=========================================

📌 首次使用前请修改 ADB_PATH 为你的 adb.exe 实际位置
"""

import os

# ─── 路径配置 ─────────────────────────────────────────────────
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATABASE_PATH = os.path.join(PROJECT_DIR, "database.json")

# ⚠️ 重要：请修改为你的 adb.exe 实际路径
# 默认路径仅作示例，不正确会导致程序无法连接手机
ADB_PATH = r"C:\platform-tools\adb.exe"
# 常见安装位置参考：
#   - C:\platform-tools\adb.exe
#   - C:\Users\你的用户名\AppData\Local\Android\platform-tools\adb.exe

# ─── OCR 引擎配置 ─────────────────────────────────────────────
# 可选: "easyocr" 或 "paddle"
#   easyocr — 兼容性好，无需额外安装 Python，~1.4s
#   paddle  — 需 Python 3.11 虚拟环境，~0.25s
OCR_ENGINE = "paddle"

# ─── OCR 识别参数 ──────────────────────────────────────────────
OCR_LANGUAGES = ["ch_sim", "en"]
OCR_MIN_CONFIDENCE = 0.25
OCR_TEXT_MIN_LENGTH = 1
OCR_SCALE_WIDTH = 800

OPTION_CROP_TOP = 0.38
OPTION_CROP_BOTTOM = 0.88

MERGE_VERTICAL_GAP = 50
MERGE_HORIZONTAL_GAP = 250

# ─── 匹配配置 ─────────────────────────────────────────────────
EXACT_MATCH_REQUIRED = 4
FUZZY_MATCH_THRESHOLD = 0.50
MIN_OPTIONS_FOR_MATCH = 3
FUZZY_POSITION_OVERLAP = 0.40

# ─── 截图配置 ─────────────────────────────────────────────────
SCREENSHOT_TIMEOUT = 10
MIN_INTERVAL = 3

# ─── 排除词表 ─────────────────────────────────────────────────
EXCLUDE_WORDS = {
    "鸣潮猜歌", "猜歌",
    "TO", "THE", "NEW", "WORLD",
    "致", "予新世界",
    "END", "NICE", "AWESOME", "AWESGI", "GREAT",
    "PERFECT", "COOL", "AMAZING", "GOOD", "NICE!",
    "我愿意献出一切", "toriskit", "ain't scared",
    "R1S2", "控方", "既然无法阻挡这股冲劲",
    "要做就做到最好",
    "ANE",
    "请猜出这首歌的名字", "请猜出这首歌",
    "判断以下歌曲是什么", "判断以下歌曲与哪位角色有关",
    "听歌曲", "看提示",
    "听歌名猜歌", "听歌曲猜歌名",
    "答题", "下一题", "提交",
    "歌曲名", "歌手名", "角色名",
    "耗时", "用时",
    "除错锦囊", "换题骰子", "换题骰",
    "加时电池", "加时电",
    "道具", "背包",
    "历史最佳", "999+", "本次用时",
    "最佳记录", "正确率", "得分",
}

def get_exclude_set():
    s = set(EXCLUDE_WORDS)
    for i in range(1, 31):
        s.add(f"{i}/30")
    return s

# ─── 自动点击配置 ────────────────────────────────────────────────
CLICK_ENABLED = True
CLICK_DELAY = 0.0
