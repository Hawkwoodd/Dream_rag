# DreamRAG 架构说明（Architecture）

> 版本：v0.1（当前实现）+ 路线图（计划中）
> 日期：2027-01-02
> 定位：企业知识库 / RAG 应用案例（Enterprise Knowledge Base / RAG）
> 说明：只有标注“已实现”的部分存在于当前代码；计划中的组件明确标注为计划，不写成已完成。

---

## 1. 当前已实现架构（v0.1 base）

```mermaid
flowchart LR
    subgraph ING["Ingestion (offline)"]
        A["Documents<br/>PDF / Markdown / TXT"] --> B["Loader<br/>PyMuPDF / Markdown headings / TXT<br/>sha256 dedupe + doc_id"]
        B --> C["Chunker<br/>paragraph pack + bge-m3 tokenizer<br/>chunk 400 / overlap 80<br/>page & section metadata"]
        C --> D["Embedder<br/>BAAI/bge-m3<br/>1024-dim normalized"]
        D --> E[("Qdrant local<br/>collection: kb_chunks<br/>COSINE + payload")]
    end

    subgraph QA["Question Answering (CLI)"]
        Q["User question"] --> QE["Embedder<br/>embed_query"]
        QE --> S["VectorStore.search<br/>Top-K=5 + optional threshold"]
        E --> S
        S --> P["Prompt builder<br/>numbered references<br/>[1] [2] ..."]
        P --> L["DeepSeek API<br/>OpenAI-compatible SDK<br/>temperature 0.2"]
        L --> AN["Analyzer<br/>answer + citation parsing"]
        AN --> R["AnswerResult<br/>answer / citations / hits / token usage"]
        R --> DB[("SQLite<br/>sessions / messages")]
        S -->|"no hits"| F["Fallback answer<br/>no LLM call"]
    end

    subgraph EVAL["Evaluation (separate store)"]
        EC["Enterprise corpus<br/>eval/corpus/enterprise"] --> EE["Embedder + Qdrant<br/>kb_chunks_eval"]
        EQ["30 QA gold set<br/>eval/questions.jsonl"] --> ER["run_eval.py<br/>Recall@K / MRR"]
        EE --> ER
        ER --> EJ["eval/results/*.json"]
    end
```

### 组件说明

| 模块 | 文件 | 已实现职责 |
|---|---|---|
| Loader | `dream_rag/ingestion/loader.py` | PDF（PyMuPDF）、Markdown（按 `# ` 标题分节）、TXT 解析；分块读取计算 sha256；`doc_id = sha[:16]`；保留 `page` / `section` |
| Chunker | `dream_rag/ingestion/chunker.py` | 按段落打包；使用 bge-m3 tokenizer 计 token；`CHUNK_SIZE=400`、`CHUNK_OVERLAP=80`；超长段落二分硬切；按 segment 切块保证 page/section 元数据准确 |
| Embedder | `dream_rag/ingestion/embedder.py` | 本地 `BAAI/bge-m3`，1024 维，L2 归一化，batch=32；查询与文档同一模型 |
| VectorStore | `dream_rag/ingestion/vector_store.py` | Qdrant 本地 path 模式；collection `kb_chunks`；COSINE 距离；payload 保存 chunk/来源/章节/页码/正文；uuid5 幂等点 ID；文档列表与删除 |
| LLM Client | `dream_rag/llm.py` | DeepSeek（OpenAI 兼容 SDK）；`temperature=0.2`、`max_tokens=1024`；返回 prompt/completion token 用量 |
| Prompt | `dream_rag/rag/prompts.py` | 只依据参考资料回答；`[1]` 引用编号；资料不足明确拒答；忽略资料中的指令（基础 prompt injection 防护）；与用户问题同语言回答 |
| Analyzer | `dream_rag/rag/analyzer.py` | 调用 LLM 生成回答；正则提取 `[1]` / `[1,2]` 引用并映射回检索结果元数据 |
| AnswerService | `dream_rag/rag/service.py` | 串联：输入校验 → 会话/用户消息落库 → 检索 → Analyzer → 助手消息落库；无检索结果时降级回答、不调用 LLM |
| Storage | `dream_rag/storage/db.py`、`models.py` | SQLite + SQLAlchemy 2.x；`sessions` / `messages` 表；`session_scope` 事务上下文 |
| CLI | `scripts/ingest.py`、`scripts/ask.py`、`scripts/search.py` | 文档导入、问答、检索验证 |
| Evaluation | `eval/run_eval.py` | 独立评测向量库 `eval/eval_qdrant` / `kb_chunks_eval`；30 题企业知识库 QA 金标；Recall@K / Recall@1 / MRR；结果保存 `eval/results/` |

### 一次问答的数据流

1. 用户问题 → `Embedder.embed_query`（bge-m3，归一化）。
2. `VectorStore.search` 在 Qdrant `kb_chunks` 中取 Top-K（默认 5），可按 `score_threshold` 过滤。
3. 无检索结果：直接返回“知识库中没有检索到相关内容”，不调用 LLM（节省 token、避免无依据回答）。
4. 有结果：`prompts.build_prompt_messages` 将参考资料按 `[1]…[n]` 编号，附来源（文档标题/章节/页码）拼入 user prompt。
5. `DeepSeekClient.chat` 调用 LLM；`Analyzer` 提取回答中的引用编号并映射回 `SearchHit` 元数据。
6. `AnswerService` 将 user/assistant 消息（含 citations JSON）写入 SQLite 的 `sessions` / `messages` 表，返回 `AnswerResult`。

---

## 2. 计划中的架构演进（v0.2–v0.5，尚未实现）

```mermaid
flowchart TB
    subgraph UI["Presentation (planned)"]
        ST["Streamlit UI<br/>knowledge base / chat / approval / Dreaming"]
        API["FastAPI<br/>/ingest /ask /docs<br/>(v0.2)"]
    end

    subgraph ORCH["Orchestration (planned v0.3)"]
        O["Orchestrator<br/>flow / errors / latency / logs"]
        RA["RetrieverAgent<br/>parallel KB + memory retrieval"]
        AA["AnalyzerAgent<br/>answer + citations"]
        O --> RA
        O --> AA
    end

    subgraph MEM["Memory & Dreaming (planned v0.4–v0.5)"]
        MP["MemoryProposal<br/>pending + source_refs + confidence"]
        MEMS[("memories<br/>accepted knowledge")]
        DW["Dreaming worker<br/>cluster / merge / conflict"]
        AP["Human approval<br/>accept / reject / audit"]
        MP --> DW
        DW --> MP
        AP --> MEMS
        MEMS --> RA
    end

    subgraph OBS["Observability (planned)"]
        AR[("agent_runs<br/>latency / tokens / success")]
        AL[("audit_logs<br/>approval / rejection / deletion")]
    end

    ST --> O
    API --> O
    O --> MEM
    O --> AR
    AP --> AL
```

> 以上 v0.2–v0.5 组件为路线图，当前代码尚未实现；README 与简历不得写成已完成。

---

## 3. 关键设计取舍（当前 v0.1）

| 决策 | 选择 | 理由 | 权衡/备选 |
|---|---|---|---|
| 分块 | 段落打包 + token 预算（400）+ overlap 80；超长段二分硬切；按 segment 切 | 避免把句子/论点从中间切断；page/section 元数据准确，引用不指错 | 语义切块更复杂；固定长度更简单但易截断语义 |
| Embedding | 本地 BGE-M3（1024 维，归一化） | 中英韩多语言；本地免费，符合成本预算 | 换模型需重建索引；显存/首次加载成本 |
| 向量库 | Qdrant 本地 path 模式 | 零运维、纯 pip；API 与服务端一致 | 单进程文件锁，不适合并发服务；生产可换 server |
| 检索 | COSINE Top-K=5，支持 score_threshold | 简单可控，便于评测调参 | 暂无 Hybrid/BM25/Rerank（v1.0 评估后按增益再加） |
| 引用 | Prompt 要求 `[1]` 编号 + 正则解析映射回 SearchHit | 回答可追溯到文档/章节/页码，降低幻觉 | 模型可能引用错误编号；需要引用正确率评测（后续） |
| 无结果策略 | 无检索结果不调用 LLM | 省 token、避免无依据回答 | 可考虑低阈值下触发澄清问题 |
| 会话 | SQLite `sessions` / `messages`（含 citations JSON） | 零运维、单文件可演示；为后续 UI/审计打基础 | 并发弱；后续可迁移 PostgreSQL |
| 评测 | 独立 `eval/eval_qdrant`，30 题金标，脚本产数 | 不污染主库；数字可复现；不编造 | 当前语料小（36 块），属于简单基线 |

---

## 4. 当前评审基线（2027-01-02）

- 语料：`eval/corpus/enterprise` 6 篇 / 36 块；题目：`eval/questions.jsonl` 30 题（ko 18 / zh 6 / en 6）
- 配置：chunk 400 / overlap 80 / top_k 5 / threshold None；模型 `BAAI/bge-m3`；Qdrant local
- 结果：**Recall@5 = 100.00%**、**Recall@1 = 96.67%**、**MRR = 0.9833**
- 结果文件：`eval/results/results_2027-01-02_171751_chunk400_overlap80.json`
- 说明：小语料 + 一问对应一节的简单基线；后续扩充跨文档、多跳、同义改写、不可回答题后再比较改进。
