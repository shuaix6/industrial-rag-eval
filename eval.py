import json
import math
import os
import shutil

import chromadb

from chat import call_llm
from embed import embed_batch

DB_DIR = "chroma_db"
COLLECTION = "manual_500"
TOP_N = 3
TESTSET = "testset.json"
OUT = "results_v1.json"

SYSTEM_TEXT = (
    "你是设备维修助手。只根据用户给出的手册片段回答，"
    "片段里没说的就说“手册里没提到”，不要自己编。"
    "回答控制在三句话内，最后一行标注来源，格式： (来源：文件名 第 N 片)。"
)


def retrieve(col, question, n=TOP_N):
    """问题转向量，取最像的 n 条，返回字典列表"""
    vectors = embed_batch([question])
    if vectors is None:
        print("  取问题向量失败")
        return []
    r = col.query(
        query_embeddings=[vectors[0]],
        n_results=n,
        include=["documents", "metadatas", "distances"]
    )
    hits = []
    for i in range(len(r["ids"][0])):
        meta = r["metadatas"][0][i]
        hits.append({
            "text": r["documents"][0][i],
            "file": meta["file"],
            "idx": meta["idx"],
            "dist": r["distances"][0][i],
        })
    return hits


def build_prompt(question, hits):
    """把 n 条片段编号拼起来， 装成 messages"""
    parts = []
    for i, h in enumerate(hits, start=1):
        parts.append(f"【片段{i}】来源：{h['file']} 第 {h['idx']} 片\n{h['text']}")
    context = "\n\n".join(parts)
    user_text = f"手册片段: \n\n{context}\n\n问题: {question}"
    return [
        {"role": "system", "content": SYSTEM_TEXT},
        {"role": "user", "content": user_text},
    ]


def wilson(k, n, z=1.96):
    """k 命中 / n 总数 → 95% 置信区间 (下界, 上界)"""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def judge_hit(expected, got):
    """比对标准答案片号和实际返回的片号，返回 hit / partial / miss / -"""
    if not expected:
        return "-"
    
    got_keys = [(h["file"], h["idx"]) for h in got]
    hit = 0
    for s in expected:
        if (s["file"], s["idx"]) in got_keys:
            hit = hit + 1
    if hit == len(expected):
        return "hit"
    if hit > 0:
        return "partial"
    return "miss"


def run_one(col, item):
    """跑一条题：检索 → 生成 → 返回一个结果字典 """
    q = item["q"]
    hits = retrieve(col, q)
    answer = ""
    if hits:
        answer = call_llm(build_prompt(q, hits)) or ""
    return {
        "qid": item["qid"],
        "q": q,
        "type": item["type"],
        "hit": judge_hit(item["src"], hits),
        "got": [{"file": h["file"], "idx": h["idx"],
                 "dist": round(h["dist"], 4),
                 "text": h["text"]} for h in hits],
        "answer": answer,
        "gate3": "",
        "gate4": "",
        "note": item.get("note", ""),
    }


def load_old_judge():
    """读上一版结果里的人工判定，重跑时保留。
    没有这一层，重跑一次 gate3/gate4 就会被清空（12-09 实际发生过）。"""
    try:
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)
    except FileNotFoundError:
        return {}
    keep = {}
    for r in old:
        if r.get("gate3") or r.get("gate4"):
            keep[r["qid"]] = (
                r.get("gate3", ""),
                r.get("gate4", ""),
                r.get("judge_note", ""),
            )
    return keep


def main():
    with open(TESTSET, encoding="utf-8") as f:
        items = json.load(f)
    print(f"题数 {len(items)}")

    client = chromadb.PersistentClient(path=DB_DIR)
    col = client.get_collection(name=COLLECTION)

    results = []
    for n, item in enumerate(items, start=1):
        print(f"[{n}/{len(items)}] {item['q']}")
        r = run_one(col, item)
        print(f"      {r['hit']}  答案 {len(r['answer'])} 字")
        results.append(r)

    old_judge = load_old_judge()
    for r in results:
        if r["qid"] in old_judge:
            r["gate3"], r["gate4"], r["judge_note"] = old_judge[r["qid"]]
            print(f"      qid {r['qid']} 沿用旧判定：{r['gate3']} / {r['gate4']}")

    if os.path.exists(OUT):
        shutil.copy(OUT, OUT.replace(".json", "_prev.json"))

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    count = {"hit": 0, "partial": 0, "miss": 0, "-": 0}
    for r in results:
        count[r["hit"]] = count.get(r["hit"], 0) + 1
    print(f"\n写完 {OUT}")
    print(
        f"hit {count['hit']} / partial {count['partial']} / miss {count['miss']} / - {count['-']}")

    n2 = count["hit"] + count["partial"] + count["miss"]
    if n2 > 0:
        lo, hi = wilson(count["hit"], n2)
        print(f"命中率@3 {count['hit']}/{n2} = {count['hit']/n2:.1%}"
              f"   95% CI [{lo:.1%}, {hi:.1%}]   (假定各题独立)")


if __name__ == "__main__":
    main()
