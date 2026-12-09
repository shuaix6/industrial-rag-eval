import logging
import os
from pypdf import PdfReader

logging.getLogger("pypdf").setLevel(logging.ERROR)

# 换文档不用改代码：设环境变量 IN_DIR / OUT_DIR 即可（不设就用默认值）
IN_DIR = os.getenv("IN_DIR", "手册")
OUT_DIR = os.getenv("OUT_DIR", "文本")

os.makedirs(OUT_DIR, exist_ok=True)
files = os.listdir(IN_DIR)
total = 0
skipped = 0

for name in files:
    if name.lower().endswith(".pdf"):
        path = os.path.join(IN_DIR, name)

        out = os.path.join(OUT_DIR, name[:-4] + ".txt")
        if os.path.exists(out):
            print(name, "→ 已存在，跳过")
            skipped = skipped + 1
            continue

        r = PdfReader(path)
        chars = 0
        full = ""
        for page in r.pages:
            text = page.extract_text() or ""
            chars = chars + len(text)
            full = full + text + "\n"
        print(name, "→", len(r.pages), "页 /", chars, "字")
        total = total + chars
        with open(out, "w", encoding="utf-8") as f:
            f.write(full)

print("本次解析:", total, "字；跳过", skipped, "份")
