# DreamRAG 需求确认文档 v1.0

- 日期：2026-12-26
- 状态：已与需求方确认（v1.0）
- 需求来源：`D:\Data_storage\Browser_downloade\deep-research-report.md`
- 项目定位：求职作品集 + 实操学习项目（一人开发，导师式带做）

---

## 1. 背景与目标

### 1.1 项目要做什么

构建一个 **具备长期记忆与后台"梦境（Dreaming）"机制的多智能体 RAG 系统**：

> 用户导入文档并提问 → 多个 Agent 协作检索与回答 → 对话中产生"候选记忆提案" → 后台 Dreaming 在离线时回顾提案/日志，做去重、合并、归纳 → **人工审批后**写入正式记忆库 → 后续回答自动带入相关记忆，形成持续改进闭环。

Dreaming 机制目前无开源完整实现（Anthropic 仅以云端研究预览形式提供），因此它是本项目的**核心创新点**，也是简历与面试的主线。

### 1.2 为什么要做（成功标准）

1. **求职竞争力**：形成可公开展示的 GitHub 仓库、架构图、Demo、量化评测报告与面试讲解稿，目标岗位为 RAG AI 应用开发 / Agent 工程师。
2. **实操能力**：从零走通一个 AI 应用项目，覆盖文档切块、Embedding、向量检索、Prompt 工程、多 Agent 编排、数据库设计、后台任务、评测与安全。
3. **理解深度**：每一步能说清"为什么这样设计、优势和劣势、替代方案是什么"。

**不做糊弄式交付**：质量优先于赶工期。

---

## 2. 用户画像与约束

| 项目 | 内容 |
|:--|:--|
| 背景 | 211 院校计算机科学与技术工学硕士，NLP 方向，研究实体关系抽取（论文：*Implicit Relation Extraction with Large Language Models via Implicit Information Augmentation*） |
| 现有基础 | 有简单 RAG 经验；Agent 零经验 |
| 目标岗位 | RAG AI 应用开发 / Agent 工程师 |
| 时间 | 2026-12-26 起；**2027-02 月底为首个可演示版本节点**，可延长 1 个月至 **2027-03 月底**；期间需兼顾韩语课程，每周可投入时间不固定 |
| 预算 | LLM API 总费用 ≤ 200 元人民币 |
| 硬件 | 笔记本 RTX 3080 Ti Laptop 16GB；Miniconda（系统 Python 3.14.7，需新建 3.11 环境） |
| 工具 | 已有 GitHub 账号；未接触过 Docker |
| 学习方式 | 方式 A：先讲原理与设计取舍 → 给带 TODO 的代码骨架 → 用户补核心函数 → 评审；每阶段做理解检查 |

---

## 3. 术语

| 术语 | 含义 |
|:--|:--|
| Working Memory | 当前会话上下文，不持久化 |
| Episodic Memory | 会话级摘要/日志，可带过期时间 |
| Semantic Memory | 经审批后的长期事实/知识，带来源证据 |
| MemoryProposal | 候选记忆提案，需经 Dreaming 整理并由人工审批后才能进入正式记忆库 |
| Dreaming | 后台批处理任务：对 pending 提案去重、聚类、冲突检测、归纳合并，生成新提案 |
| DreamRun | 一次 Dreaming 执行的记录，用于审计与幂等 |
| In-band / Out-of-band | 对话中即时读写 / 离线批量整理 |

---

## 4. 范围

### 4.1 本期范围内（P0 + Dreaming 最小闭环）

1. 文档导入与 RAG（解析、切块、Embedding、向量检索、带引用生成）。
2. 多 Agent 协作：Retriever Agent + Analyzer Agent + 轻量 Orchestrator（并行检索知识库与记忆库）。
3. 会话存储：Session / Message 持久化与 Agent 运行日志。
4. 候选记忆写入：从对话中抽取关键事实写入 MemoryProposal（带来源与时间）。
5. 记忆检索融合：提问时检索已审批的正式记忆并注入上下文。
6. Dreaming 最小闭环：pending 提案 → 相似度聚类 → 合并摘要 → 生成新提案 → 旧提案标记 merged，全程记录 DreamRun。
7. 人工审批：Streamlit 界面批准/拒绝提案，批准后写入正式记忆库并记审计日志。
8. 简单 UI：Streamlit（文档导入、对话、提案审批、触发 Dreaming）。
9. 评测脚本与小型评测集：检索、回答、记忆增益的基础指标。
10. GitHub 公开仓库：英文 README、架构图、运行说明、Demo。

### 4.2 明确不做（Non-goals）

- 多租户、复杂权限体系、企业级监控（Prometheus/Grafana）。
- 微服务拆分、Kubernetes、分布式部署。
- 自研模型训练/Fine-tune。
- 知识图谱/关系抽取增强、工具执行沙箱（代码执行器等）——仅作为面试/博客中的展望。
- 移动端或精美前端。

### 4.3 可选加分项（首个可演示版本之后，按剩余时间取舍）

| 编号 | 内容 | 价值 |
|:--|:--|:--|
| S-1 | 混合检索（BM25/关键词）+ 本地 Reranker | 可量化提升检索指标 |
| S-2 | Verifier Agent | Agent 角色扩展，体现 Critic 模式 |
| S-3 | FastAPI 接口层（UI 通过 HTTP 调用） | 贴合工程岗位 JD |
| S-4 | 冲突检测强化（LLM 判定互斥）+ 版本回滚 | 完善记忆治理 |
| S-5 | Docker / docker-compose 基础 | 部署常识 |
| S-6 | 长期记忆过期/置信度策略 | 记忆生命周期管理 |

---

## 5. 功能需求

### FR-01 文档导入与 RAG（P0）
- 支持上传 `.md` / `.txt` / `.pdf` 文档；计算 `sha256` 去重；解析后按语义/固定长度切块（带重叠），记录来源文档、页码/章节。
- 本地 Embedding 向量化并写入 Qdrant；支持向量 Top-k 检索。
- 验收：导入测试语料，至少 5 个问题能检索到相关片段，并在回答中正确标注来源文档（及页码/章节）。

### FR-02 多 Agent 协作（P0）
- `RetrieverAgent`：并行执行「知识库向量检索」与「记忆库检索」，合并为统一结果对象 `RetrievalResult`。
- `AnalyzerAgent`：接收 `{question, documents, memories}`，调用 DeepSeek 生成含引用的回答，输出 `{answer, citations, tokens}`。
- `Orchestrator`：负责流程编排、异常处理、耗时记录；暂不引入通用 Agent 框架。
- 验收：Agent 运行日志（`agent_runs`）可看到两个 Agent 的执行顺序/耗时/输出摘要；检索与记忆并行执行。

### FR-03 工作内存与会话存储（P0）
- 每次对话对应一个 `session_id`；`messages` 表保存 user/agent 消息、时间戳。
- 验收：数据库中可查到完整对话记录，且与 UI 展示一致。

### FR-04 候选记忆写入（P0）
- 每轮对话后由 LLM 抽取 0~3 条候选事实，写入 `memory_proposals`（content、来源 message_id、初始置信度 0.5、状态 pending）。
- 验收：对话结束后 `memory_proposals` 出现对应记录且 `source_refs` 可回溯到具体消息；抽取结果合理（人工抽查）。

### FR-05 界面（P0）
- Streamlit 页面：① 知识库管理（上传/列表/索引状态）；② 对话（显示回答、引用、命中的记忆）；③ 记忆提案审批；④ 触发 Dreaming 并查看 DreamRun 结果。
- 验收：本地启动后可通过界面完成"上传→提问→查看引用→查看/审批提案→运行 Dreaming"全流程。

### FR-06 记忆检索融合（P1，核心）
- 提问时将问题向量化，检索 `status=accepted` 的正式记忆 Top-k（带相似度阈值），注入 Analyzer prompt。
- 验收：构造"先告诉系统偏好/事实、后续针对性提问"的场景，展示带记忆与不带记忆的回答差异（A/B）。

### FR-07 Dreaming 工作流（P1，核心创新）
- 手动触发（接口/按钮）或定时触发；输入为 `status=pending` 提案（可附带会话日志）。
- 步骤：① 加载 pending 提案；② 按内容 Embedding 相似度聚类（阈值合并）；③ 冲突线索检测（简单规则/LLM）；④ 对簇生成合并摘要与新提案（`kind=merged`，关联来源提案）；⑤ 原提案标记 `merged`，写入 `dream_runs.stats`。
- 幂等：以 `dream_run_id` 批次记录，失败可重试不重复生成。
- 验收：一次运行能对重复/相似的 pending 提案输出合并提案；有 `dream_runs` 记录可查看处理前后数量变化。

### FR-08 人工审批（P1，核心）
- 界面列出 pending 提案，支持批准/拒绝并填写备注。
- 批准 → 写入正式 `memories` 表（记录 source_refs、version，写 audit_log）；拒绝 → 状态更新并保留记录。
- 验收：批准后新记忆出现在记忆列表，且后续提问能检索到；审计日志完整。

### NFR 非功能需求
- **成本**：整个项目 DeepSeek API 调用 ≤ 200 元；Embedding/Reranker 全部本地推理。
- **安全（最小集）**：输入长度与格式校验；写记忆前清洗/校验（防 prompt injection 被固化）；提供删除会话/记忆入口；日志中不打印 API Key。
- **可观测**：记录每步 Agent 耗时与 token 用量到 `agent_runs`。
- **可复现**：评测脚本一键运行，结果保存为 JSON/表格；数据不造假。
- **代码质量**：模块化、类型注解、关键路径单元测试（切块、检索、审批状态机、Dreaming 聚类）。

---

## 6. 技术选型与决策记录

| 领域 | 选型 | 理由 / 优势 | 劣势 / 备选 |
|:--|:--|:--|:--|
| 语言环境 | Python 3.11（新建 conda 环境） | 生态兼容性最好；base 为 3.14 过新 | 需多一步建环境 |
| LLM | DeepSeek API（OpenAI 兼容 SDK） | 已有 Key、价格极低、中文强；200 元预算充足 | 无官方 Embedding 接口 → Embedding 走本地 |
| Embedding | 本地 `BAAI/bge-m3`（中英混合，1024 维），3080Ti 推理 | 免费、支持中英混合语料（中文论文+英文论文） | 首次下载模型约 2GB；备选 `bge-small-zh-v1.5` |
| Reranker（可选 S-1） | 本地 `BAAI/bge-reranker-base` | 免费、可提升排序精度 | 仅加分项，可后置 |
| 向量库 | Qdrant 本地模式（`qdrant-client` 的 path 模式） | 纯 pip 即可，无需服务/Docker；与 Qdrant 服务端 API 一致，后续可平滑迁移 | 单进程文件锁，不适合并发服务；小项目足够 |
| 关系存储 | SQLite + SQLAlchemy 2.x | 零运维、单文件可随仓库演示 | 并发弱；后续可迁移 PostgreSQL+pgvector |
| 编排 | 自研轻量 Orchestrator（数十~百余行，async/显式阶段） | Agent 零基础可把输入输出、并行、异常处理学透；无框架黑盒 | CrewAI 是简历关键词，可后续用对比实验补（S 类） |
| UI | Streamlit | 纯 Python、最快出可用界面 | 非生产级前端；符合"求快" |
| 接口 | 先 Streamlit 直接调用 service 层；FastAPI 作为 S-3 | 减少首版工作量 | 面试前可补 |
| Docker | 暂不用；S-5 可选 | 前期不增加学习负担 | 部署/协作常识，后期补基础命令与 Dockerfile |
| 版本管理 | Git + GitHub 公开仓库；密钥与数据用 `.env`/`.gitignore` 隔离 | 展示提交历史，便于面试官查看 | 需注意不提交密钥与隐私数据 |

**备选架构对比（写入学习笔记/博客）**：CrewAI（上手快、黑盒、依赖较重） vs LangGraph（状态图清晰、学习曲线陡） vs 自研 Orchestrator（透明、可控、代码量小）。本期先自研，掌握概念后再评估是否引入框架做对比。

---

## 7. 总体架构（MVP 为单进程模块化）

```
┌──────────────────────────── Streamlit UI ────────────────────────────┐
│  知识库管理        对话页（答案+引用+命中记忆）      记忆审批页       Dreaming 触发/结果 │
└───────────────────────────────────┬──────────────────────────────────┘
                                    │ (直接调用 service 层)
┌───────────────────────────────────▼──────────────────────────────────┐
│                         Orchestrator（自研）                          │
│   ① RetrieverAgent ──并行──▶ 知识库向量检索(Qdrant)  +  记忆检索(Qdrant)  │
│   ② AnalyzerAgent  ──▶ Prompt 组装(文档片段+记忆+问题) ──▶ DeepSeek API   │
│   ③ 记录 agent_runs / messages                                        │
│   ④ Post-turn MemoryExtractor ──▶ memory_proposals(pending)           │
├──────────────────────────────────────────────────────────────────────┤
│  RAG Pipeline: 文档解析 → 切块 → bge-m3 Embedding → Qdrant(kb_chunks)   │
│  Memory Service: SQLite(SQLAlchemy) + Qdrant(memories) + 审批状态机      │
│  Dreaming Worker(脚本/按钮): 聚类→冲突线索→摘要→合并提案→DreamRun          │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 8. 数据模型（初版）

| 表 | 关键字段 |
|:--|:--|
| `documents` | id, title, source_path, sha256, page_count, created_at |
| `chunks` | id, document_id, chunk_index, text, page, section, token_count（向量存 Qdrant，payload 含 chunk_id/document_id/title/page） |
| `sessions` | id, user_id(default 'local'), started_at, ended_at, title |
| `messages` | id, session_id, role(user/assistant/tool), content, agent_name, created_at |
| `memory_proposals` | id, session_id, kind(extracted/merged), content, source_refs(JSON), confidence, importance, status(pending/merged/accepted/rejected), dream_run_id, created_at, reviewed_at, review_notes |
| `memories` | id, type(semantic/preference/episodic), content, source_refs(JSON), confidence, version, created_at, updated_at, expires_at, is_deleted |
| `dream_runs` | id, triggered_by(manual/schedule), started_at, finished_at, status, stats_json |
| `agent_runs` | id, session_id, agent_name, input_summary, output_summary, success, start_time, end_time, prompt_tokens, completion_tokens |
| `audit_logs` | id, action, entity_type, entity_id, details_json, created_at |
| `feedback`（可选） | id, memory_id, rating, comment, created_at |

Qdrant collections：`kb_chunks`（文档块向量）、`memories`（正式记忆向量）。维度 1024。

---

## 9. 评测方案（初版）

- **评测集**：围绕知识库文档人工编写 25~40 条问答（问题 / 参考答案要点 / 相关文档或片段 gold）。
- **检索指标**：Recall@5、MRR（有 gold chunk 时）。
- **回答指标**：关键点命中率（LLM-as-judge 按评分 rubric 打分）+ 引用正确率（引用是否对应用户要求的来源）。
- **记忆评测**：
  - 记忆召回成功率（已批准记忆能否被后续相似问题检索到）；
  - 有记忆 vs 无记忆 A/B 回答差异（构建 10~15 条"偏好/历史事实"型问题）；
  - Dreaming：合并压缩率（pending 条数 → 合并后条数）、人工审批通过率、重复/矛盾识别抽检。
- **成本**：统计全流程 token 与估算费用。
- 所有结果由脚本生成并存入 `eval/results/`，报告中注明运行日期与配置，**严禁编造数值**。

---

## 10. 学习与开发路线（13 周，2026-12-26 ~ 2027-03-28）

> 节奏：每周固定一次"复盘 + 理解检查"；每周至少一个可演示产出。若某周因韩语课程延误，优先顺延加分项周而非压缩核心周。

| 周 | 日期 | 开发目标 | 知识点（需掌握并能复述） | 验收 |
|:--|:--|:--|:--|:--|
| W0 | 12/26–01/03 | 需求定稿；conda py311 环境；DeepSeek 连通性测试；Git 初始化 | LLM API 调用与 token 计费；RAG 全链路概念；Embedding/余弦相似度 | 环境可跑通一次 API 调用与一次本地 embedding |
| W1 | 01/04–01/10 | 文档解析与切块、bge-m3、Qdrant 写入与 Top-k 检索（CLI） | 切块策略/重叠、向量检索原理、Qdrant payload 过滤 | 10 个查询能召回明显相关片段 |
| W2 | 01/11–01/17 | Prompt 组装、Analyzer 生成带引用回答；Session/Message 落库 | Prompt 结构、上下文拼接、引用溯源、参数(temperature 等) | CLI 问答带正确来源，数据库有会话记录 |
| W3 | 01/18–01/24 | RetrieverAgent / AnalyzerAgent / Orchestrator；agent_runs 日志 | Agent 定义、工具/函数调用思想、并行与错误处理 | 日志可见两 Agent 流程与耗时 |
| W4 | 01/25–01/31 | 候选记忆抽取（MemoryExtractor）写入 proposals | 结构化输出(JSON)、抽取可靠性、为什么不让模型直接写正式记忆 | 对话后出现合理 pending 提案 |
| W5 | 02/01–02/07 | 记忆检索注入 + Streamlit UI（导入/对话/提案/触发 Dreaming 页面） | 记忆注入位置与 token 成本、Streamlit 状态管理 | UI 可完成全流程演示 |
| W6 | 02/08–02/14 | Dreaming 最小闭环：聚类、合并摘要、生成合并提案、DreamRun | 相似度聚类、阈值设计、摘要模型调用、幂等思路 | 运行 Dreaming 能看到合并提案与统计 |
| W7 | 02/15–02/21 | 审批流 + 正式记忆库写入 + 审计日志 + 删除入口 | 状态机、人机协同(HITL) 审批、审计与回滚 | 审批后记忆可被检索、审计完整 |
| W8 | 02/22–02/28 | 评测集（25~40 QA）+ 检索/回答/记忆 A/B 评测脚本 | 评测指标定义、LLM-as-judge 偏差、基线对比 | **首个可演示版本**：指标表+Demo |
| W9 | 03/01–03/07 | Dreaming 评测与消融；S-1 混合检索或 Reranker（加分） | 消融实验、Reranker 原理、Hybrid 检索（BM25+向量） | 评测报告含 Dreaming 前后对比 |
| W10 | 03/08–03/14 | S-2 Verifier Agent 或 S-3 FastAPI；安全加固（注入、校验、脱敏） | Critique 模式、Prompt injection、API 设计 | 安全测试用例通过 |
| W11 | 03/15–03/21 | README（英文）、架构图、Demo 录屏、技术博客/面试讲稿 | 如何讲述项目、STAR 表达、指标解释 | 仓库文档齐备 |
| W12 | 03/22–03/28 | 缓冲周：代码整洁、测试、面试问答演练、最终发布 | 复盘不足与改进方向 | v1.0 发布到 GitHub |

**里程碑**：
- M1（W3 末）：RAG + 多 Agent 问答跑通
- M2（W5 末）：记忆 + UI 可演示
- M3（W8 末，2027-02 月底）：包含 Dreaming 审批闭环的**首个完整可演示版本 + 评测报告**
- M4（W12 末，2027-03 月底）：作品集发布（README/博客/Demo）

---

## 11. 风险与对策

| 风险 | 对策 |
|:--|:--|
| 时间紧张（兼顾韩语课） | 核心周优先；加分项可舍弃；每周末复盘调整下周任务量 |
| Agent 零基础、概念多 | 先手写编排搞懂概念，再了解 CrewAI/LangGraph；每周理解检查 |
| PDF 解析质量差 | 优先用 Markdown/文本版；查看 arXiv HTML；解析失败时降级提示 |
| API 成本超支 | 用 DeepSeek 低价模型 + 限制上下文长度 + 记录 token；Embedding 本地免费 |
| 幻觉/错误记忆固化 | 所有记忆经审批；Dreaming 只生成提案不直接写入 |
| 窗口/依赖问题 | 锁定各库版本到 `requirements.txt`；用 conda py311 |
| 作品集数据造假 | 评测脚本自动产出，注明日期与配置，保留原始结果文件 |

---

## 12. 开放问题（待下一轮补齐）

1. 每周可投入的大致小时数（用于细化每周任务量）。
2. 仓库/项目命名与 GitHub 账号（默认仓库名 `dream-rag`，项目名 **DreamRAG**）。
3. 论文与文献是否能放入公开仓库（版权/保密性）；知识库最终语料清单（建议：你的论文 + 3~5 篇关系抽取公开论文）。
4. DeepSeek API Key 需用户本人在 `dream-rag/.env` 中填写 `DEEPSEEK_API_KEY`（不要发在对话里）。

---

## 13. 变更记录

| 版本 | 日期 | 变更 |
|:--|:--|:--|
| v1.0 | 2026-12-26 | 首版确认：范围 P0 + Dreaming 最小闭环；13 周计划；技术选型定稿 |
