# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

QQ音乐「鸣潮猜歌」自动答题辅助。通过 ADB 连接手机，OCR 识别答题界面的 4 个选项，匹配题库后输出正确答案。

### 核心流程

```
按空格键 → ADB 截图 → 裁切选项区 → OCR 识别 4 个选项 → 匹配 database.json → 输出正确答案位置
```

## 当前项目状态（2026-06-25）

### ✅ 已完成

- `realtime/` 目录下完整的实时答题系统
- **匹配率 100%，正确定位率 100%**（`data/test-screenshots/` 30 张截图验证）
- **平均 OCR 耗时 1.4s**（裁切 38%~82% + 缩放 800px 优化后）
- 裁切加速、垂直碎片合并、模糊位置保护已实现
- 完整存档已创建（`archive/03-phase3-easyocr-baseline/`）

### ❌ 未完成（后续方向）

- 自动点击模块（基于 OCR 边框动态定位，非固定坐标）
- OCR 引擎替换（PaddleOCR，需降 Python 到 3.11）
- 题库增量追加（自动发现新题并提示录入）
- 结果显示优化（倒计时、答题统计）

## 目录结构

```
qqmusic-quiz/
├── CLAUDE.md                  ← 本文件
├── database.json              ← 30题题库（config.py 直接引用）
├── realtime/                  ← 当前活动代码
│   ├── main.py, ocr_engine.py, matcher.py
│   ├── screenshot.py, auto_click.py, config.py
├── docs/                      ← 文档
│   ├── README.md, architecture.md
│   ├── changelog.md, testing.md
├── data/                      ← 数据资产
│   ├── test-screenshots/      ← 30张标注截图（绿色高亮）
│   └── raw-screenshots/       ← 50张原始采集截图
├── tools/                     ← 建库工具
│   └── build-database.py
└── archive/                   ← 历史存档（按阶段）
    ├── 00-scratch/
    ├── 01-phase1-collection/
    ├── 02-phase2-green-detect/
    ├── 03-phase3-easyocr-baseline/
    └── 04-ctx-fix/
```

## 技术实现

### OCR 预处理（核心优化，速度 5.8s → 1.4s）

1. **裁切选项区**：只保留 y=38%~82% 区域（去掉标题+底部按钮），面积减少 67%
2. **分辨率缩放**：缩到 800px 宽
3. **水平碎片合并**：同一行被切碎的长选项（Y差<40px 且 X间隔<250px）
4. **垂直碎片合并**：两行显示的选项（中文+英文，Y差<50px 且水平重叠）
5. **排除词过滤**：标题、进度、道具按钮、END/NICE 等 UI 反馈文字

### 匹配策略

1. **精确集合匹配**：标点归一化（`」、（）！`）后 4 个选项逐一比对
2. **模糊匹配**：字符重叠率 > 50% 兜底（应对 OCR 识别偏差）
3. **位置保护**：正确答案模糊定位重叠率 < 40% 时不标注位置

### 自动点击（待完成）

固定坐标不可行（选项 Y 位波动可达 277px）。方案：
- 使用 OCR 返回的边框坐标动态计算点击位置
- `tap_x = 屏幕宽度中心`，`tap_y = 对应选项 OCR 边框 Y 中心`

## 已知约束

| 问题 | 说明 | 处理 |
|------|------|------|
| 题库仅30题 | 实际活动题库更大 | 未录入题显示"无法匹配" |
| OCR特殊字符弱 | `L!!!!ght` 识别为 `Llllght` | 模糊匹配兜底 |
| 仅Windows | `msvcrt` 非阻塞按键 | — |
| ADB连接 | USB断开/授权过期 | 启动时 check_adb() |

## 常用命令

```bash
# 启动实时答题
set PYTHONIOENCODING=utf-8
python -m realtime.main

# 完整测试（data/test-screenshots/）
python -c "
import sys,os; sys.path.insert(0, os.getcwd())
from PIL import Image
from realtime.ocr_engine import extract_options
from realtime.matcher import load_database, match_question
db = load_database()
for f in sorted(os.listdir('data/test-screenshots')):
    if not f.lower().endswith(('.png','.jpg')): continue
    opts = extract_options(Image.open(os.path.join('data/test-screenshots',f)))['options']
    r = match_question(opts, db)
    print(f'[{f[:25]}] OK Q{r[\"question_id\"]} -> {r[\"label\"]}')
"

# 仅测试匹配逻辑
python -c "from realtime.matcher import load_database, match_question; db=load_database(); print(match_question(['菲比','卡提希娅','千联','布兰特'], db)['message'])"

# OCR 调试
python -c "
import sys,os; sys.path.insert(0, os.getcwd())
from PIL import Image; from realtime.ocr_engine import debug_ocr
d = debug_ocr(Image.open('data/test-screenshots/Screenshot_2026-06-24-19-06-22-888_com.tencent.qq.jpg'))
for t in d['texts']:
    if not t['excluded']:
        print(f'y={t[\"y\"]} conf={t[\"conf\"]} text={t[\"text\"]}')
"
```

## 环境依赖

- Python 3.8+
- `easyocr`（含 `ch_sim` + `en` 模型，首次加载约 30 秒）
- `Pillow`、`numpy`
- ADB（`C:\Users\brshzh\AppData\Local\Android\platform-tools\adb.exe`）
- 手机：已开启 USB 调试，屏幕常亮
- 操作系统：Windows（主循环依赖 `msvcrt` 非阻塞按键检测）
