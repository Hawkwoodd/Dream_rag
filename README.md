# DreamRAG

> **기업 지식베이스를 위한 RAG 질의응답 시스템** — 문서를 검색 가능한 지식으로 만들고, 출처가 있는 답변과 평가 가능한 품질을 제공합니다.
>
> 한국어 | [English](README.en.md)

---

## 1. 소개 (Overview)

DreamRAG는 기업 지식베이스(Enterprise Knowledge Base)를 위한 RAG(Retrieval-Augmented Generation) 프로젝트입니다.
기업의 정책 문서, 제품 매뉴얼, FAQ, 업무 문서를 파싱·청킹·임베딩하여 벡터 검색하고, 검색 결과를 근거로 **출처 인용이 포함된 답변**을 생성합니다.

- **현재 상태**: v0.1 베이스 — 문서 인제스트, 검색, 인용 답변, 세션 저장, 기업 지식베이스 30문항 검색 평가, **Streamlit 데모(질의응답/지식베이스/평가 결과)**, 데모 영상/스크립트
- **진행 중 / 로드맵**: FastAPI, 멀티 에이전트, 후보 기억(MemoryProposal), 오프라인 Dreaming, 사람의 승인(Human-in-the-loop) UI
- 프로젝트 방향: [docs/作品集定位与学习路线.md](docs/作品集定位与学习路线.md) · 아키텍처: [docs/architecture.md](docs/architecture.md)

---

## 2. 해결하려는 문제

기업 지식베이스의 전형적인 문제:

- 문서가 PDF/Markdown/TXT 등 여러 형식으로 흩어져 찾기 어렵다.
- 검색 결과가 있어도 **어떤 문서/섹션/페이지를 근거로 한 답변인지** 확인하기 어렵다.
- LLM이 문서에 없는 내용을 그럴듯하게 지어낼 수 있다.
- 대화에서 얻은 지식을 어떻게 안전하게 기억하고 갱신할지 관리하기 어렵다.

DreamRAG의 접근:

1. 문서 파싱 + 중복 제거(sha256) + 섹션/페이지 메타데이터 유지
2. 토큰 예산 기반 청킹(chunk 400 / overlap 80) → BGE-M3 임베딩 → Qdrant 검색
3. 검색 결과를 `[1]`, `[2]` 번호와 함께 프롬프트에 넣고 **출처 인용 답변** 생성
4. 질문/답변/인용을 SQLite에 세션 단위로 저장
5. (로드맵) 후보 기억 → 오프라인 Dreaming 병합 → 사람 승인 → 공식 기억 반영

---

## 3. 아키텍처 (현재 v0.1)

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

자세한 컴포넌트 설명, 데이터 흐름, 설계 선택, v0.2–v0.5 로드맵 다이어그램은 **[docs/architecture.md](docs/architecture.md)** 를 참고하세요.

> v0.2 이후(FastAPI, 멀티 에이전트, 기억, Dreaming, 승인 UI)는 **아직 구현되지 않은 로드맵**입니다. 현재 데모의 Streamlit UI는 v0.1 범위(질의응답/지식베이스/평가 결과)만 포함합니다.

---

## 4. 주요 기능 (현재 구현)

- [x] PDF(PyMuPDF) / Markdown(`# ` 제목 기준 섹션) / TXT 문서 파싱
- [x] sha256 기반 문서 중복 제거, `doc_id = sha[:16]`
- [x] bge-m3 tokenizer 기준 청킹: `CHUNK_SIZE=400`, `CHUNK_OVERLAP=80`, 초과 문단은 이진 분할로 강제 분할
- [x] 로컬 `BAAI/bge-m3` 임베딩(1024차원, L2 정규화)
- [x] Qdrant 로컬 모드 벡터 검색(Top-K, score threshold, payload)
- [x] DeepSeek API 기반 답변 생성 + `[1]`/`[1,2]` 인용 파싱·출처 매핑
- [x] 검색 결과 없을 때 LLM 호출 없이 안내 응답
- [x] SQLite + SQLAlchemy 2.x 세션/메시지 저장(인용 JSON 포함)
- [x] 기업 지식베이스 30문항 평가 스크립트(Recall@K / MRR)

---

## 5. 프로젝트 구조

```text
dream-rag/
├─ dream_rag/
│  ├─ config.py                  # 경로, chunk/top-k, DeepSeek 설정
│  ├─ llm.py                     # DeepSeekClient (OpenAI 호환 SDK)
│  ├─ ingestion/
│  │  ├─ loader.py               # PDF/MD/TXT 파싱, sha256, doc_id
│  │  ├─ chunker.py              # 문단 패킹, 400/80, 이진 강제 분할
│  │  ├─ embedder.py             # bge-m3 임베딩
│  │  └─ vector_store.py         # Qdrant 로컬 래퍼
│  ├─ rag/
│  │  ├─ prompts.py              # 시스템 프롬프트 + 번호 매긴 참고자료
│  │  ├─ analyzer.py             # LLM 답변 + 인용 추출
│  │  └─ service.py              # 검색→프롬프트→답변→저장 오케스트레이션
│  └─ storage/
│     ├─ db.py                   # SQLite 엔진/세션/메시지 CRUD
│     └─ models.py               # SQLAlchemy 모델
├─ scripts/
│  ├─ ingest.py                  # 문서 인제스트 CLI
│  ├─ search.py                  # 벡터 검색 CLI
│  └─ ask.py                     # 질의응답 CLI
├─ eval/
│  ├─ corpus/enterprise/         # 기업 지식베이스 예시 문서 6편 (합성 데이터)
│  ├─ questions.jsonl            # 30문항 골드 평가셋 (ko/zh/en)
│  ├─ run_eval.py                # 검색 평가 스크립트
│  ├─ results/                   # 실제 실행 결과 JSON
│  └─ README.md                  # 평가셋/지표 설명
├─ docs/
│  ├─ architecture.md            # 아키텍처 다이어그램/컴포넌트/설계 선택
│  ├─ requirements-v1.0.md       # 요구사항/13주 계획
│  ├─ 就业导向建议书.md          # 취업 관점 기술 지도/면접 질문
│  └─ 作品集定位与学习路线.md    # 포트폴리오 포지셔닝/학습 로드맵
├─ app.py                       # Streamlit 데모 UI
├─ requirements.txt
├─ requirements-docker.txt      # Docker/Streamlit 최소 의존성
├─ Dockerfile
├─ docker-compose.yml
├─ .dockerignore
├─ README.en.md
└─ README.md
```

---

## 6. 빠른 시작 (Quick Start)

### 요구 사항

- Python 3.11 (conda 환경 권장)
- 로컬 임베딩 모델 `BAAI/bge-m3` (`bge-m3/` 디렉터리에 다운로드)
- DeepSeek API 키 (`.env` 파일, 저장소에 커밋하지 않음)

### 설치

```bash
conda create -n dream-rag python=3.11 -y
conda activate dream-rag
pip install -r requirements.txt
```

프로젝트 루트 `bge-m3/` 디렉터리에 모델을 배치하고, `.env` 파일을 만듭니다:

```dotenv
DEEPSEEK_API_KEY=your_api_key_here
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-flash
```

### 기업 지식베이스 예시 문서 인제스트

```bash
# 기업 지식베이스 예시 코퍼스(eval/corpus/enterprise)를 메인 지식베이스에 적재
python scripts/ingest.py eval/corpus/enterprise

# 검색 확인
python scripts/search.py "연차휴가는 며칠인가요?" --top-k 5

# 인용 포함 질의응답
python scripts/ask.py "연차휴가는 며칠인가요?" --show-context
```

> 참고: 이전 테스트 문서가 `data/qdrant`에 남아 있다면 예시 문서와 섞일 수 있습니다. 깨끗한 데모를 위해 `data/qdrant`를 백업/삭제한 뒤 인제스트하세요. (평가 스크립트는 별도의 `eval/eval_qdrant`를 사용하므로 메인 지식베이스에 영향을 주지 않습니다.)

### 검색 평가 실행

```bash
python eval/run_eval.py --rebuild
```

### Streamlit 데모 실행

```bash
streamlit run app.py
# 브라우저에서 http://localhost:8501 접속
```

데모 페이지 기능:
- **질의응답**: 질문 입력 → 검색 근거·출처 인용·토큰 사용량 표시, 예시 질문 버튼
- **지식베이스**: md/txt/pdf 업로드 후 인덱싱, 예시 기업 문서 6편 인덱싱, 문서 목록/삭제
- **평가 결과**: 최신 `eval/results/results_*.json` 의 Recall@K / Recall@1 / MRR 및 문항별 결과 표시

### Docker / Docker Compose 실행

이미지에는 `bge-m3` 가중치(약 2.2GB), `.env`, `data/` 를 포함하지 않습니다. 런타임에 마운트하세요.

```bash
# 방법 1: docker compose (권장)
docker compose up --build

# 방법 2: docker build + run
docker build -t dream-rag .
docker run --rm -p 8501:8501 --env-file .env \
  -v "${PWD}/bge-m3:/app/bge-m3:ro" \
  -v "${PWD}/data:/app/data" \
  dream-rag
```

접속: http://localhost:8501
- `./bge-m3` 를 `/app/bge-m3` 로 읽기 전용 마운트
- `./data` 를 `/app/data` 로 마운트해 Qdrant/SQLite 유지
- `.env` 는 `docker compose` 의 `env_file` 또는 `--env-file` 로 주입 (이미지에 포함되지 않음)

---

## 7. 평가 결과 (2027-01-02 기준 실제 실행)

- 코퍼스: 기업 지식베이스 합성 문서 6편 (36개 섹션 → 36 청크)
- 평가셋: 30문항 (한국어 18 / 중국어 6 / 영어 6), `eval/questions.jsonl`
- 설정: `chunk 400 / overlap 80 / top_k 5 / threshold None`, `BAAI/bge-m3`, Qdrant local

| 지표 | 전체 (30) | ko (18) | zh (6) | en (6) |
|---|---|---|---|---|
| Recall@5 | **100.00%** | 100.00% | 100.00% | 100.00% |
| Recall@1 | **96.67%** | 100.00% | 83.33% | 100.00% |
| MRR | **0.9833** | 1.0000 | 0.9167 | 1.0000 |

- 결과 파일: `eval/results/results_2027-01-02_171751_chunk400_overlap80.json`
- 유일한 비-Top1 사례: q13(중국어, gold=`API 및 제한`)이 2위, 1위는 같은 문서의 `요금제` 섹션
- **주의**: 작은 코퍼스 + 질문 1개가 섹션 1개에 대응하는 **단순 베이스라인**입니다. 이후 교차 문서, 멀티홉, 동의어 바꿔쓰기, 답변 불가 질문 등을 추가해 더 어려운 평가로 확장해야 합니다.

자세한 내용과 실행 방법: [eval/README.md](eval/README.md)

---

## 8. 설계 선택 요약

| 결정 | 선택 | 이유 |
|---|---|---|
| 청킹 | 문단 단위 패킹, 400 tokens / 80 overlap, 섹션·페이지 메타데이터 유지 | 문장/논점이 중간에 잘리지 않고, 출처 추적이 정확해짐 |
| 임베딩 | 로컬 `BAAI/bge-m3` (1024차원, 정규화) | 한·중·영 다국어 지원, 로컬 무료 추론 |
| 벡터 저장소 | Qdrant 로컬 path 모드 | 설치/운영 부담 최소, 서버 모드와 API 호환 |
| 검색 | COSINE Top-K=5, 선택적 score threshold | 단순하고 평가/튜닝이 쉬움 |
| 인용 | 프롬프트 `[1]` 번호 + 정규식 파싱 → `SearchHit` 메타데이터 매핑 | 답변 근거를 문서/섹션/페이지까지 추적 가능 |
| 무검색 결과 | LLM 호출 없이 안내 응답 | 토큰 절약, 근거 없는 답변 방지 |
| 세션 저장 | SQLite `sessions` / `messages` (citations JSON) | 제로 운영, 추후 UI/감사 로그 기반 |

---

## 9. 알려진 한계 (Limitations)

- 현재는 CLI만 제공하며 UI/FastAPI는 아직 없습니다(로드맵).
- Qdrant 로컬 모드는 단일 프로세스 파일 락 제약이 있어 동시 요청 서비스에 적합하지 않습니다.
- 검색은 벡터 검색만 사용합니다(Hybrid/BM25/Rerank 미구현; v1.0에서 필요 시 평가 후 추가).
- 멀티턴 대화에서 이전 질문을 이용한 질의 재작성(query rewrite)은 아직 없습니다.
- 현재 평가 코퍼스가 작아(36 청크) Recall@5 100%는 낙관적인 베이스라인입니다.
- 기억(Memory) / Dreaming / 승인 / 감사 로그는 아직 구현되지 않았습니다.

---

## 10. 로드맵 (Roadmap)

- **v0.1 (현재)**: README, 검색 평가, 기업 지식베이스 예시 문서/30문항, 배포/Demo 영상 준비
- **v0.2**: FastAPI (`/ingest`, `/ask`, `/docs`) + 한국어 코퍼스/한국어 질문 평가
- **v0.3**: 최소 멀티 에이전트(RetrieverAgent / AnalyzerAgent / Orchestrator) + `agent_runs`
- **v0.4**: MemoryProposal + 기억 검색 주입 + Streamlit 승인 화면
- **v0.5**: Dreaming 최소 루프(클러스터링/병합/충돌/dream_runs) + 기억 A/B 평가
- **v1.0**: Hybrid/Rerank(효과 있을 때), pytest, 보안 사례, MCP/LangGraph 비교, 포트폴리오 문서

---

## 11. 문서

- [Architecture](docs/architecture.md)
- [Development Log](docs/DEVLOG.md)
- [데모 영상](docs/demo/dreamrag_demo.mp4) · [3분 데모 스크립트](docs/demo_script_3min.md)
- [Evaluation](eval/README.md)
- [Requirements v1.0](docs/requirements-v1.0.md)
- [취업 관점 기술 지도/면접 질문](docs/就业导向建议书.md)
- [포트폴리오 포지셔닝/학습 로드맵](docs/作品集定位与学习路线.md)

---

## 12. 데이터/보안 참고

- `eval/corpus/enterprise`의 회사명(NovaWorks), 제품명(NovaDesk), 이메일/전화번호는 모두 **가상의 합성 데이터**입니다.
- `.env`, API 키, `bge-m3/` 모델 가중치, `data/`, `eval/eval_qdrant/`는 Git에 커밋하지 않습니다.
- 평가에 사용한 기업 문서는 모두 공개 가능한 예시 문서이며, 실제 회사/개인 정보가 아닙니다.
