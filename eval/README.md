# DreamRAG 企业知识库评测集（v0.1）

> 日期：2027-01-02
> 场景：虚构公司 **NovaWorks** 的企业知识库（制度、差旅、产品手册、信息安全、IT 入职、客服 FAQ）
> 目的：为 DreamRAG v0.1 提供**可复现的检索评测基线**；不编造数字，所有指标由脚本真实运行产生。

## 文件说明

| 文件/目录 | 内容 |
|---|---|
| `eval/corpus/enterprise/*.md` | 6 篇合成企业文档（韩文为主，含英文术语），共 36 个小节；无真实公司/个人信息 |
| `eval/questions.jsonl` | 30 道金标题：韩文 20、中文 5、英文 5；每题标注 `gold_document`、`gold_section`、参考答案、关键点 |
| `eval/run_eval.py` | 检索评测脚本：建评测专用向量库 → Top-K 检索 → Recall@K / MRR；结果写入 `eval/results/` |
| `eval/results/` | 真实运行生成的 JSON 结果（带日期、chunk 配置） |
| `eval/eval_qdrant/` | 评测专用 Qdrant 本地存储（可随时 `--rebuild` 重建；不属于主知识库） |

## 如何运行

在项目根目录、已激活项目 Python 环境（含 requirements、bge-m3 模型）下运行：

```bash
# 第一次或修改语料后：重建评测索引并运行
python eval/run_eval.py --rebuild

# 之后可直接运行（会跳过已入库文档）
python eval/run_eval.py

# 调参对比：比如 chunk 大小 / overlap / Top-K / 阈值
python eval/run_eval.py --rebuild --max-tokens 400 --overlap 80 --top-k 5
python eval/run_eval.py --rebuild --max-tokens 300 --overlap 60 --top-k 3
```

> 注意：评测脚本只使用 `eval/eval_qdrant` 与 `kb_chunks_eval` collection，**不会改动**主知识库 `data/qdrant`。
> 若要给主 Demo 导入同一批企业文档：`python scripts/ingest.py eval/corpus/enterprise`（主库若残留旧天气文档，可先备份/清理 `data/qdrant` 再导入）。

## 指标定义

- **Recall@K**：Top-K 检索结果中有任意一条命中 gold（文档标题 + 章节都匹配）的题目比例。
- **Recall@1**：第一名即命中的题目比例。
- **MRR**：第一条命中结果的排名倒数（1/rank）在全部题目上的平均值。
- 命中判定：`hit.title == gold_document` 且（若给出 `gold_section`）`hit.section == gold_section`。

## 金标题覆盖（30 题）

- 文档 1 人事/休假：5 题（q01–q05）
- 文档 2 费用/出差：5 题（q06–q10）
- 文档 3 NovaDesk 产品手册：5 题（q11–q15）
- 文档 4 信息安全：5 题（q16–q20）
- 文档 5 IT 入职：5 题（q21–q25）
- 文档 6 客服 FAQ：5 题（q26–q30）
- 语言分布：ko 18 / zh 6 / en 6

## 当前基线结果（2027-01-02）

运行命令（项目 conda 环境）：

```bash
python eval/run_eval.py --rebuild
```

结果文件：`eval/results/results_2027-01-02_171751_chunk400_overlap80.json`

| 指标 | 全部（30 题） | ko（18） | zh（6） | en（6） |
|---|---|---|---|---|
| Recall@5 | **100.00%** | 100.00% | 100.00% | 100.00% |
| Recall@1 | **96.67%** | 100.00% | 83.33%（5/6） | 100.00% |
| MRR | **0.9833** | 1.0000 | 0.9167 | 1.0000 |

- 配置：`chunk=400, overlap=80, top_k=5, threshold=None`；语料 6 篇文档 / 36 块；本地 `BAAI/bge-m3` + Qdrant local。
- 唯一非 Top-1 案例：q13（中文题，gold=API 및 제한）排第 2，第 1 是同一文档的「요금제」节。
- **说明**：这是小语料、一问对应一节的**简单基线**；下一步应扩充更难评测（跨文档、多跳、同义改写、不可回答问题）后再比较参数与改进。数字是真实脚本运行结果，可复现。

## 结果怎么用

1. 跑出真实结果后，把 `eval/results/results_*.json` 保留在仓库中；
2. 把 `Recall@5`、`MRR` 等真实数字填进 README / 简历占位符（严禁手填假数）；
3. 每次调整 chunk/overlap/embedding/检索参数，都重新跑并记录配置；
4. 回答质量、引用正确率、记忆 A/B、Dreaming 指标在后续阶段（v0.5）扩展。

## 数据真实性说明

- 语料为 **合成示例数据**，公司名 NovaWorks、产品名 NovaDesk、邮箱/电话均为虚构；
- 题目与参考答案均由语料人工编写，gold 标注明确；
- 脚本不调用 LLM，不产生 API 费用；只做本地 bge-m3 embedding 与 Qdrant 检索。
