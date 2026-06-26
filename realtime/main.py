"""
QQ音乐「鸣潮猜歌」实时答题辅助 — 主循环
========================================

流程：空格键 → ADB 截图 → OCR 识别 4 个选项 → 匹配题库 → 输出正确答案

操作方式：
  【每道新题出现时 → 按空格键】
  Ctrl+C 退出

作者：brshzh
"""

import sys
import os
import time
import json

# 确保 realtime 包可导入
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from realtime.config import (
    PROJECT_DIR, DATABASE_PATH, MIN_INTERVAL,
    CLICK_ENABLED, CLICK_DELAY,
)
from realtime.screenshot import check_adb, take_screenshot
from realtime.ocr_engine import init_reader, extract_options
from realtime.matcher import load_database, match_question
from realtime.auto_click import click_correct_answer


# ─── 终端 UI 工具 ─────────────────────────────────────────────

CLEAR = "cls" if os.name == "nt" else "clear"


def clear_screen():
    os.system(CLEAR)


def print_header():
    print("╔═══════════════════════════════════════════════════════════╗")
    print("║         QQ音乐「鸣潮猜歌」· 实时答题辅助                 ║")
    print("║                v3.0 · PaddleOCR 引擎                     ║")
    print("╠═══════════════════════════════════════════════════════════╣")
    print("║  📌 看到新题 → 按 空格键        Ctrl+C 退出             ║")
    print("║  ⚡ 截图 → OCR → 匹配 → 自动点击   全程 ~0.8s          ║")
    print("║  📦 题库 68 题 · 反向匹配 · 视频字幕过滤               ║")
    print("║  📖 版本历程:                                           ║")
    print("║     EasyOCR原始 → 裁切加速 → PaddleOCR迁移              ║")
    print("║     模糊匹配 → 垃圾推理 → Y间距推算 → 反向匹配        ║")
    print("║     手动录题 → ADB截图 → 动态坐标自动点击              ║")
    print("╚═══════════════════════════════════════════════════════════╝")
    print()


def print_divider():
    print("─" * 54)


def print_result(result, elapsed):
    """输出匹配结果到终端"""
    print()
    print_divider()

    if not result.get("match"):
        print(f"  ❌ 未能匹配题库")
        if result.get("message"):
            print(f"  原因: {result['message']}")
        if result.get("options_recognized"):
            print(f"  OCR 识别的选项: {result['options_recognized']}")
        print_divider()
        return

    entry = result.get("entry", {})
    qid = result.get("question_id", "?")
    method = result.get("method", "?")
    score = result.get("score", 0)
    label = result.get("label", "?")
    correct_answer = result.get("correct_answer", "?")
    recognized = result.get("options_recognized", [])
    ambiguous = result.get("ambiguous", False)

    # 题号信息
    method_str = {"exact": "精确", "fuzzy": "模糊"}.get(method, method)
    print(f"  📋 匹配: 题库第 {qid} 题 ({method_str}匹配{', 重叠率 ' + str(round(score*100)) + '%' if method=='fuzzy' else ''})")

    if ambiguous:
        print(f"  ⚠️  警告：有 {len(result.get('all_matches', []))} 道题的选项完全相同！")

    print()

    # 输出 4 个选项
    for i, opt in enumerate(recognized[:4]):
        prefix = chr(65 + i)
        marker = " ← 正确答案" if i == result.get("position_in_current") else ""
        # 高亮正确答案
        line = f"    {prefix}. {opt}{marker}"
        print(line)

    print()
    print(f"  ✅ 答案: 【{label}】 {correct_answer}")
    print(f"  ⏱  耗时: {elapsed:.1f}s")

    if ambiguous:
        print()
        print(f"  ⚠️  其他匹配题目:")
        for m in result.get("all_matches", []):
            if m["question_id"] != qid:
                print(f"    第 {m['question_id']} 题 → {m['label']}. {m['correct_answer']}")

    print_divider()
    print()


def print_stats(session):
    """输出本轮答题统计"""
    total = session["total"]
    matched = session["matched"]
    print()
    print("╔══════════════════════════════════════════════╗")
    print("║           📊 本轮答题统计                     ║")
    print("╠══════════════════════════════════════════════╣")
    print(f"║  总题数:    {total:>3d}                        ║")
    print(f"║  已匹配:    {matched:>3d}                        ║")
    print(f"║  未匹配:    {total - matched:>3d}                        ║")
    if total > 0:
        print(f"║  匹配率:    {matched/total*100:>5.1f}%                      ║")
    print("╚══════════════════════════════════════════════╝")


# ─── 主循环 ───────────────────────────────────────────────────

def main():
    clear_screen()
    print_header()

    # ── 阶段 1：环境检查 ──
    print("🔧 正在检查环境...")

    # 1a. ADB 检查
    adb_ok, adb_msg = check_adb()
    if not adb_ok:
        print(f"  ❌ {adb_msg}")
        print("  请修复后重试。")
        input("\n按 Enter 退出...")
        return
    print(f"  ✅ ADB: {adb_msg}")

    # 1b. 题库检查
    try:
        database = load_database()
        print(f"  ✅ 题库: {len(database)} 道题已加载")
    except Exception as e:
        print(f"  ❌ 题库加载失败: {e}")
        input("\n按 Enter 退出...")
        return

    # 1c. OCR 初始化
    try:
        init_reader()
    except Exception as e:
        print(f"  ❌ OCR 初始化失败: {e}")
        print("  提示: 请安装 easyocr: pip install easyocr")
        input("\n按 Enter 退出...")
        return

    print()
    print("═" * 54)
    print("  🚀 一切就绪！等待操作...")
    print("    【新题出现 → 按 空格键】截图识别")
    print("    【Ctrl+C】退出")
    print("═" * 54)
    print()

    # ── 阶段 2：主循环 ──
    session = {"total": 0, "matched": 0}
    last_capture_time = 0

    try:
        import msvcrt  # Windows 非阻塞按键检测

        while True:
            # 检测按键
            if msvcrt.kbhit():
                key = msvcrt.getch()

                # 空格键触发
                if key == b' ':
                    now = time.time()

                    # 防误触
                    if now - last_capture_time < MIN_INTERVAL:
                        continue

                    session["total"] += 1
                    q_num = session["total"]
                    last_capture_time = now

                    print(f"  [{q_num}] 开始识别...", flush=True)

                    try:
                        _process_one_question(database, session, q_num)
                    except Exception as e:
                        print(f"  ❌ 发生错误: {e}")
                        import traceback
                        traceback.print_exc()
                        print(f"    ⏎ 按空格继续下一题")

            time.sleep(0.05)

    except KeyboardInterrupt:
        print("\n")
        print_stats(session)
        print()
        print("👋 已退出。")

    except ImportError:
        print("❌ 错误: msvcrt 模块仅支持 Windows。")
        print("   当前运行环境不支持非阻塞按键检测。")
        print("   请在 Windows 系统上运行此程序。")


def _process_one_question(database, session, q_num):
    """处理一次答题（截图→OCR→匹配→点击），拆分出来方便异常处理"""
    import time
    from PIL import Image
    from realtime.config import CLICK_ENABLED, CLICK_DELAY
    from realtime.screenshot import take_screenshot
    from realtime.ocr_engine import extract_options
    from realtime.matcher import match_question
    from realtime.auto_click import click_correct_answer

    # Step 1: 截图
    print("  📸 截图...", flush=True)
    t0 = time.time()
    img = take_screenshot()

    # Step 2: OCR
    print("  🔍 OCR 识别...", flush=True)
    ocr_result = extract_options(img)

    if not ocr_result["success"]:
        print(f"  ⚠️ OCR 未识别出有效选项: {ocr_result.get('message', '')}")
        return

    options = ocr_result["options"]
    print(f"  📝 识别的选项: {' | '.join(options)}")

    # Step 3: 匹配
    print("  🔎 匹配题库...", flush=True)
    match_result = match_question(options, database)

    # Step 4: 输出结果
    elapsed = time.time() - t0
    print_result(match_result, elapsed)

    if match_result.get("match"):
        session["matched"] += 1

    # Step 5: 自动点击
    if CLICK_ENABLED and match_result.get("match"):
        if CLICK_DELAY > 0:
            time.sleep(CLICK_DELAY)
        click_correct_answer(
            match_result,
            ocr_result.get("all_texts", []),
            img.size,
            ocr_result.get("all_ocr_ys", None)
        )

    # 提示下一题
    print("    ⏎ 继续 - 看到新题按空格 | Ctrl+C 退出")


def print_stats(session):
    """输出本轮答题统计"""
    total = session["total"]
    matched = session["matched"]
    print()
    print("╔══════════════════════════════════════════════╗")
    print("║           📊 本轮答题统计                     ║")
    print("╠══════════════════════════════════════════════╣")
    print(f"║  总题数:    {total:>3d}                        ║")
    print(f"║  已匹配:    {matched:>3d}                        ║")
    print(f"║  未匹配:    {total - matched:>3d}                        ║")
    if total > 0:
        print(f"║  匹配率:    {matched/total*100:>5.1f}%                      ║")
    print("╚══════════════════════════════════════════════╝")


if __name__ == "__main__":
    main()
