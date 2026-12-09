# 工业设备手册知识库

把厂家的设备手册变成可检索的知识库：问一句自然语言，返回**带来源片号**的答案；手册里没有的，明确说「没提到」，不编。

设备维修现场的真实形状是：一台设备出故障，工程师手边是几百页 PDF，要找的那句话（一条公差、一个温度上限、一个排查顺序）散在某一页的某个表格里。翻手册的时间往往比修的时间长。

---

## 效果（v2 索引 · 2026-12-09）

| 指标 | 分子/分母 | 值 | 95% CI |
|---|---|---|---|
| 检索命中率 @3 | 12 / 15 | 80.0% | 54.8% – 93.0% |
| 回答忠实率 | 19 / 19 | 100.0% | 83.2% – 100.0% |
| 回答正确率 | 14 / 18 | 77.8% | 54.8% – 91.0% |
| 端到端通过率 | 14 / 19 | 73.7% | 51.2% – 88.2% |

⚠️ **19 条测试集的区间宽达 17–38 个百分点，所以这些数字只用于定位问题，不用于宣称性能。** 完整分析见 [`eval_report_v1.md`](eval_report_v1.md)，判定规则见 [`eval_rules.md`](eval_rules.md)。

分母为什么四个不一样：拒答题没有标准答案片，不参与「命中」；检索没命中的题进不了「答得对不对」这一关。详见报告第 3 章。

---

## 装什么

需要 Python 3.10 以上（本项目实测环境 3.14.8）。

```bash
pip install -r requirements.txt
```

| 包 | 版本 | 干什么 |
|---|---|---|
| `chromadb` | 1.5.9 | 向量库 |
| `pypdf` | 7.2.0 | 解析 PDF |
| `requests` | 2.34.2 | 调 embedding / 生成接口 |
| `python-dotenv` | 1.2.4 | 读 `.env` 里的 key |

---

## 配置

在项目根目录建 `.env`，两把 key：

```
DEEPSEEK_KEY=你的deepseek key
DASHSCOPE_KEY=你的阿里云百炼 key
```

`.env` 已在 `.gitignore` 里，不会被提交。

| 用途 | 服务 | 模型 |
|---|---|---|
| 生成回答 | DeepSeek | `deepseek-flash` |
| 算向量 | 阿里云百炼 | `text-embedding-v4`（1024 维） |

---

## 怎么跑（四步）

```bash
# 1. 解析：手册/*.pdf → 文本/*.txt
python parse_doc.py

# 2. 切片：文本/*.txt → 片/200.jsonl, 500.jsonl, 1000.jsonl
python chunk.py

# 3. 算向量：片/500.jsonl → 向量/500_tev4_d1024.jsonl（会调用 API，可断点续跑）
python embed.py

# 4. 入库 + 试查一句：向量/*.jsonl → chroma_db / manual_500
python embed_chroma.py
```

四步跑完，最后一步会自己问一句「水泵发烫怎么办」并打印最像的 3 片，用来确认库是通的。

### 评测

```bash
python eval.py
```

对 19 条测试集逐条跑「检索 → 生成 → 自动判命中」，结果写进 `results_v1.json`，末尾打印命中率和 95% 区间。

⚠️ `eval.py` 会**保留**已手工填好的 `gate3` / `gate4`（第 3、4 关的判定），并自动备份成 `results_v1_prev.json`。重跑不会覆盖判定。

---

## 换一份文档（不改代码）

四个脚本的路径全部走环境变量，换文档时**一行代码都不用改**：

```powershell
# PowerShell
$env:IN_DIR="_换档测试\手册"; $env:OUT_DIR="_换档测试\文本"; python parse_doc.py
$env:IN_DIR="_换档测试\文本"; $env:OUT_DIR="_换档测试\片"; python chunk.py
$env:CHUNK_SRC="_换档测试\片\500.jsonl"; $env:VEC_DIR="_换档测试\向量"; python embed.py
$env:DB_DIR="_换档测试\chroma_db"; $env:COLLECTION="swaptest_500"; $env:VEC_SRC="_换档测试\向量\500_tev4_d1024.jsonl"; python embed_chroma.py
```

```bash
# bash / macOS / Linux：四个脚本各自设对应的变量，用法同上
IN_DIR=新手册 OUT_DIR=新文本 python parse_doc.py
CHUNK_SRC=新文本片/500.jsonl VEC_DIR=新向量 python embed.py
```

| 变量 | 默认值 | 作用 |
|---|---|---|
| `IN_DIR` / `OUT_DIR` | `手册` / `文本` | 解析的进出口 |
| `IN_DIR` / `OUT_DIR` | `文本` / `片` | 切片的进出口 |
| `CHUNK_SRC` / `VEC_DIR` | `片/500.jsonl` / `向量` | 算向量 |
| `DB_DIR` / `COLLECTION` / `VEC_SRC` | `chroma_db` / `manual_500` / `向量/...jsonl` | 入库 |

**实测过**：把一份 21 页 21660 字的手册放进隔离目录，设这几个变量，四步全通，主库 5814 片没动。

---

## 文件说明

| 文件 | 是什么 |
|---|---|
| `parse_doc.py` | PDF → 纯文本（pypdf） |
| `chunk.py` | 文本 → 固定字数切片（200 / 500 / 1000 三组） |
| `embed.py` | 切片 → 向量（批量 10 条、断点续跑、维度校验） |
| `embed_chroma.py` | 向量 → Chroma 集合 + 试查 |
| `chat.py` | 调 DeepSeek 生成回答 |
| `eval.py` | 跑测试集 + 自动判第 2 关 + 算区间 |
| `testset.json` | 19 条测试集（带标准答案要点和标准片号） |
| `results_v1.json` | 评测结果（含人工填的第 3、4 关判定） |
| `eval_rules.md` | 判定规则 v1.2（四关、取值、分母口径） |
| `eval_report_v1.md` | 评测报告（指标、失败归因、已知局限） |
| `errors.md` | 开发中踩过的报错卡片 |

---

## 已知限制

- **19 条测试集太小**：一条题值 6.7 个百分点，区间宽 38 点，测不出 10 点以下的改进。扩到 150 条才够。
- **忠实率 100% 的证明力有限**：题库里没有「诱导编造」的题（保修年限、寿命、价格这类），100% 只说明这 19 条没触发。
- **切分是固定 500 字硬切**：抽样 25 个片段，**25 个都断在句子中间**；表格按列打散会错位，目录页也会被切成垃圾片。改造正在做。
- **假定各题独立**：15 条能答题共用同一题库，若有重复考点，真实波动比公式算的大，区间会比实际的窄。
- 只有命令行，没有界面；不支持多用户。

---

## 其他

仓库里还有 `v3_devices.py`（设备台账的终端工具，早期练习项目），与知识库无关，放在这里留作记录。旧版说明见 [`README_台账.md`](README_台账.md)。

---

*最后更新：2026-12-09*
