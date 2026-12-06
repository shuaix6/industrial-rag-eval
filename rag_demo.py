import chromadb

from chat import call_llm
from embed import embed_batch

DB_DIR = "chroma_db"
COLLECTION = "manual_500"
TOP_N = 3

SYSTEM_TEXT = (
    "你是设备维修助手。只根据用户给出的手册片段回答，"
    "片段里没有的就说“手册里没提到”，不要自己编。"
    "回答控制在三句话内，最后一行标注来源，格式： (来源：文件名 第 N 片)。"
)


def retrieve(col, question, n=TOP_N):
    """问题转成向量，从库里取最像的 n 条，返回字典列表"""
    vectors = embed_batch([question])
    if vectors is None:
        print("取问题向量失败")
        return []
    r = col.query(
        query_embeddings=[vectors[0]],
        n_results = n,
        include=["documents", "metadatas", "distances"],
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
    """把 n 条片段编号拼起来，装成messages"""
    parts = []
    for i,h in enumerate(hits, start=1):
        parts.append(f"【片段{i}】来源：{h['file']} 第 {h['idx']} 片\n{h['text']}")
    context = "\n\n".join(parts)
    user_text = f"手册片段：\n\n{context}\n\n问题: {question}"
    return [
        {"role": "system", "content": SYSTEM_TEXT},
        {"role": "user", "content": user_text},
    ]


def main():
    question = "滑动轴承安装时加热到多少度"

    client = chromadb.PersistentClient(path=DB_DIR)
    col = client.get_collection(name=COLLECTION)
    
    hits = retrieve(col, question, TOP_N)
    if not hits:
        print("没检索到内容")
        return

    print(f"问题：{question}\n")
    print("检索到：")
    for i, h in enumerate(hits, start=1):
        print(f"  [{i}] 距离 {h['dist']:.4f} {h['file']} 第 {h['idx']} 片")

    messages = build_prompt(question, hits)
    total = sum(len(m["content"]) for m in messages)
    print(f"\nprompt 长度：{total} 字符")

    answer = call_llm(messages)
    if answer is None:
        print("生成失败，看上面的提示")
        return

    print(f"\n回答：\n{answer}")


if __name__ == "__main__":
    main()