"""问答服务：串联向量检索 → Prompt → Analyzer → 会话/消息落库。"""
from __future__ import annotations

from dataclasses import dataclass, field

from dream_rag import config
from dream_rag.ingestion.embedder import Embedder
from dream_rag.ingestion.vector_store import SearchHit, VectorStore
from dream_rag.rag.analyzer import AnalyzerAgent
from dream_rag.storage import db as repo


@dataclass
class AnswerResult:
    session_id: int
    question: str
    answer: str
    citations: list[dict] = field(default_factory=list)
    hits: list[SearchHit] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    user_message_id: int | None = None
    assistant_message_id: int | None = None


class AnswerService:
    """CLI 与后续 UI 共用的问答入口。"""

    def __init__(
        self,
        embedder: Embedder | None = None,
        store: VectorStore | None = None,
        analyzer: AnalyzerAgent | None = None,
    ) -> None:
        self.embedder = embedder or Embedder()
        self.store = store or VectorStore()
        self.analyzer = analyzer or AnalyzerAgent()
        repo.init_db()  # 确保数据库和数据表已创建

    def close(self) -> None:
        self.store.close()

    def __enter__(self) -> "AnswerService":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def answer(
        self,
        question: str,
        *,
        session_id: int | None = None,
        top_k: int = config.RETRIEVAL_TOP_K,
        score_threshold: float | None = None,
    ) -> AnswerResult:
        question = question.strip()
        if not question:
            raise ValueError("问题不能为空")
        if len(question) > config.MAX_QUESTION_CHARS:
            raise ValueError(
                f"问题过长：最多 {config.MAX_QUESTION_CHARS} 个字符，当前 {len(question)} 个"
            )
        if top_k <= 0:
            raise ValueError("top_k 必须大于 0")

        # 1. 创建或读取会话，并保存用户消息
        with repo.session_scope() as db:
            if session_id is None:
                chat_session = repo.create_session(db, title=question[:80])
                sid = chat_session.id
            else:
                chat_session = repo.get_session(db, session_id)
                if chat_session is None:
                    raise ValueError(f"会话不存在: {session_id}")
                sid = chat_session.id
            user_message = repo.add_message(db, sid, "user", question)
            user_message_id = user_message.id

        # 2. 检索知识库
        query_vector = self.embedder.embed_query(question)
        hits = self.store.search(
            query_vector,
            top_k=top_k,
            score_threshold=score_threshold,
        )

        # 3. 生成回答（无检索结果时不调用 LLM，节省 token）
        if hits:
            analyzer_result = self.analyzer.analyze(question, hits)
            answer_text = analyzer_result.answer
            citations = analyzer_result.citations
            prompt_tokens = analyzer_result.prompt_tokens
            completion_tokens = analyzer_result.completion_tokens
        else:
            answer_text = "抱歉，知识库中没有检索到与该问题相关的内容，无法回答。"
            citations = []
            prompt_tokens = 0
            completion_tokens = 0

        # 4. 保存助手消息及引用
        with repo.session_scope() as db:
            assistant_message = repo.add_message(
                db,
                sid,
                "assistant",
                answer_text,
                agent_name=AnalyzerAgent.name,
                citations=citations or None,
            )
            assistant_message_id = assistant_message.id

        return AnswerResult(
            session_id=sid,
            question=question,
            answer=answer_text,
            citations=citations,
            hits=list(hits),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            user_message_id=user_message_id,
            assistant_message_id=assistant_message_id,
        )
