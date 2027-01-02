"""DreamRAG Streamlit 데모 앱.

기능:
- 지식베이스: 파일 업로드(md/txt/pdf), 예시 기업 문서 6편 인덱싱, 문서 목록/삭제
- 질의응답: 검색 → 출처 인용 답변, 검색 결과(score/section) 확인, 세션 이어가기
- 평가 결과: eval/results/ 최신 JSON 요약 표시

실행:
    streamlit run app.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dream_rag import config
from dream_rag.ingestion.chunker import chunk_segments
from dream_rag.ingestion.embedder import Embedder
from dream_rag.ingestion.loader import load_document
from dream_rag.ingestion.vector_store import VectorStore
from dream_rag.rag.service import AnswerService

EXAMPLE_CORPUS_DIR = ROOT / "eval" / "corpus" / "enterprise"
QUESTIONS_PATH = ROOT / "eval" / "questions.jsonl"
RESULTS_DIR = ROOT / "eval" / "results"
UPLOAD_DIR = config.DATA_DIR / "uploads"
SUPPORTED_SUFFIXES = {".md", ".txt", ".pdf"}

st.set_page_config(
    page_title="DreamRAG — 기업 지식베이스 Q&A",
    page_icon="📚",
    layout="wide",
)


# ----------------------------- cached resources -----------------------------

@st.cache_resource
def get_embedder() -> Embedder:
    return Embedder()


@st.cache_resource
def get_store() -> VectorStore:
    return VectorStore()


@st.cache_resource
def get_service() -> AnswerService:
    return AnswerService(embedder=get_embedder(), store=get_store())


# ----------------------------- helpers -----------------------------

def ingest_path(path: Path) -> tuple[str, int]:
    """Ingest one document into the main KB. Returns (status, chunk_count)."""
    embedder = get_embedder()
    store = get_store()
    doc = load_document(path)
    if not doc.segments:
        return "empty", 0
    if store.has_document(doc.sha256):
        return "duplicate", 0
    chunks = chunk_segments(
        doc.segments,
        embedder.tokenizer,
        max_tokens=config.CHUNK_SIZE,
        overlap_tokens=config.CHUNK_OVERLAP,
    )
    if not chunks:
        return "empty", 0
    embedding_texts = [
        "\n".join(part for part in (doc.title, c.section, c.text) if part)
        for c in chunks
    ]
    vectors = embedder.embed_texts(embedding_texts)
    count = store.upsert_chunks(doc, chunks, vectors)
    return "ok", count


def load_sample_questions(limit: int = 6) -> list[str]:
    if not QUESTIONS_PATH.exists():
        return []
    questions: list[str] = []
    with QUESTIONS_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
                questions.append(item["question"])
            except Exception:
                continue
            if len(questions) >= limit:
                break
    return questions


def latest_eval_result() -> tuple[Path | None, dict | None]:
    if not RESULTS_DIR.exists():
        return None, None
    files = sorted(RESULTS_DIR.glob("results_*.json"), reverse=True)
    if not files:
        return None, None
    path = files[0]
    try:
        return path, json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return path, None


def ask_question(question: str) -> None:
    """Call AnswerService and append the exchange to session_state."""
    question = question.strip()
    if not question:
        return
    with st.spinner("검색 및 답변 생성 중 ..."):
        try:
            service = get_service()
            result = service.answer(question, session_id=st.session_state.get("session_id"))
        except Exception as exc:  # noqa: BLE001 - show friendly error in demo UI
            st.error(f"답변 생성 실패: {type(exc).__name__}: {exc}")
            return

    st.session_state["session_id"] = result.session_id
    messages = st.session_state.setdefault("messages", [])
    messages.append({"role": "user", "content": question})
    messages.append(
        {
            "role": "assistant",
            "content": result.answer,
            "citations": result.citations,
            "hits": [
                {
                    "rank": i,
                    "score": round(float(h.score), 4),
                    "title": h.title,
                    "section": h.section,
                    "page": h.page,
                    "chunk_index": h.chunk_index,
                    "text": h.text,
                }
                for i, h in enumerate(result.hits, start=1)
            ],
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
        }
    )


# ----------------------------- sidebar -----------------------------

with st.sidebar:
    st.title("📚 DreamRAG")
    st.caption("기업 지식베이스 RAG 데모")
    st.markdown(
        "- **검색**: BGE-M3 + Qdrant (local)\n"
        "- **생성**: DeepSeek API\n"
        "- **답변**: 출처 인용 `[1]`, `[2]`\n"
        "- **저장**: SQLite 세션/메시지"
    )
    st.divider()
    if st.button("🆕 새 대화 시작", use_container_width=True):
        st.session_state["session_id"] = None
        st.session_state["messages"] = []
        st.session_state.pop("pending_question", None)
        st.rerun()
    st.caption(f"현재 세션 ID: {st.session_state.get('session_id') or '없음'}")
    st.caption(f"chunk={config.CHUNK_SIZE} / overlap={config.CHUNK_OVERLAP} / top_k={config.RETRIEVAL_TOP_K}")
    st.caption("데이터: NovaWorks 합성 예시 문서 (실제 기업 정보 아님)")

if "messages" not in st.session_state:
    st.session_state["messages"] = []
if "session_id" not in st.session_state:
    st.session_state["session_id"] = None

st.title("DreamRAG — 기업 지식베이스 Q&A")
st.caption("문서를 업로드하고 질문하면, 검색 결과를 근거로 출처 인용 답변을 생성합니다.")

tab_chat, tab_kb, tab_eval = st.tabs(["💬 질의응답", "📚 지식베이스", "📊 평가 결과"])

# ----------------------------- Chat tab -----------------------------
with tab_chat:
    # handle pending question from sample buttons
    pending = st.session_state.pop("pending_question", None)
    if pending:
        ask_question(pending)

    # render chat history
    for msg in st.session_state["messages"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                citations = msg.get("citations") or []
                if citations:
                    st.markdown("**출처 (Citations)**")
                    for c in citations:
                        loc = f"[{c.get('index')}] 《{c.get('title')}》"
                        if c.get("section"):
                            loc += f" — {c.get('section')}"
                        if c.get("page") is not None:
                            loc += f" (p.{c.get('page')})"
                        st.markdown(f"- {loc} · score={c.get('score', 0):.4f}")
                hits = msg.get("hits") or []
                if hits:
                    with st.expander("🔎 검색된 근거 문서 보기"):
                        for h in hits:
                            st.markdown(
                                f"**[{h['rank']}] {h['title']} / {h.get('section') or '-'}** "
                                f"(score={h['score']}, chunk={h['chunk_index']})"
                            )
                            st.caption(" ".join(h["text"].split())[:500])
                            st.divider()
                if msg.get("prompt_tokens") or msg.get("completion_tokens"):
                    st.caption(
                        f"tokens: prompt={msg.get('prompt_tokens', 0)}, "
                        f"completion={msg.get('completion_tokens', 0)}"
                    )

    st.divider()
    st.markdown("**예시 질문**")
    sample_questions = load_sample_questions()
    if sample_questions:
        cols = st.columns(2)
        for i, q in enumerate(sample_questions):
            with cols[i % 2]:
                if st.button(f"Q{i + 1}. {q}", key=f"sample_q_{i}", use_container_width=True):
                    st.session_state["pending_question"] = q
                    st.rerun()

    prompt = st.chat_input("기업 지식베이스에 질문을 입력하세요 ...")
    if prompt:
        ask_question(prompt)
        st.rerun()

# ----------------------------- KB tab -----------------------------
with tab_kb:
    st.subheader("지식베이스 관리")
    st.caption(
        "메인 지식베이스(collection: kb_chunks)에 문서를 추가합니다. "
        "기존 테스트 문서가 있으면 함께 검색될 수 있습니다."
    )

    col1, col2 = st.columns([1.2, 1])
    with col1:
        uploaded_files = st.file_uploader(
            "문서 업로드 (.md / .txt / .pdf)",
            type=["md", "txt", "pdf"],
            accept_multiple_files=True,
            key="uploader",
        )
        if st.button("⬆️ 업로드 및 인덱싱", disabled=not uploaded_files, use_container_width=True):
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            ok_count = 0
            for uploaded in uploaded_files or []:
                safe_name = Path(uploaded.name).name
                dest = UPLOAD_DIR / safe_name
                dest.write_bytes(uploaded.getvalue())
                try:
                    status, count = ingest_path(dest)
                except Exception as exc:  # noqa: BLE001
                    st.error(f"{safe_name}: {type(exc).__name__}: {exc}")
                    continue
                if status == "ok":
                    ok_count += 1
                    st.success(f"{safe_name}: {count}개 청크 인덱싱 완료")
                elif status == "duplicate":
                    st.info(f"{safe_name}: 이미 인덱싱된 문서입니다 (sha256 동일)")
                else:
                    st.warning(f"{safe_name}: 내용이 비어 있어 건너뜀")
            if ok_count:
                st.rerun()
    with col2:
        st.markdown("**예시 기업 문서**")
        st.caption(f"`eval/corpus/enterprise` (6편, NovaWorks 합성 데이터)")
        if st.button("📥 예시 기업 문서 6편 인덱싱", use_container_width=True):
            if not EXAMPLE_CORPUS_DIR.exists():
                st.error(f"예시 문서 폴더가 없습니다: {EXAMPLE_CORPUS_DIR}")
            else:
                ok_count = 0
                for path in sorted(EXAMPLE_CORPUS_DIR.glob("*.md")):
                    try:
                        status, count = ingest_path(path)
                    except Exception as exc:  # noqa: BLE001
                        st.error(f"{path.name}: {type(exc).__name__}: {exc}")
                        continue
                    if status == "ok":
                        ok_count += 1
                        st.success(f"{path.name}: {count}개 청크 인덱싱")
                    elif status == "duplicate":
                        st.info(f"{path.name}: 이미 인덱싱됨")
                if ok_count:
                    st.rerun()

    st.divider()
    st.markdown("**현재 지식베이스 문서 목록**")
    try:
        store = get_store()
        docs = store.list_documents()
    except Exception as exc:  # noqa: BLE001
        st.error(f"지식베이스 읽기 실패: {type(exc).__name__}: {exc}")
        docs = []

    if not docs:
        st.info("지식베이스가 비어 있습니다. 파일을 업로드하거나 예시 기업 문서를 인덱싱하세요.")
    else:
        table_rows = [
            {
                "title": d.get("title", ""),
                "document_id": d.get("document_id", ""),
                "source_path": d.get("source_path", ""),
            }
            for d in docs
        ]
        st.table(table_rows)
        options = {f"{d.get('title')} ({d.get('document_id')})": d.get("document_id") for d in docs}
        selected = st.selectbox("삭제할 문서 선택", list(options.keys()))
        if st.button("🗑️ 선택 문서 삭제", type="secondary"):
            doc_id = options.get(selected)
            if doc_id:
                store.delete_document(doc_id)
                st.success(f"삭제 완료: {selected}")
                st.rerun()

# ----------------------------- Eval tab -----------------------------
with tab_eval:
    st.subheader("최신 검색 평가 결과")
    eval_path, report = latest_eval_result()
    if report is None:
        st.info("평가 결과 파일이 없습니다. `python eval/run_eval.py --rebuild` 를 먼저 실행하세요.")
    else:
        st.caption(f"결과 파일: `{eval_path.relative_to(ROOT) if eval_path else '-'}`")
        summary = report.get("summary", {})
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Questions", summary.get("n", "-"))
        c2.metric("Recall@K", f"{summary.get('recall_at_k', 0) * 100:.2f}%")
        c3.metric("Recall@1", f"{summary.get('recall_at_1', 0) * 100:.2f}%")
        c4.metric("MRR", f"{summary.get('mrr', 0):.4f}")

        st.markdown("**언어별 결과**")
        lang_rows = []
        for lang, bucket in (report.get("by_language") or {}).items():
            lang_rows.append(
                {
                    "language": lang,
                    "n": bucket.get("n"),
                    "Recall@K": f"{bucket.get('recall_at_k', 0) * 100:.2f}%",
                    "MRR": f"{bucket.get('mrr', 0):.4f}",
                }
            )
        st.table(lang_rows)

        st.markdown("**문항별 결과**")
        q_rows = []
        for r in report.get("results", []):
            q_rows.append(
                {
                    "id": r.get("id"),
                    "lang": r.get("language"),
                    "rank": r.get("rank"),
                    "hit@K": "✅" if r.get("recall_at_k") else "❌",
                    "question": r.get("question", "")[:70],
                }
            )
        st.table(q_rows)
        meta = report.get("meta", {})
        st.caption(
            f"설정: chunk={meta.get('max_tokens')} / overlap={meta.get('overlap')} / "
            f"model={meta.get('model')} / date={meta.get('date')}"
        )
        st.caption(
            "주의: 작은 합성 코퍼스(36청크) 기반 단순 베이스라인입니다. "
            "교차 문서/멀티홉/동의어/답변 불가 질문으로 확장 예정."
        )
