# DreamRAG

> **A RAG question-answering system for enterprise knowledge bases** — turn scattered documents into searchable knowledge with citation-backed answers and reproducible evaluation.
>
> [한국어](README.md) | English

---

## 1. Overview

DreamRAG is a Retrieval-Augmented Generation (RAG) project for **enterprise knowledge bases**.
It parses, chunks, and embeds policy documents, product manuals, FAQs, and internal guides, then retrieves relevant passages and generates answers with source citations.

- **Current status**: v0.1 base — document ingestion, vector search, citation-aware answering, session storage, a 30-question enterprise knowledge-base retrieval evaluation, a **Streamlit demo (Q&A / knowledge base / evaluation results)**, and a demo video/script.
- **In progress / roadmap**: FastAPI, multi-agent orchestration, MemoryProposal, offline Dreaming, human-in-the-loop approval UI, deployment.
- Positioning: [docs/作品集定位与学习路线.md](docs/作品集定位与学习路线.md) · Architecture: [docs/architecture.md](docs/architecture.md)

---

## 2. Problem

Typical enterprise knowledge-base problems:

- Documents are scattered across PDF/Markdown/TXT and are hard to find.
- Even when a search result exists, it is hard to verify **which document/section/page** supports an answer.
- An LLM may fabricate plausible but unsupported answers.
- Knowledge learned in conversations is hard to store, update, and audit safely.

DreamRAG's approach:

1. Parse documents, deduplicate by sha256, preserve section/page metadata.
2. Chunk by token budget (chunk 400 / overlap 80) → BGE-M3 embeddings → Qdrant retrieval.
3. Put retrieved passages into the prompt as numbered references (`[1]`, `[2]`) and generate a **citation-backed answer**.
4. Store questions, answers, and citations in SQLite per session.
5. (Roadmap) Candidate memories → offline Dreaming merge → human approval → accepted memories.

---

## 3. Architecture (current v0.1)

```mermaid
flowchart LR
    subgraph ING["Ingestion (offline)"]
        A["Documents<br/>PDF / Markdown / TXT"] --> B["Loader<br/>PyMuPDF / headings / TXT<br/>sha256 dedupe + doc_id"]
        B --> C["Chunker<br/>paragraph pack + bge-m3 tokenizer<br/>chunk 400 / overlap 80<br/>page & section metadata"]
        C --> D["Embedder<br/>BAAI/bge-m3<br/>1024-dim normalized"]
        D --> E[("Qdrant local<br/>collection: kb_chunks<br/>COSINE + payload")]
    end

    subgraph QA["Question Answering (CLI)"]
        Q["User question"] --> QE["Embedder<br/>embed_query"]
        QE --> S["VectorStore.search<br/>Top-K=5 + optional threshold"]
        E --> S
        S --> P["Prompt builder<br/>numbered references"]
        P --> L["DeepSeek API<br/>OpenAI-compatible SDK<br/>temperature 0.2"]
        L --> AN["Analyzer<br/>answer + citation parsing"]
        AN --> R["AnswerResult<br/>answer / citations / hits / tokens"]
        R --> DB[("SQLite<br/>sessions / messages")]
        S -->|"no hits"| F["Fallback answer<br/>no LLM call"]
    end
```

For component details, data flow, design decisions, and the planned v0.2–v0.5 roadmap diagram, see **[docs/architecture.md](docs/architecture.md)**.

> v0.2+ components (FastAPI, multi-agent orchestration, memory, Dreaming, approval UI) are **not implemented yet** and are roadmap items only. The current Streamlit demo covers v0.1 scope (Q&A / knowledge base / evaluation results).

---

## 4. Features (currently implemented)

- [x] PDF (PyMuPDF) / Markdown (`# ` headings as sections) / TXT parsing
- [x] sha256-based document deduplication, `doc_id = sha[:16]`
- [x] bge-m3 tokenizer-based chunking: `CHUNK_SIZE=400`, `CHUNK_OVERLAP=80`, binary hard-split for oversized paragraphs
- [x] Local `BAAI/bge-m3` embeddings (1024-dim, L2-normalized)
- [x] Qdrant local vector search (Top-K, score threshold, payload)
- [x] DeepSeek API answer generation with `[1]` / `[1,2]` citation parsing and source mapping
- [x] Fallback answer without calling the LLM when no passage is retrieved
- [x] SQLite + SQLAlchemy 2.x session/message storage (citations stored as JSON)
- [x] 30-question enterprise knowledge-base retrieval evaluation script (Recall@K / MRR)

---

## 5. Project Structure

```text
dream-rag/
├─ dream_rag/
│  ├─ config.py                  # paths, chunk/top-k, DeepSeek settings
│  ├─ llm.py                     # DeepSeekClient (OpenAI-compatible SDK)
│  ├─ ingestion/
│  │  ├─ loader.py               # PDF/MD/TXT parsing, sha256, doc_id
│  │  ├─ chunker.py              # paragraph packing, 400/80, binary hard split
│  │  ├─ embedder.py             # bge-m3 embeddings
│  │  └─ vector_store.py         # Qdrant local wrapper
│  ├─ rag/
│  │  ├─ prompts.py              # system prompt + numbered references
│  │  ├─ analyzer.py             # LLM answer + citation extraction
│  │  └─ service.py              # retrieve → prompt → answer → persist
│  └─ storage/
│     ├─ db.py                   # SQLite engine/session/message CRUD
│     └─ models.py               # SQLAlchemy models
├─ scripts/
│  ├─ ingest.py                  # ingestion CLI
│  ├─ search.py                  # vector search CLI
│  └─ ask.py                     # QA CLI
├─ eval/
│  ├─ corpus/enterprise/         # 6 synthetic enterprise documents
│  ├─ questions.jsonl            # 30 gold QA pairs (ko/zh/en)
│  ├─ run_eval.py                # retrieval evaluation script
│  ├─ results/                   # real evaluation outputs (JSON)
│  └─ README.md                  # evaluation dataset/metrics notes
├─ docs/
│  ├─ architecture.md            # architecture diagrams/components/decisions
│  ├─ requirements-v1.0.md       # requirements / 13-week plan
│  ├─ 就业导向建议书.md          # career-oriented tech map & interview questions
│  └─ 作品集定位与学习路线.md    # portfolio positioning & learning roadmap
├─ app.py                       # Streamlit demo UI
├─ requirements.txt
├─ requirements-docker.txt      # minimal deps for Docker/Streamlit
├─ Dockerfile
├─ docker-compose.yml
├─ .dockerignore
├─ README.en.md
└─ README.md
```

---

## 6. Quick Start

### Requirements

- Python 3.11 (conda environment recommended)
- Local embedding model `BAAI/bge-m3` (placed under `bge-m3/`)
- DeepSeek API key in `.env` (never committed)

### Install

```bash
conda create -n dream-rag python=3.11 -y
conda activate dream-rag
pip install -r requirements.txt
```

Place the model under `bge-m3/` and create `.env`:

```dotenv
DEEPSEEK_API_KEY=your_api_key_here
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-flash
```

### Ingest the enterprise example corpus

```bash
# ingest the enterprise knowledge-base example corpus into the main KB
python scripts/ingest.py eval/corpus/enterprise

# check retrieval
python scripts/search.py "연차휴가는 며칠인가요?" --top-k 5

# ask with citations
python scripts/ask.py "연차휴가는 며칠인가요?" --show-context
```

> Note: if older test documents remain in `data/qdrant`, they will be mixed with the enterprise corpus. For a clean demo, back up/remove `data/qdrant` before ingesting. The evaluation script uses its own `eval/eval_qdrant` and never touches the main KB.

### Run the retrieval evaluation

```bash
python eval/run_eval.py --rebuild
```

### Run the Streamlit demo

```bash
streamlit run app.py
# open http://localhost:8501
```

Demo tabs:
- **Q&A**: ask a question → answer with citations, retrieved passages, token usage, sample-question buttons
- **Knowledge base**: upload md/txt/pdf and ingest, ingest the 6 enterprise example docs, list/delete documents
- **Evaluation**: latest `eval/results/results_*.json` with Recall@K / Recall@1 / MRR and per-question table

### Docker / Docker Compose

The image does **not** include the `bge-m3` weights (~2.2GB), `.env`, or `data/`; mount them at runtime.

```bash
# Option 1: docker compose (recommended)
docker compose up --build

# Option 2: docker build + run
docker build -t dream-rag .
docker run --rm -p 8501:8501 --env-file .env \
  -v "${PWD}/bge-m3:/app/bge-m3:ro" \
  -v "${PWD}/data:/app/data" \
  dream-rag
```

Open http://localhost:8501
- `./bge-m3` is mounted read-only at `/app/bge-m3`
- `./data` is mounted at `/app/data` to persist Qdrant/SQLite
- `.env` is injected via compose `env_file` or `--env-file` (never baked into the image)

---

## 7. Evaluation Results (actual run, 2027-01-02)

- Corpus: 6 synthetic enterprise documents (36 sections → 36 chunks)
- Questions: 30 QA pairs (Korean 18 / Chinese 6 / English 6), `eval/questions.jsonl`
- Config: `chunk 400 / overlap 80 / top_k 5 / threshold None`, `BAAI/bge-m3`, Qdrant local

| Metric | Overall (30) | ko (18) | zh (6) | en (6) |
|---|---|---|---|---|
| Recall@5 | **100.00%** | 100.00% | 100.00% | 100.00% |
| Recall@1 | **96.67%** | 100.00% | 83.33% | 100.00% |
| MRR | **0.9833** | 1.0000 | 0.9167 | 1.0000 |

- Result file: `eval/results/results_2027-01-02_171751_chunk400_overlap80.json`
- Only non-Top1 case: q13 (Chinese, gold=`API 및 제한`) ranked 2nd; 1st was the `요금제` section in the same document.
- **Caveat**: this is a small-corpus, one-question-per-section **simple baseline**. Harder evaluation (cross-document, multi-hop, paraphrase, unanswerable questions) should be added next.

See [eval/README.md](eval/README.md) for details and commands.

---

## 8. Design Decisions

| Decision | Choice | Why |
|---|---|---|
| Chunking | paragraph packing, 400 tokens / 80 overlap, preserve section/page metadata | Avoid cutting sentences/arguments mid-way; accurate source attribution |
| Embedding | local `BAAI/bge-m3` (1024-dim, normalized) | Multilingual (ko/zh/en), free local inference |
| Vector store | Qdrant local path mode | Minimal ops, API-compatible with server mode |
| Retrieval | COSINE Top-K=5, optional score threshold | Simple and easy to evaluate/tune |
| Citations | prompt `[1]` numbering + regex parsing → `SearchHit` metadata | Trace answers to document/section/page |
| No-hit behavior | return fallback answer without calling LLM | Save tokens and avoid unsupported answers |
| Sessions | SQLite `sessions` / `messages` with citations JSON | Zero-ops, foundation for UI/audit later |

---

## 9. Known Limitations

- CLI only; UI/FastAPI not implemented yet (roadmap).
- Qdrant local mode uses a single-process file lock; not suitable for concurrent service deployment.
- Vector search only (no Hybrid/BM25/Rerank yet; evaluate first, then add in v1.0 if beneficial).
- No multi-turn query rewriting yet.
- The evaluation corpus is small (36 chunks), so 100% Recall@5 is an optimistic baseline.
- Memory / Dreaming / approval / audit logs are not implemented yet.

---

## 10. Roadmap

- **v0.1 (current)**: README, retrieval evaluation, enterprise example corpus/30 questions, deployment/demo preparation
- **v0.2**: FastAPI (`/ingest`, `/ask`, `/docs`) + Korean corpus/question evaluation
- **v0.3**: Minimal multi-agent (RetrieverAgent / AnalyzerAgent / Orchestrator) + `agent_runs`
- **v0.4**: MemoryProposal + memory retrieval injection + Streamlit approval screen
- **v0.5**: Minimal Dreaming loop (clustering/merge/conflict/dream_runs) + memory A/B evaluation
- **v1.0**: Hybrid/Rerank (only if beneficial), pytest, security cases, MCP/LangGraph comparison, portfolio docs

---

## 11. Docs

- [Architecture](docs/architecture.md)
- [Development Log](docs/DEVLOG.md)
- [Demo video](docs/demo/dreamrag_demo.mp4) · [3-min demo script](docs/demo_script_3min.md)
- [Evaluation](eval/README.md)
- [Requirements v1.0](docs/requirements-v1.0.md)
- [Career-oriented tech map & interview questions](docs/就业导向建议书.md)
- [Portfolio positioning & learning roadmap](docs/作品集定位与学习路线.md)

---

## 12. Data & Security Notes

- Company name (NovaWorks), product name (NovaDesk), email/phone in `eval/corpus/enterprise` are **fictional synthetic data**.
- Do not commit `.env`, API keys, `bge-m3/` model weights, `data/`, or `eval/eval_qdrant/`.
- All evaluation corpus documents are public-safe synthetic examples; no real company or personal data.
