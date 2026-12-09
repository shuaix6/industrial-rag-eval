import json
import os

import chromadb

from embed import embed_batch

# 换文档不用改代码：三个都能用环境变量覆盖
DB_DIR = os.getenv("DB_DIR", "chroma_db")
COLLECTION = os.getenv("COLLECTION", "manual_500")
SRC = os.getenv("VEC_SRC", os.path.join("向量", "500_tev4_d1024.jsonl"))
BATCH = 500


def load_rows(path):
    """把向量文件读成列表，每行一个字典：file / idx / text / vector"""
    rows = []
    with open(path,encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def build(client, rows):
    """把 2061 条写进集合；重复跑不会重写"""
    col = client.get_or_create_collection(
        name=COLLECTION,
        configuration={"hnsw": {"space": "cosine"}},
    )
    if col.count() == len(rows):
        print(f"库里已有 {col.count()} 条，跳过写入")
        return col
    for start in range(0, len(rows), BATCH):
        part = rows[start:start + BATCH]
        col.upsert(
            ids=[f'{p["file"]}_{p["idx"]}' for p in part],
            embeddings=[p["vector"] for p in part],
            documents=[p["text"] for p in part],
            metadatas=[{"file": p["file"],"idx":p["idx"]} for p in part],
        )
        print(f"进度 {start + len(part)}/{len(rows)}")
    return col


def query_demo(col, question, n=3):
    """把问题向量化，取最像的前 n 条"""
    vectors = embed_batch([question])
    if vectors is None:
        print("取问题向量失败，查不了")
        return
    r = col.query(
        query_embeddings=[vectors[0]],
        n_results=n,
        include=["documents", "metadatas", "distances"],
    )
    for i in range(len(r["ids"][0])):
        meta = r["metadatas"][0][i]
        dist = r["distances"][0][i]
        text = r["documents"][0][i][:80]
        print(f"[{i+1}] 距离 {dist:.4f} | {meta['file']} 第 {meta['idx']} 片")
        print(f"    {text}")


def main():
    rows= load_rows(SRC)
    print(f"向量文件 {len(rows)} 条")

    client = chromadb.PersistentClient(path=DB_DIR)
    col = build(client, rows)

    print(f"表 {COLLECTION} 现有 {col.count()} 条")
    print(f"距离度量：{col.configuration['hnsw']['space']}")
    
    query_demo(col, "水泵发烫怎么办", 3)


if __name__ == "__main__":
    main()

