"""
自动点击模块
============

基于 OCR 边框动态计算点击坐标，无需手动校准。

原理：
  1. OCR 识别出每个选项的文字和边框坐标
  2. match_question 确定正确答案是第几个选项
  3. 从 OCR 边框获取该选项的 Y 中心坐标
  4. 将坐标从 OCR 缩放的裁切图映射回手机原始屏幕
  5. 通过 ADB `input tap` 点击
"""

import subprocess
from .config import ADB_PATH


def _map_to_original(y_ocr, crop_top, crop_bottom, scale, img_h):
    """
    将 OCR 识别出的 Y 坐标映射回原始手机屏幕坐标。

    Args:
        y_ocr: OCR 输出中的 Y 坐标（在裁切+缩放后的图片中）
        crop_top: 顶部裁切比例（如 0.38）
        crop_bottom: 底部裁切比例（如 0.82）
        scale: 缩放比例（OCR_SCALE_WIDTH / 原图宽度）
        img_h: 原图高度（像素）

    Returns:
        原始屏幕上的 Y 坐标
    """
    # OCR 图片中的 Y → 裁切后缩放前的 Y
    y_unscaled = y_ocr / scale if scale > 0 else y_ocr
    # 裁切后的 Y → 原始图片中的 Y
    y_original = y_unscaled + crop_top * img_h
    return int(y_original)


def get_option_coords(result, position_in_current, all_texts, image_size):
    """
    根据 OCR 结果和匹配位置，计算点击坐标。

    Args:
        result: match_question 返回的结果 dict
        position_in_current: 正确答案在识别选项中的位置 (0-3)
        all_texts: extract_options 返回的 all_texts（含 box 数据）
        image_size: (宽, 高) 原图尺寸

    Returns:
        (x, y) 或 None（无法确定位置时）
    """
    if position_in_current < 0 or position_in_current >= 4:
        return None

    # 从 all_texts 中找到对应位置的文字
    # all_texts 是合并去重前的列表，需要按 Y 排序后去重再取第 N 个
    seen = set()
    idx = 0
    target_text = None
    for t in all_texts:
        text = t["text"]
        if text not in seen:
            seen.add(text)
            if idx == position_in_current:
                target_text = t
                break
            idx += 1

    if target_text is None:
        return None

    # 获取选项文字的 Y 中心（使用 box 更准确）
    box = target_text.get("box")
    if box:
        y_center = (box[0][1] + box[2][1]) / 2.0
    else:
        y_center = target_text.get("y", 0)

    # 固定 X：屏幕水平中心（选项按钮通常是全宽的可点击区域）
    w, h = image_size
    x = w // 2

    # 映射回原始坐标
    from .config import OPTION_CROP_TOP, OPTION_CROP_BOTTOM, OCR_SCALE_WIDTH
    scale = OCR_SCALE_WIDTH / w if w > OCR_SCALE_WIDTH else 1.0
    y = _map_to_original(y_center, OPTION_CROP_TOP, OPTION_CROP_BOTTOM, scale, h)

    return (x, y)


def tap(x, y):
    """
    通过 ADB 模拟点击屏幕坐标 (x, y)

    Returns: bool 是否成功
    """
    try:
        result = subprocess.run(
            [ADB_PATH, "shell", "input", "tap", str(x), str(y)],
            capture_output=True, timeout=5
        )
        if result.returncode != 0:
            err = result.stderr.decode(errors="ignore").strip()
            if err:
                print(f"  ⚠️ 点击失败: {err}")
                return False
        return True
    except Exception as e:
        print(f"  ⚠️ 点击异常: {e}")
        return False


def _estimate_missing_option_coords(match_result, all_texts, image_size, all_ocr_ys=None):
    """
    当正确答案文字未被 OCR 识别到时，
    通过已检测选项的 Y 坐标估计其位置。

    all_ocr_ys: extract_options 返回的 all_ocr_ys（含低置信度/被排除的原始位置）
                用于精确定位缺失选项的 Y 坐标。

    Returns: (x, y) 或 None
    """
    entry = match_result.get("entry")
    if not entry:
        return None

    db_options = set(entry["options"])
    correct = match_result.get("correct_answer", "")

    # 收集所有检测到的文字（去重）
    seen = set()
    real_items = []
    all_unique = []
    for t in all_texts:
        if t["text"] not in seen:
            seen.add(t["text"])
            all_unique.append(t)
            if t["text"] in db_options:
                real_items.append(t)

    # 如果正确答案已在检测结果中，无需推算
    if correct in [t["text"] for t in all_unique]:
        return None

    real_items.sort(key=lambda t: t["y"])
    ys = [t["y"] for t in real_items]
    n_real = len(real_items)

    w, h = image_size
    from .config import OPTION_CROP_TOP, OPTION_CROP_BOTTOM, OCR_SCALE_WIDTH
    scale = OCR_SCALE_WIDTH / w if w > OCR_SCALE_WIDTH else 1.0

    # === 通过间距规律反推 4 个标准按钮位置 ===
    # 原理：4 个选项在屏幕上均匀分布。已知 3 个 Y 后，可以推算出 4 个标准位置，
    # 未被占据的那个就是缺失选项的位置。
    # 这种方法不依赖 all_ocr_ys 是否包含"致新世界"，完全靠几何规律。
    if n_real >= 2:
        # 基于真实选项计算间距
        gaps_real = [ys[i+1] - ys[i] for i in range(n_real - 1)]

        # 关键：用最小间距作为标准间距（大的间距说明中间缺了一项）
        std_gap = min(gaps_real)

        # 推断 4 个标准位置：找出缺失项最可能在哪个位置
        best_std = None
        best_error = float("inf")

        for offset in range(4):
            filled = [None] * 4
            idx = 0
            for pos in range(4):
                if pos != offset:
                    filled[pos] = ys[idx]
                    idx += 1

            if offset == 0:
                filled[0] = filled[1] - std_gap
            elif offset == 3:
                filled[3] = filled[2] + std_gap
            elif offset == 1:
                filled[1] = (filled[0] + filled[2]) / 2
            else:
                filled[2] = (filled[1] + filled[3]) / 2

            gaps = [filled[i+1] - filled[i] for i in range(3)]
            error = sum(abs(g - std_gap) for g in gaps)

            # 平局时用实际位置判断：
            # 第一项 Y < 150px（接近裁切区顶部）→ 选项在 (0,1,2)，缺在底部
            # 第一项 Y >= 150px → 选项在 (1,2,3)，缺在顶部
            prefer_bottom = (ys[0] < 150) if len(ys) >= 3 else True
            if error < best_error or (
                error == best_error
                and offset in (0, 3)  # 只有首尾位置会平局
                and ((prefer_bottom and offset == 3) or (not prefer_bottom and offset == 0))
            ):
                best_error = error
                best_std = filled[offset]

        estimated_y = best_std if best_std is not None else ys[-1] + std_gap
    else:
        # 只有 1 个真实选项时无法推算间距，用默认值
        estimated_y = ys[0] + 180

    x = w // 2
    y = _map_to_original(estimated_y, OPTION_CROP_TOP, OPTION_CROP_BOTTOM, scale, h)
    return (x, y)


def click_correct_answer(match_result, all_texts, image_size, all_ocr_ys=None):
    """
    自动点击正确答案。

    Args:
        match_result: match_question 返回的结果
        all_texts: extract_options 返回的 all_texts
        image_size: (宽, 高) 原图尺寸
        all_ocr_ys: 原始 OCR 位置数据（含低置信度文字），用于更精确的位置估算

    Returns: bool 是否点击成功
    """
    if not match_result.get("match"):
        return False

    pos = match_result.get("position_in_current", -1)
    coords = None

    if pos >= 0:
        coords = get_option_coords(match_result, pos, all_texts, image_size)
    else:
        coords = _estimate_missing_option_coords(match_result, all_texts, image_size, all_ocr_ys)
        if coords:
            print(f"  📐 估计第4个选项位置", flush=True)

    if coords is None:
        correct = match_result.get("correct_answer", "")
        print(f"  ⚠️ 无法确定正确答案位置，无法自动点击 ({correct})")
        return False

    x, y = coords
    label = match_result.get("label", "?")
    print(f"  🖱️ 点击 {label} ({x}, {y})", flush=True)
    return tap(x, y)
