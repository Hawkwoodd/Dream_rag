# DreamRAG 开发日志（DEVLOG）

> 用途：记录每个阶段做了什么、验证结果、遗留问题和下一步。后续辅导 AI 开始任务前可先读本文件了解当前状态。
> 维护方式：每次有实际产出后追加一条，不删除历史记录；指标只写真实运行结果。

---

## 2027-01-02 — 企业知识库评测集、README/架构图、Streamlit 演示页与 Docker

### 1. 企业知识库示例语料 + 30 题评测集（v0.1 基线）

- 新增 `eval/corpus/enterprise/`：6 篇合成企业文档（虚构公司 NovaWorks，产品 NovaDesk；无真实公司/个人信息）：
  - `01_hr_leave_policy.md`（人事/休假）
  - `02_expense_policy.md`（费用/出差）
  - `03_product_manual.md`（产品手册）
  - `04_security_policy.md`（信息安全）
  - `05_it_onboarding.md`（IT 入职）
  - `06_customer_support_faq.md`（客服 FAQ）
  - 每篇 6 个小节，共 36 节。
- 新增 `eval/questions.jsonl`：30 道金标题，语言分布 ko 18 / zh 6 / en 6；每题含 `gold_document`、`gold_section`、参考答案、关键点、难度；已校验所有 gold 文档/章节与语料一致。
- 新增 `eval/run_eval.py`：独立评测向量库 `eval/eval_qdrant` + `kb_chunks_eval` collection；与 `scripts/ingest.py` 一致的 embedding 方式（title + section + text）；计算 Recall@K / Recall@1 / MRR；结果写入 `eval/results/results_<时间>_chunk<...>_overlap<...>.json`。
- 新增 `eval/README.md`：语料/评测集说明、运行命令、指标定义、基线结果、数据真实性说明。

### 2. 实际运行结果（真实，未编造）

运行环境：项目 conda 环境 `Dream_rag`（Python 3.11，依赖已安装，CUDA 可用）

```bash
python eval/run_eval.py --rebuild
```

- 配置：chunk 400 / overlap 80 / top_k 5 / threshold None / 本地 `BAAI/bge-m3` / Qdrant local
- 索引：6 篇文档 → 36 块
- **Recall@5 = 100.00%**（30/30）
- **Recall@1 = 96.67%**（29/30）
- **MRR = 0.9833**
- 分语言：ko 18 题 MRR 1.0000；zh 6 题 MRR 0.9167；en 6 题 MRR 1.0000
- 唯一非 Top-1：q13（中文，gold=`API 및 제한`）排第 2，第 1 为同文档 `요금제` 节
- 结果文件：`eval/results/results_2027-01-02_171751_chunk400_overlap80.json`
- 说明：小语料、一问对应一节的**简单基线**；后续需扩充跨文档、多跳、同义改写、不可回答题再比较改进。

### 3. README 与架构图

- 新增 `README.md`（韩文主 README）与 `README.en.md`（英文版）：项目介绍、当前实现与计划区分、架构图（Mermaid）、项目结构、Quick Start、评测结果、设计取舍、限制、Roadmap、安全说明。
- 新增 `docs/architecture.md`：
  - 当前已实现架构（v0.1）Mermaid 图；
  - 计划中的 v0.2–v0.5 架构演进图（明确标注未实现）；
  - 组件职责表、一次问答的数据流、关键设计取舍表、当前评测基线。
- `.gitignore` 增加 `eval/eval_qdrant/`（评测专用向量库不入库）。

### 4. Streamlit 演示页

- 新增 `app.py`：三标签页
  - **💬 질의응답**：调用 `AnswerService`，显示回答、Citations（文档/章节/页码/score）、检索 Top-K 片段、token 用量、示例问题按钮、新建会话。
  - **📚 지식베이스**：上传 md/txt/pdf 并索引；一键索引 `eval/corpus/enterprise` 6 篇；列出/删除文档。
  - **📊 평가 결과**：读取 `eval/results/` 最新 JSON，显示 Questions / Recall@K / Recall@1 / MRR、按语言表、逐题表。
- 使用 `st.cache_resource` 缓存 Embedder / VectorStore / AnswerService；主知识库沿用 `data/qdrant` 的 `kb_chunks`。
- 验证：使用项目 conda 环境运行 `streamlit.testing.v1.AppTest` 无头加载：
  - `app.py` 语法检查通过
  - `exceptions: 0`
  - 三个 Tab 正常生成；评估指标显示正确（30 / 100.00% / 96.67% / 0.9833）

### 5. Docker / 部署准备

- 新增 `Dockerfile`（`python:3.11-slim`，单独安装 PyTorch CPU 版，安装 `requirements-docker.txt`，暴露 8501，healthcheck）。
- 新增 `requirements-docker.txt`：最小依赖（Streamlit、PyMuPDF、sentence-transformers、qdrant-client、openai、SQLAlchemy、numpy、python-dotenv），避免原始 `requirements.txt` 中本地 file:// 路径导致构建失败。
- 新增 `.dockerignore`：排除 `.env`、`bge-m3/`、`data/`、`eval/eval_qdrant/`、`__pycache__` 等。
- 新增 `docker-compose.yml`：构建镜像、暴露 8501、`env_file: .env`、挂载 `./bge-m3:/app/bge-m3:ro` 与 `./data:/app/data`。
- README 补充 Streamlit 运行与 Docker/Docker Compose 使用说明。
- **未验证**：本机 PATH 中没有 `docker` 命令，未实际执行 `docker build` / `docker compose up`；构建与运行需在有 Docker 的环境验证。

### 6. 本次新增/修改文件清单

```text
eval/
├─ corpus/enterprise/*.md          (6 篇新增)
├─ questions.jsonl                 (新增 30 题)
├─ run_eval.py                     (新增)
├─ README.md                       (新增)
└─ results/results_2027-01-02_171751_chunk400_overlap80.json (运行生成)

app.py                             (新增 Streamlit 演示页)
Dockerfile                         (新增)
requirements-docker.txt            (新增)
docker-compose.yml                 (新增)
.dockerignore                      (新增)
README.md / README.en.md           (新增/更新)
docs/architecture.md               (新增)
docs/DEVLOG.md                     (本文件，新增)
.gitignore                         (增加 eval/eval_qdrant/)
```

### 7. 演示脚本与自动录屏

- 新增 `docs/demo_script_3min.md`（精简版 3 分钟分镜脚本 + 中文旁白 + 操作清单）。
- 使用 Playwright + Microsoft Edge headless 录制 Streamlit 演示页，输出 `docs/demo/dreamrag_demo.mp4`：
  - 时长 1:44，1440×900，静音（可后续配旁白），2.1MB；
  - 流程：开场 → 知识库 6 篇企业文档 → Q1 韩文问答（年假，显示 citations + 证据展开）→ Q5 英文问答（显示多语言检索 + citations）→ 评价结果页（30 / 100.00% / 96.67% / 0.9833）。
- 录屏前将主知识库旧天气文档的 `data/qdrant` 备份到 `data/qdrant_backup_weather_20270102/`，主库重新导入 `eval/corpus/enterprise`（6 篇 / 36 块）。
- 录制脚本临时放在 `.demo_tools/`（非项目依赖）；未提交到仓库。

### 8. 下一步

- [x] 录 3 分钟演示视频（静音自动录屏版 1:44 已生成；可按脚本配旁白/加字幕）
- [ ] 在有 Docker 的环境验证 `docker compose up --build`
- [ ] 扩充更难评测集（跨文档、多跳、同义改写、不可回答题）
- [ ] v0.2：FastAPI（`/ingest`、`/ask`、`/docs`）+ 韩文语料/韩文提问评测
- [ ] v0.3：最小多 Agent（RetrieverAgent / AnalyzerAgent / Orchestrator + `agent_runs`）
- [ ] v0.4：MemoryProposal + 记忆检索注入 + 审批页面
- [ ] v0.5：Dreaming 最小闭环 + 记忆 A/B 评测

---

## 历史里程碑（项目早期，按已有文档/仓库记录整理）

- **2026-12-26**：`docs/requirements-v1.0.md` 需求定稿；确定企业知识库/RAG + Dreaming 记忆闭环方向；13 周计划；技术选型（Python 3.11、BGE-M3、Qdrant 本地、DeepSeek、SQLite/SQLAlchemy、Streamlit）。
- **2026-12 下旬**：完成基础 RAG 链路（W0–W2）：`loader.py`（PDF/MD/TXT、sha256）、`chunker.py`（400/80、二分硬切）、`embedder.py`（BGE-M3）、`vector_store.py`（Qdrant 本地）、`prompts.py` / `analyzer.py`（引用回答）、`llm.py`（DeepSeek）、`storage/db.py` + `models.py`（sessions/messages）、`rag/service.py` 与 CLI（ingest/search/ask）。
- **2027-01-02**：按红蓝队复审调整作品集定位（**企业知识库/RAG 为主，教育知识产品为辅**）；新增 `docs/作品集定位与学习路线.md`、`docs/就业导向建议书.md`；确立 v0.1–v1.0 里程碑。
- **2027-01-02**：本日完成企业知识库评测集、README/架构图、Streamlit 演示页与 Docker 配置（见上）。

---

## 记录模板（以后追加）

```markdown
## YYYY-MM-DD — <阶段/主题>

### 完成内容
- ...

### 验证/运行结果
- 命令：
- 结果：

### 遇到的问题与处理
- ...

### 下一步
- [ ] ...
```
