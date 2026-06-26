"""
OCR 识别模块
============

支持双引擎：EasyOCR（兼容性好）和 PaddleOCR（速度快）。
通过 config.OCR_ENGINE 切换。

PaddleOCR 环境需要独立的 Python 3.11 虚拟环境 venv-paddle/，
日常使用：source venv-paddle/Scripts/activate → python -m realtime.main
"""

import re
import os
import numpy as np
from PIL import Image

from .config import (
    OCR_ENGINE, OCR_LANGUAGES, OCR_MIN_CONFIDENCE, OCR_TEXT_MIN_LENGTH,
    OCR_SCALE_WIDTH, OPTION_CROP_TOP, OPTION_CROP_BOTTOM,
    MERGE_VERTICAL_GAP, MERGE_HORIZONTAL_GAP, get_exclude_set
)


# ─── 全局 Reader（惰性初始化，只加载一次）────────────────────
_easyocr_reader = None
_paddleocr_reader = None


def init_reader(verbose=False):
    """初始化 OCR 引擎（首次加载约 3~30 秒，后续复用）"""
    global _easyocr_reader, _paddleocr_reader

    if OCR_ENGINE == "easyocr":
        if _easyocr_reader is None:
            print("  📖 加载 EasyOCR 模型（首次约 30 秒）...", flush=True)
            import easyocr
            _easyocr_reader = easyocr.Reader(OCR_LANGUAGES, gpu=False, verbose=verbose)
            print("  ✅ EasyOCR 就绪", flush=True)
        return _easyocr_reader

    elif OCR_ENGINE == "paddle":
        if _paddleocr_reader is None:
            print("  📖 加载 PaddleOCR 模型（首次约 3~8 秒）...", flush=True)
            # PaddlePaddle 2.6.1 需要禁用 MKLDNN 避免 oneDNN 执行器 bug
            if "FLAGS_use_mkldnn" not in os.environ:
                os.environ["FLAGS_use_mkldnn"] = "false"
            from paddleocr import PaddleOCR as _PaddleOCR
            _paddleocr_reader = _PaddleOCR(
                use_angle_cls=True, lang='ch',
                use_gpu=False, show_log=False
            )
            print("  ✅ PaddleOCR 就绪", flush=True)
        return _paddleocr_reader

    else:
        raise ValueError(f"未知的 OCR_ENGINE: {OCR_ENGINE}，可选 easyocr / paddle")


def _normalize_raw(raw):
    """
    将不同引擎的输出转为统一格式: [(box, text, conf), ...]

    EasyOCR:   raw = [(box, text, conf), ...]
    PaddleOCR: raw = [[box, (text, conf)], ...]  or [[None]]
    """
    if not raw:
        return []
    if not raw[0]:
        return []

    # PaddleOCR: raw = [[box, (text, conf)], [box, (text, conf)], ...]
    # 注意 raw[0] 就是第一个 item，不是 None
    first = raw[0]
    if isinstance(first, list) and len(first) == 2:
        # iterating raw gives [[box,(t,c)], [box,(t,c)], ...]
        try:
            _b, (_t, _c) = first
            if isinstance(_c, (int, float)):
                return [(b, t, c) for b, (t, c) in raw]
        except (ValueError, TypeError):
            pass

    # EasyOCR: raw = [(box, text, conf), ...]
    if isinstance(first, tuple) and len(first) == 3:
        return raw

    # PaddleOCR nested: raw = [[item1, item2, ...]] (outer list wrapper)
    if isinstance(first, list) and first and isinstance(first[0], list) and len(first[0]) == 2:
        items = raw[0]
        try:
            _b, (_t, _c) = items[0]
            if isinstance(_c, (int, float)):
                return [(b, t, c) for b, (t, c) in items]
        except (ValueError, TypeError):
            pass

    return []


def _is_excluded(text, exclude_set):
    """判断文字是否属于应排除的非选项内容"""
    text = text.strip()
    if re.match(r"^\d+$", text):
        return True
    # 单个 "Q" 是 OCR 误识别（"致"开头文字的常见错版），精确排除
    if text == "Q":
        return True
    if text in exclude_set:
        return True
    for kw in exclude_set:
        if kw in text or text in kw:
            return True
    return False


def extract_options(image):
    """
    对截图做 OCR，提取 4 个选项文字。

    加速策略：
      1. 裁切只保留4个选项行区域（去掉标题+底部按钮）
      2. 缩放到 800 宽分辨率
      3. 水平 + 垂直碎片合并

    Args:
        image: PIL.Image — 原始截图

    Returns:
        dict: {
            "options": [str, str, str, str],  # 识别的选项
            "all_texts": [...],                # OCR 全量结果（调试用）
            "success": bool,
            "message": str
        }
    """
    reader = init_reader()
    exclude_set = get_exclude_set()
    arr = np.array(image)
    h, w, _ = arr.shape

    # ── 1. 裁切选项区 ──
    crop_top = int(h * OPTION_CROP_TOP)
    crop_bottom = int(h * OPTION_CROP_BOTTOM)
    cropped = image.crop((0, crop_top, w, crop_bottom))

    # ── 2. 缩放 ──
    scale = OCR_SCALE_WIDTH / w if w > OCR_SCALE_WIDTH else 1.0
    nw = int(w * scale)
    ocr_img = cropped.resize((nw, int((crop_bottom - crop_top) * scale)), Image.LANCZOS)
    ocr_arr = np.array(ocr_img)

    # ── 3. OCR 推理 ──
    if OCR_ENGINE == "easyocr":
        raw = reader.readtext(ocr_arr, paragraph=False)
    else:
        raw = reader.ocr(ocr_arr, cls=True)

    raw_normalized = _normalize_raw(raw)

    # ── 4a. 收集所有原始 OCR 位置（供 auto_click 估算用，不过滤置信度/排除词）──
    all_ocr_ys = []
    for box, text, conf in raw_normalized:
        cy = (box[0][1] + box[2][1]) / 2.0
        all_ocr_ys.append({"text": text.strip(), "y": cy, "conf": round(conf, 3)})
    all_ocr_ys.sort(key=lambda t: t["y"])

    # ── 4b. 过滤文字 ──
    texts = []
    for box, text, conf in raw_normalized:
        text = text.strip()
        if len(text) >= OCR_TEXT_MIN_LENGTH and conf >= OCR_MIN_CONFIDENCE:
            if _is_excluded(text, exclude_set):
                continue
            cy = (box[0][1] + box[2][1]) / 2.0
            cx = (box[0][0] + box[2][0]) / 2.0
            box_int = [[int(v) for v in p] for p in box]
            texts.append({
                "text": text,
                "conf": round(conf, 3),
                "y": cy,
                "x": cx,
                "box": box_int,
                "width": box_int[1][0] - box_int[0][0],
            })

    if not texts:
        return {"options": [], "all_texts": [], "success": False,
                "message": "OCR 未识别到任何文字"}

    # ── 5. 水平合并（同一行被切碎的长选项）──
    texts.sort(key=lambda t: (t["y"], t["x"]))
    h_merged = []
    for t in texts:
        if not h_merged:
            h_merged.append(t)
            continue
        last = h_merged[-1]
        last_w = last.get("width", 0) or 0
        if abs(t["y"] - last["y"]) < 40 and (t["x"] - last["x"] - last_w) < MERGE_HORIZONTAL_GAP:
            last["text"] += t["text"]
            last["conf"] = max(last["conf"], t["conf"])
            last["x"] = (last["x"] + t["x"]) / 2
            last["width"] = last_w + t["width"]
            last["box"][1][0] = max(last["box"][1][0], t["box"][1][0])
            last["box"][2][0] = max(last["box"][2][0], t["box"][2][0])
        else:
            h_merged.append(t)

    # ── 6. 垂直合并（两行显示的选项：中文+英文分两行）──
    h_merged.sort(key=lambda t: (t["y"], t["x"]))
    v_merged = []
    for t in h_merged:
        if not v_merged:
            v_merged.append(t)
            continue
        last = v_merged[-1]
        if abs(t["y"] - last["y"]) < MERGE_VERTICAL_GAP:
            last_right = last["box"][1][0] if last.get("box") else last["x"] + last.get("width", 50)
            this_left = t["box"][0][0] if t.get("box") else t["x"]
            if last_right >= this_left - 20:
                last["text"] += " " + t["text"]
                last["conf"] = max(last["conf"], t["conf"])
                last["y"] = (last["y"] + t["y"]) / 2
                continue
        v_merged.append(t)

    # ── 7. 去重 + 排除视频字幕干扰 ──
    v_merged.sort(key=lambda t: (t["y"], t["x"]))
    seen = set()
    unique_items = []
    for t in v_merged:
        if t["text"] not in seen:
            seen.add(t["text"])
            unique_items.append(t)

    # 检查第一项是否为视频字幕干扰（Y间距异常大）。
    # 带视频播放器的题，歌词字幕会出现在选项区上方，与第一个真实选项间距 > 2x 标准间距。
    if len(unique_items) >= 4:
        gaps = [unique_items[i+1]["y"] - unique_items[i]["y"]
                for i in range(min(5, len(unique_items) - 1))]
        if len(gaps) >= 2 and gaps[0] > 0:
            avg_normal = sum(gaps[1:]) / len(gaps[1:])
            if avg_normal > 0 and gaps[0] > avg_normal * 2.0:
                unique_items.pop(0)  # 第一项是字幕，排除

    options = [t["text"] for t in unique_items[:4]]

    return {
        "options": options,
        "all_texts": v_merged,
        "all_ocr_ys": all_ocr_ys,          # 所有原始 OCR 位置（含低置信度），供 Y 估算用
        "success": len(options) > 0,
        "message": f"识别到 {len(options)} 个选项",
    }


def debug_ocr(image):
    """
    OCR 调试模式：返回详细的 OCR 结果，包括每个文字的位置。
    """
    reader = init_reader()
    exclude_set = get_exclude_set()

    arr = np.array(image)
    h, w, _ = arr.shape

    scale = OCR_SCALE_WIDTH / w if w > OCR_SCALE_WIDTH else 1.0
    nw, nh = int(w * scale), int(h * scale)
    ocr_img = image.resize((nw, nh), Image.LANCZOS)
    ocr_arr = np.array(ocr_img)

    if OCR_ENGINE == "easyocr":
        raw = reader.readtext(ocr_arr, paragraph=False)
    else:
        raw = reader.ocr(ocr_arr, cls=True)

    raw_normalized = _normalize_raw(raw)

    result = []
    for box, text, conf in raw_normalized:
        text = text.strip()
        cy = (box[0][1] + box[2][1]) / 2.0
        cx = (box[0][0] + box[2][0]) / 2.0
        excluded = _is_excluded(text, exclude_set) if len(text) >= OCR_TEXT_MIN_LENGTH else False
        result.append({
            "text": text,
            "conf": round(conf, 3),
            "y": round(cy, 1),
            "x": round(cx, 1),
            "excluded": excluded,
            "in_options_region": cy > nh * OPTION_CROP_TOP,
        })

    result.sort(key=lambda t: (t["y"], t["x"]))
    return {
        "image_size": (w, h),
        "scaled_size": (nw, nh),
        "option_crop_top": round(nh * OPTION_CROP_TOP, 1),
        "option_crop_bottom": round(nh * OPTION_CROP_BOTTOM, 1),
        "texts": result,
    }
