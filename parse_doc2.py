import logging
import os

from pypdf import PdfReader

logging.getLogger("pypdf").setLevel(logging.ERROR)
logging.getLogger("pypdf._page").setLevel(logging.ERROR)

os.makedirs("文本", exist_ok=True)

names = [n for n in os.listdir("手册") if n.lower().endswith(".pdf")]
# 小的先跑，大的后跑：前面的先落盘，万一后面卡住不影响已完成的
names.sort(key=lambda n: os.path.getsize(os.path.join("手册", n)))

for name in names:
    out = os.path.join("文本", name[:-4] + ".txt")
    if os.path.exists(out):
        print(f"[已有] {name}")
        continue

    path = os.path.join("手册", name)
    try:
        reader = PdfReader(path)
    except Exception as e:
        print(f"[打不开] {name}: {type(e).__name__}")
        continue

    total_pages = len(reader.pages)
    chars = 0
    bad = 0
    parts = []
    for i, page in enumerate(reader.pages):
        try:
            text = page.extract_text() or ""
        except Exception:
            bad += 1
            text = ""
        chars += len(text)
        parts.append(text)
        if i % 50 == 49:
            print(f"    ... {name} {i + 1}/{total_pages} 页")

    if chars == 0:
        print(f"[空文本] {name}  {total_pages} 页全部抽不出字，跳过不写")
        continue

    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

    print(f"[OK] {name}  {total_pages} 页（失败 {bad} 页） / {chars} 字")

print("跑完")
