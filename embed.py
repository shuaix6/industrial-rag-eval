import os
import json
import time
import requests
from dotenv import load_dotenv

load_dotenv()
key = os.getenv("DASHSCOPE_KEY")

URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/embeddings"
HEADERS = {"Authorization": f"Bearer {key}",
           "Content-Type": "application/json"}
MODEL = "text-embedding-v4"
DIM = 1024
BATCH = 10
SRC = os.getenv("CHUNK_SRC", os.path.join("片", "500.jsonl"))
OUT_DIR = os.getenv("VEC_DIR", "向量")
OUT = os.getenv("VEC_OUT", os.path.join(OUT_DIR, "500_tev4_d1024.jsonl"))


def load_piecces(path):
    """读出全部切片，每条是一个字典"""
    pieces = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                pieces.append(json.loads(line))
    return pieces


def load_done(path):
    """读出已经算过的 (file, idx)，用于断点续跑"""
    done = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    o = json.loads(line)
                    done.add((o["file"], o["idx"]))
    return done


def embed_batch(texts):
    """算一批（最多 10 条）。成功返回向量列表，失败返回None"""
    data = {"model": MODEL, "input": texts,
            "dimensions": DIM, "encoding_format": "float"}
    for attempt in range(1, 4):
        try:
            r = requests.post(URL, headers=HEADERS, json=data, timeout=60)
        except requests.RequestException as e:
            print(f"    网络异常（第 {attempt} 次）: {e}")
            time.sleep(2)
            continue
        if r.status_code == 200:
            return [d["embedding"] for d in r.json()["data"]]
        print(f"    状态码 {r.status_code} (第 {attempt} 次)")
        if r.status_code != 429 and r.status_code < 500:
            return None
        time.sleep(2)
    return None


def check(path, expect):
    """校验：行数、每行维度、正文是否为空"""
    n = bad_dim = bad_text = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            o = json.loads(line)
            n += 1
            if len(o["vector"]) != DIM:
                bad_dim += 1
            if not o["text"].strip():
                bad_text += 1
    print(f"校验：行数 {n} (应为 {expect})")
    print(f"  维度不等于 {DIM} 的行：{bad_dim}")
    print(f"  正文为空的行：{bad_text}")
    ok = n == expect and bad_dim == 0 and bad_text == 0
    print("结论：", "通过" if ok else "未通过")


def main():
    pieces = load_piecces(SRC)
    os.makedirs(OUT_DIR, exist_ok=True)
    done = load_done(OUT)
    todo = [p for p in pieces if (p["file"], p["idx"]) not in done]
    print(f"总片数 {len(pieces)}, 已完成 {len(done)}, 本次要算 {len(todo)}")

    if todo:
        with open(OUT, "a", encoding="utf-8") as f:
            for start in range(0, len(todo), BATCH):
                chunk = todo[start:start + BATCH]
                vectors = embed_batch([p["text"] for p in chunk])
                if vectors is None:
                    print(f"第 {start // BATCH + 1} 批失败，停止。已算的在 {OUT}, 重跑会接着来。")
                    break
                for p, v in zip(chunk, vectors):
                    f.write(json.dumps(
                        {"file": p["file"], "idx": p["idx"],
                            "text": p["text"], "vector": v},
                        ensure_ascii=False) + "\n")
                f.flush()
                batch_no = start // BATCH + 1
                if batch_no == 1 or batch_no % 20 == 0:
                    print(f"进度 {start + len(chunk)}/{len(todo)}")

    check(OUT, len(pieces))


if __name__ == "__main__":
    main()
