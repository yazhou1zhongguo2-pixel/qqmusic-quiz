"""
题库匹配模块
============

将 OCR 识别出的 4 个选项文字与 database.json 题库做匹配，
反推出正确答案在当前选项排布下的位置。

匹配策略：
  1. 精确集合匹配（首选）—— 4 个选项全集合一致
  2. 模糊匹配（兜底）—— 字符重叠率 > 阈值

已知风险：
  - 题库中可能有多题拥有完全相同的 4 个选项组合
  - OCR 识别误差可能导致同一选项文字有细微差异
"""

import json
import os
import re

from .config import DATABASE_PATH, FUZZY_MATCH_THRESHOLD, MIN_OPTIONS_FOR_MATCH, FUZZY_POSITION_OVERLAP


# ─── 标点归一化 ──────────────────────────────────────────────
# OCR 常把全角标点识别为半角，需要归一化后匹配
PUNCT_TABLE = str.maketrans({
    # 半角 → 全角
    ",": "，",
    ".": "。",
    "(": "（",
    ")": "）",
    "!": "！",
    "?": "？",
    ":": "：",
    ";": "；",
    # 全角 → 全角（保持不变但确保一致性）
})


def normalize_text(text):
    """归一化文字中的标点符号，提高 OCR 匹配率"""
    text = text.strip()
    # 转半角符号为全角
    text = text.translate(PUNCT_TABLE)
    # 去除标点周围的空格: "奔流 , 因你不息" → "奔流，因你不息"
    text = re.sub(r'\s+([，。！？）])', r'\1', text)
    text = re.sub(r'([（])\s+', r'\1', text)
    # 去除特殊装饰字符（EasyOCR 常识别不出「」等）
    text = text.replace("「", "").replace("」", "")
    # 连续空格合并
    text = re.sub(r'\s+', ' ', text)
    return text


def load_database(path=None):
    """
    加载题库。

    Args:
        path: 数据库路径，默认使用 config.DATABASE_PATH

    Returns:
        list[dict]: 题库列表

    Raises:
        FileNotFoundError: 题库文件不存在
        json.JSONDecodeError: 题库格式错误
    """
    path = path or DATABASE_PATH
    if not os.path.exists(path):
        raise FileNotFoundError(f"题库文件不存在: {path}")

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("题库格式错误：应为 JSON 数组")

    for entry in data:
        if "options" not in entry or "correct_answer" not in entry:
            raise ValueError(f"题库条目缺少必要字段: {entry.get('id', '?')}")

    return data


def _calc_overlap_rate(a, b):
    """计算两个字符串的字符重叠率（已归一化标点）"""
    if not a or not b:
        return 0.0
    a_norm = normalize_text(a)
    b_norm = normalize_text(b)
    # 如果归一化后完全相同，直接满分
    if a_norm == b_norm:
        return 1.0
    set_a, set_b = set(a_norm), set(b_norm)
    intersection = set_a & set_b
    union = set_a | set_b
    return len(intersection) / len(union) if union else 0.0


def _fuzzy_match_options(recognized, db_options):
    """
    模糊匹配：对每个识别的选项，找数据库中最佳匹配项。

    Returns:
        (avg_score, mapped_options): 平均匹配分数，以及识别选项到数据库选项的映射列表
    """
    total_score = 0.0
    mapped = []
    used = [False] * len(db_options)

    # 贪心匹配：为每个识别选项找最佳未使用的数据库选项
    for recog in recognized:
        best_idx = -1
        best_score = 0.0
        for j, db_opt in enumerate(db_options):
            if used[j]:
                continue
            # 使用字符级重叠率
            score = _calc_overlap_rate(recog, db_opt)
            if score > best_score:
                best_score = score
                best_idx = j

        if best_idx >= 0 and best_score > 0:
            used[best_idx] = True
            total_score += best_score
            mapped.append(db_options[best_idx])
        else:
            mapped.append(recog)  # 保持原样

    avg = total_score / len(recognized) if recognized else 0.0
    return avg, mapped


def _build_match_result(entry, recognized_options):
    """
    基于匹配到的条目和当前识别选项，构建结果。

    Args:
        entry: database.json 中的条目
        recognized_options: OCR 识别出的选项列表（按屏幕 Y 排序）

    Returns:
        dict: 匹配结果
    """
    correct_answer = entry["correct_answer"]

    # 在识别出的选项中找正确答案
    position = -1
    for i, opt in enumerate(recognized_options):
        if opt == correct_answer:
            position = i
            break

    # 如果没找到精确匹配，尝试模糊匹配（需要达到最低重叠率）
    if position < 0:
        best_overlap = 0.0
        best_pos = -1
        for i, opt in enumerate(recognized_options):
            overlap = _calc_overlap_rate(opt, correct_answer)
            if overlap > best_overlap:
                best_overlap = overlap
                best_pos = i
        if best_overlap >= FUZZY_POSITION_OVERLAP:
            position = best_pos

    # 如果仍然没找到（OCR 完全没识别到正确答案文字），
    # 检查是否因正确答案包含 OCR 难识别的特殊字符导致
    missing_options = []
    if position < 0:
        recognized_set = set(recognized_options)
        for db_opt in entry["options"]:
            if db_opt not in recognized_set:
                # 检查是否是正确答案
                if db_opt == correct_answer:
                    missing_options.append({"text": db_opt, "is_answer": True})
                else:
                    missing_options.append({"text": db_opt, "is_answer": False})

    label = chr(65 + position) if 0 <= position < 4 else "?"

    result = {
        "match": True,
        "entry": entry,
        "question_id": entry.get("id", "?"),
        "correct_answer": correct_answer,
        "correct_index_db": entry.get("correct_index", -1),
        "position_in_current": position,
        "label": label,
        "options_recognized": recognized_options,
    }

    if position < 0 and missing_options and any(m["is_answer"] for m in missing_options):
        # 正确答案文字未被识别，由 auto_click 通过 Y 间距分析估计位置
        result["position_unknown"] = True
        result["position_note"] = "正确答案文字未被OCR识别出，由自动点击模块推算位置"
        result["missing_recognized_options"] = [m for m in missing_options if m["is_answer"]]

    return result


def match_question(recognized_options, database=None):
    """
    将 OCR 识别出的选项与题库匹配。

    Args:
        recognized_options: list[str] — OCR 识别出的选项（按屏幕 Y 排序，通常 4 个）
        database: list[dict] — 题库数据（可选，不传则自动加载）

    Returns:
        dict: {
            "match": bool,
            "ambiguous": bool,
            "entry": dict | None,
            "question_id": int | str | None,
            "correct_answer": str | None,
            "position_in_current": int (-1=未找到),
            "label": str ("A"/"B"/"C"/"D" 或 "?"),
            "options_recognized": list[str],
            "method": str ("exact" | "fuzzy" | "none"),
            "score": float,
            "message": str,
            ...
        }
    """
    if database is None:
        try:
            database = load_database()
        except Exception as e:
            return {"match": False, "error": str(e)}

    recognized = [o.strip() for o in recognized_options if o.strip()]
    # 归一化版本（用于精确匹配，解决 OCR 标点问题）
    recognized_norm = [normalize_text(o) for o in recognized]

    if len(recognized) < MIN_OPTIONS_FOR_MATCH:
        return {"match": False,
                "message": f"识别到的选项太少 ({len(recognized)} < {MIN_OPTIONS_FOR_MATCH})",
                "options_recognized": recognized,
                "method": "none", "score": 0.0}

    recog_set = frozenset(recognized)
    recog_norm_set = frozenset(recognized_norm)

    # ═══ 策略 1：精确集合匹配 ═══
    exact_matches = []
    for entry in database:
        db_set = frozenset(entry["options"])
        # 先试原始文本匹配
        if recog_set == db_set:
            exact_matches.append(entry)
            continue
        # 再试归一化后匹配（解决 OCR 标点识别偏差）
        db_norm_set = frozenset(normalize_text(o) for o in entry["options"])
        if recog_norm_set == db_norm_set:
            exact_matches.append(entry)

    if len(exact_matches) == 1:
        result = _build_match_result(exact_matches[0], recognized)
        result["method"] = "exact"
        result["score"] = 1.0
        result["message"] = f"精确匹配 → 题库第 {result['question_id']} 题"
        return result

    if len(exact_matches) > 1:
        # 题库中有完全相同的选项组合（多个题目拥有相同 4 个选项）
        results = [_build_match_result(e, recognized) for e in exact_matches]
        # 取第一个，但标记为有歧义
        result = results[0]
        result["ambiguous"] = True
        result["all_matches"] = results
        result["method"] = "exact"
        result["score"] = 1.0
        result["message"] = (f"⚠️ 有 {len(results)} 道题选项完全相同！"
                             f"取第 {result['question_id']} 题")
        return result

    # ═══ 策略 2：模糊匹配（OCR 误差兜底）════
    best_entry = None
    best_score = 0.0
    best_mapped = None

    for entry in database:
        score, mapped = _fuzzy_match_options(recognized, entry["options"])
        if score > best_score:
            best_score = score
            best_entry = entry
            best_mapped = mapped

    if best_entry and best_score >= FUZZY_MATCH_THRESHOLD:
        result = _build_match_result(best_entry, recognized)
        result["method"] = "fuzzy"
        result["score"] = round(best_score, 3)
        result["message"] = (f"模糊匹配 → 题库第 {result['question_id']} 题 "
                             f"(重叠率 {result['score']:.0%})")
        return result

    # ═══ 策略 3：反向匹配（3个选项 → 找精确包含这3个的题目）════
    # 当 OCR 只识别到 3 个选项时，检查是否有题库条目完整包含这3个
    # 找到则第4个选项即为缺失项，常见于"致"开头无法识别的情况
    if len(recognized) >= 3:
        recog_norm = frozenset(normalize_text(o) for o in recognized)
        for entry in database:
            db_norm = frozenset(normalize_text(o) for o in entry["options"])
            if recog_norm.issubset(db_norm) and len(recog_norm) == len(entry["options"]) - 1:
                # 3个检测项正好是某题的3/4选项，缺失项是第4个
                result = _build_match_result(entry, recognized)
                result["method"] = "reverse"
                result["score"] = 1.0
                result["message"] = f"反向匹配 → 题库第 {result['question_id']} 题"
                return result

    # ═══ 未匹配 ═══
    return {
        "match": False,
        "ambiguous": False,
        "entry": None,
        "question_id": None,
        "correct_answer": None,
        "position_in_current": -1,
        "label": "?",
        "options_recognized": recognized,
        "method": "none",
        "score": round(best_score, 3) if best_entry else 0.0,
        "message": f"未匹配到题库（最佳重叠率 {best_score:.0%}，阈值为 {FUZZY_MATCH_THRESHOLD:.0%}）",
    }


if __name__ == "__main__":
    """独立测试：用已知数据测试匹配逻辑"""
    database = load_database()
    print(f"题库加载完毕，共 {len(database)} 题\n")

    # 测试精确匹配（用第 1 题的数据，打乱顺序模拟真实场景）
    test_entry = database[0]
    test_options = list(test_entry["options"])
    import random
    random.shuffle(test_options)

    print(f"测试精确匹配:")
    print(f"  原始: {test_entry['options']}")
    print(f"  打乱: {test_options}")
    result = match_question(test_options, database)
    print(f"  结果: {result['message']}")
    print(f"  正确答案: {result.get('correct_answer')} → {result.get('label')}")
    print()

    # 测试模糊匹配（模拟 OCR 误差）
    print(f"测试模糊匹配:")
    fuzzy_options = [o[:-1] if len(o) > 2 else o for o in test_options]  # 去掉最后一个字
    print(f"  有误差的识别: {fuzzy_options}")
    result = match_question(fuzzy_options, database)
    print(f"  结果: {result['message']}")
    print(f"  方法: {result.get('method')}")
    if result.get("match"):
        print(f"  正确答案: {result['correct_answer']} → {result.get('label')}")
