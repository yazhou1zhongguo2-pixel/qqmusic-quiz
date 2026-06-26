# 测试方法

## 快速验证（30 题全量）

```bash
cd C:\Users\brshzh\qqmusic-quiz
set PYTHONIOENCODING=utf-8
python -c "
import sys,os; sys.path.insert(0, os.getcwd())
from PIL import Image; from realtime.ocr_engine import extract_options
from realtime.matcher import load_database, match_question
db = load_database()
for f in sorted(os.listdir('data/test-screenshots')):
    if not f.lower().endswith(('.png','.jpg')): continue
    opts = extract_options(Image.open(os.path.join('data/test-screenshots',f)))['options']
    r = match_question(opts, db)
    print(f'[{f[:25]}] {\"OK\" if r.get(\"match\") else \"FAIL\"} Q{r.get(\"question_id\",\"?\")} -> {r.get(\"label\",\"?\")}  {r.get(\"correct_answer\",\"\")}')
"
```

## 仅测匹配逻辑（不跑 OCR）

```bash
python -c "
from realtime.matcher import load_database, match_question
db = load_database()
print(match_question(['菲比','卡提希娅','千联','布兰特'], db)['message'])
"
```

## OCR 调试模式

```bash
python -c "
import sys,os; sys.path.insert(0, os.getcwd())
from PIL import Image; from realtime.ocr_engine import debug_ocr
d = debug_ocr(Image.open('data/test-screenshots/Screenshot_2026-06-24-19-06-22-888_com.tencent.qq.jpg'))
for t in d['texts']:
    if not t['excluded']:
        print(f'y={t[\"y\"]} conf={t[\"conf\"]} text={t[\"text\"]}')
"
```

## 实时答题

```bash
cd C:\Users\brshzh\qqmusic-quiz
set PYTHONIOENCODING=utf-8
python -m realtime.main
```

## 校准自动点击

```bash
python -m realtime.auto_click --calibrate
```

## 测试数据集

| 数据集 | 位置 | 数量 | 说明 |
|--------|------|------|------|
| 标注截图 | `data/test-screenshots/` | 30 张 | 正确答案绿色高亮，建库时生成 |
| 原始截图 | `data/raw-screenshots/` | 50 张 | 两轮采集，可用于 OCR 鲁棒性测试 |

## 历史验证记录

详细验证报告见 `archive/03-phase3-easyocr-baseline/validation-2026-06-25.md`
