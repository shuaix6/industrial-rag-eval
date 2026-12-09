import json
import os

# 换文档不用改代码：设环境变量 IN_DIR / OUT_DIR 即可
IN_DIR = os.getenv("IN_DIR", "文本")
OUT_DIR = os.getenv("OUT_DIR", "片")

os.makedirs(OUT_DIR, exist_ok=True)
files = os.listdir(IN_DIR)

for size in (200, 500, 1000):
    out = os.path.join(OUT_DIR, str(size) + ".jsonl")
    count = 0
    with open(out, "w", encoding="utf-8") as f:
        for name in files:
            if name.endswith(".txt"):
                text = open(os.path.join(IN_DIR, name), encoding="utf-8").read()
                text = text.replace("\n", "")
                k = 0
                for i in range(0, len(text), size):
                    row = {"file": name, "idx": k, "text": text[i:i + size]}
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                    k = k + 1
                count = count + k

    print(size, "字组:", count, "片 →", out)
