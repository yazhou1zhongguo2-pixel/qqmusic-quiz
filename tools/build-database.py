"""
从截图提取「选项文字 + 绿色高亮 = 正确答案」
v2: 先全图OCR → 再找绿色区域 → 匹配最近文字
"""

import os, sys, json, re, numpy as np
from PIL import Image
import warnings; warnings.filterwarnings("ignore")

FOLDER = r"C:\Users\brshzh\qqmusic-quiz\new"
OUTPUT = os.path.join(os.path.dirname(FOLDER), "database.json")

print("加载 OCR...")
import easyocr
reader = easyocr.Reader(["ch_sim", "en"], gpu=False, verbose=False)
print("OCR 就绪\n")

files = sorted([f for f in os.listdir(FOLDER) if f.endswith((".png", ".jpg"))])
print(f"找到 {len(files)} 张截图\n")

# 排除词（标题、进度等）
EXCLUDE = {"鸣潮猜歌", "TO", "THE", "NEW", "WORLD", "致", "予新世界",
           "请猜出这首歌的名字", "请猜出这首歌", "判断以下歌曲是什么",
           "判断以下歌曲与哪位角色有关", "听歌曲", "看提示",
           "耗时", "答题"}

for i in range(1, 31):
    EXCLUDE.add(f"{i}/30")

def is_excluded(text):
    text = text.strip()
    if re.match(r"^\d+$", text):
        return True
    if text in EXCLUDE:
        return True
    for kw in EXCLUDE:
        if kw in text or text in kw:
            return True
    return False

database = []

for idx, fname in enumerate(files):
    path = os.path.join(FOLDER, fname)
    img = Image.open(path).convert("RGB")
    arr = np.array(img)
    h, w, _ = arr.shape

    # ── 缩放到 1080 宽以便 OCR ──
    scale = 1080 / w if w > 1080 else 1.0
    nw, nh = int(w * scale), int(h * scale)
    ocr_img = img.resize((nw, nh), Image.LANCZOS)
    ocr_arr = np.array(ocr_img)

    # ── 全图 OCR ──
    raw = reader.readtext(ocr_arr, paragraph=False)

    texts = []
    for box, text, conf in raw:
        text = text.strip()
        if len(text) >= 2 and conf >= 0.4 and not is_excluded(text):
            cy = (box[0][1] + box[2][1]) / 2
            cx = (box[0][0] + box[2][0]) / 2
            texts.append({"text": text, "conf": conf, "y": cy, "x": cx,
                          "box": [[int(v) for v in p] for p in box]})

    # ── 检测绿色区域（在原图分辨率下）──
    # 只看图片下半部分（options 区域）
    bottom_half = arr[h//2:, :, :]
    r, g, b = bottom_half[:,:,0], bottom_half[:,:,1], bottom_half[:,:,2]
    green_mask = (g > r * 1.4) & (g > b * 1.2) & (g > 100)

    # 如果没找到，放宽标准
    if np.sum(green_mask) < 50:
        green_mask = (g > r * 1.2) & (g > b * 1.1) & (g > 80)

    green_pixels_count = np.sum(green_mask)

    correct_text = None
    correct_tentative = None  # 备选

    if green_pixels_count > 50:
        # 找到绿色区域的中心坐标（映射回 OCR 缩放后的坐标）
        gy, gx = np.where(green_mask)
        green_center_y = (gy.mean() + h//2) * scale
        green_center_x = gx.mean() * scale

        # 找离绿色中心最近的 OCR 文字
        min_dist = float("inf")
        closest_texts = []
        for t in texts:
            dist = ((t["y"] - green_center_y)**2 + (t["x"] - green_center_x)**2)**0.5
            if dist < 300:  # 300像素以内的才考虑
                closest_texts.append((dist, t))

        closest_texts.sort(key=lambda x: x[0])
        if closest_texts:
            correct_text = closest_texts[0][1]["text"]
            if len(closest_texts) > 1 and closest_texts[1][0] < 200:
                correct_tentative = closest_texts[1][1]["text"]

    # ── 提取4个选项 ──
    # 选项通常在 Y 坐标 > 图片高度 40% 的位置
    option_texts = sorted([t for t in texts if t["y"] > nh * 0.35],
                          key=lambda t: (t["y"], t["x"]))
    options = [t["text"] for t in option_texts]

    # 如果选项太多（混入了其他文字），只保留前4或去重
    seen = set()
    unique_options = []
    for o in options:
        if o not in seen:
            seen.add(o)
            unique_options.append(o)
    options = unique_options[:6]  # 最多保留6个

    # ── 确定正确答案 ──
    correct_idx = None
    correct_label = None

    if correct_text and options:
        for i, opt in enumerate(options):
            if correct_text == opt or correct_text in opt or opt in correct_text:
                correct_idx = i
                correct_label = chr(65 + i)
                break

        # 没匹配上，试试 fuzzy
        if correct_idx is None:
            for i, opt in enumerate(options):
                overlap = len(set(correct_text) & set(opt))
                shorter = min(len(correct_text), len(opt))
                if shorter > 0 and overlap / shorter > 0.5:
                    correct_idx = i
                    correct_label = chr(65 + i)
                    break

    # ── 如果还没匹配到，用备选 ──
    if correct_idx is None and correct_tentative and options:
        for i, opt in enumerate(options):
            if correct_tentative == opt or correct_tentative in opt or opt in correct_tentative:
                correct_idx = i
                correct_label = chr(65 + i)
                break

    record = {
        "id": idx + 1,
        "file": fname,
        "options": options[:4] if len(options) >= 4 else options,
        "correct_text_raw": correct_text,
        "green_pixels": int(green_pixels_count),
        "correct_index": correct_idx,
        "correct_answer": options[correct_idx] if correct_idx is not None and correct_idx < len(options) else None,
        "correct_label": correct_label,
    }
    database.append(record)

    # 打印
    status = "[OK]" if correct_idx is not None else "[??]"
    opts_str = " | ".join(options[:4]) if options else "(无)"
    print(f"  [{idx+1}/30] 第{idx+1}题: {status}")
    print(f"          选项: {opts_str}")
    if correct_idx is not None:
        print(f"          正确: {correct_label}. {record['correct_answer']}")
    else:
        print(f"          绿色附近文字: {correct_text}")

    # 每5题保存
    if (idx + 1) % 5 == 0:
        with open(OUTPUT, "w", encoding="utf-8") as f:
            json.dump(database, f, ensure_ascii=False, indent=2)

with open(OUTPUT, "w", encoding="utf-8") as f:
    json.dump(database, f, ensure_ascii=False, indent=2)

print(f"\n{'='*50}")
ok = sum(1 for r in database if r["correct_index"] is not None)
print(f"完成！{len(database)} 题，成功识别正确答案: {ok}/{len(database)}")
print(f"数据库: {OUTPUT}")

# 列出失败的
for r in database:
    if r["correct_index"] is None:
        print(f"  [!!] 第{r['id']}题: 选项={r['options']}, 绿色附近={r['correct_text_raw']}")
