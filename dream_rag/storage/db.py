"""数据库引擎初始化与会话/消息 CRUD。"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Sequence

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from dream_rag import config
from dream_rag.storage.models import Base, ChatSession, Message, utcnow

_DEFAULT_FACTORY: sessionmaker[Session] | None = None


def init_db(
    db_path: str | Path | None = None,
    *,
    echo: bool = False,
) -> sessionmaker[Session]:
    """创建 SQLite 引擎并确保所有表存在，返回 session 工厂。"""
    path = Path(db_path) if db_path is not None else config.DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{path}",
        connect_args={"check_same_thread": False},
        echo=echo,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def _get_factory() -> sessionmaker[Session]:
    global _DEFAULT_FACTORY
    if _DEFAULT_FACTORY is None:
        _DEFAULT_FACTORY = init_db()
    return _DEFAULT_FACTORY


@contextmanager
def session_scope() -> Iterator[Session]:
    """默认数据库的事务上下文：正常提交、异常回滚、最后关闭。"""
    db = _get_factory()()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ----------------------------- CRUD -----------------------------


def create_session(
    db: Session,
    title: str | None = None,
    user_id: str = "local",
) -> ChatSession:
    chat_session = ChatSession(user_id=user_id, title=title)
    db.add(chat_session)
    db.flush()  # 拿到自增 id，事务由调用方/上下文统一提交
    return chat_session


def get_session(db: Session, session_id: int) -> ChatSession | None:
    return db.get(ChatSession, session_id)


def end_session(db: Session, session_id: int) -> None:
    chat_session = get_session(db, session_id)
    if chat_session is not None and chat_session.ended_at is None:
        chat_session.ended_at = utcnow()


def list_sessions(db: Session, limit: int = 20) -> Sequence[ChatSession]:
    stmt = select(ChatSession).order_by(ChatSession.id.desc()).limit(limit)
    return db.scalars(stmt).all()


def add_message(
    db: Session,
    session_id: int,
    role: str,
    content: str,
    *,
    agent_name: str | None = None,
    citations: list[dict[str, Any]] | None = None,
) -> Message:
    message = Message(
        session_id=session_id,
        role=role,
        content=content,
        agent_name=agent_name,
        citations=citations,
    )
    db.add(message)
    db.flush()
    return message


def list_messages(db: Session, session_id: int) -> Sequence[Message]:
    stmt = (
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.id.asc())
    )
    return db.scalars(stmt).all()
