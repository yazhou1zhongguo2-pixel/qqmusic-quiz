# QQ音乐「鸣潮猜歌」实时答题辅助

> 通过 ADB 连接手机，OCR 识别答题界面的 4 个选项，匹配题库后输出正确答案。

## 快速开始

```bash
# 确保手机已连接 ADB
# 在手机端打开 QQ音乐 — 鸣潮猜歌答题活动

# 启动实时辅助
cd C:\Users\brshzh\qqmusic-quiz
set PYTHONIOENCODING=utf-8
python -m realtime.main
```

**操作方式：** 每道新题出现 → 在终端中按**空格键** → 等待约 2 秒 → 输出正确答案位置（A/B/C/D）

## 核心流程

```
空格键触发 → ADB 截图 → 裁切选项区域 → OCR 识别 4 个选项
  → 碎片合并(水平+垂直) → 精确集合匹配 → 模糊匹配兜底
  → 输出正确答案
```

## 目录结构（2026-06-25 重组后）

```
qqmusic-quiz/
├── CLAUDE.md                  ← AI 开发指南（必须留在根目录）
├── database.json              ← 30题题库（config.py 直接引用）
│
├── realtime/                  ← 当前活动代码
│   ├── main.py                ← 主循环（空格监听 + 流程编排）
│   ├── screenshot.py          ← ADB 截图
│   ├── ocr_engine.py          ← OCR 识别（裁切+合并+过滤）
│   ├── matcher.py             ← 题库匹配（精确→模糊两阶段）
│   ├── auto_click.py          ← 自动点击（可选，需校准）
│   ├── config.py              ← 集中配置
│   └── __init__.py
│
├── docs/                      ← 文档
│   ├── README.md              ← 本文件（项目总览）
│   ├── architecture.md        ← 架构详解
│   ├── changelog.md           ← 决策日志 + 性能记录
│   └── testing.md             ← 测试方法和结果
│
├── data/                      ← 数据资产
│   ├── test-screenshots/      ← 30 张标注截图（正确答案绿色高亮，用于验证）
│   ├── raw-screenshots/       ← 早期采集的原始截图（50 张）
│   ├── quiz_data.jsonl        ← 旧记录文件
│   └── ocr_results.json       ← 旧 OCR 失败记录
│
├── tools/                     ← 独立工具
│   └── build-database.py      ← 绿色检测建库工具
│
└── archive/                   ← 历史存档（只读，按阶段编号）
    ├── 00-scratch/            ← 临时/一次性文件
    ├── 01-phase1-collection/  ← 阶段一：截图采集 + 批量OCR
    ├── 02-phase2-green-detect/ ← 阶段二：绿色高亮检测建库
    ├── 03-phase3-easyocr-baseline/ ← 阶段三：EasyOCR 完整存档（含验证报告）
    └── 04-ctx-fix/            ← 上下文窗口配置修复记录
```

## 环境依赖

- Python 3.8+
- `easyocr`（含 `ch_sim` + `en` 模型，首次加载约 30 秒）
- `Pillow`、`numpy`
- ADB（`C:\Users\brshzh\AppData\Local\Android\platform-tools\adb.exe`）
- 手机：已开启 USB 调试，屏幕常亮
- 操作系统：Windows（主循环依赖 `msvcrt` 非阻塞按键检测）

## 关键时刻指标

| 指标 | 数值 |
|------|------|
| 30 题匹配率 | **100%**（精确 20/30 + 模糊 10/30） |
| 正确定位率 | **100%** |
| 平均 OCR 耗时 | **1.4s**（800px 裁切后） |
| 全流程估算 | **~1.9s**（含 ADB 截图传输） |
| 识别最差情况 | `L!!!!ght` → `Llllght`（模糊匹配兜底） |

## 已知局限

1. **题库仅 30 题** — 实际活动题库更大，未录入的题会匹配失败
2. **无自动点击** — 目前需用户手动在手机上点选答案
3. **OCR 对特殊字符弱** — `L!!!!ght`、`「」` 等偶尔识别偏差
4. **仅支持 Windows** — `msvcrt` 非阻塞按键检测
