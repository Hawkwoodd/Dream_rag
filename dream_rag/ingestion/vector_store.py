"""④ 向量库：Qdrant 本地模式的封装（建集合、去重查询、写入、Top-k 检索）。"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from qdrant_client import QdrantClient, models

from dream_rag import config
from dream_rag.ingestion.chunker import Chunk
from dream_rag.ingestion.loader import LoadedDocument


@dataclass
class SearchHit:
    """一条检索结果。"""
    score: float
    chunk_id: str
    document_id: str
    title: str
    source_path: str
    chunk_index: int
    page: int | None
    section: str | None
    text: str
    token_count: int


class VectorStore:
    """Qdrant 本地文件模式（path=）的轻量封装。"""

    def __init__(
        self,
        path: str | Path = config.QDRANT_PATH,
        collection_name: str = config.COLLECTION_NAME,
        dim: int = config.EMBED_DIM,
    ) -> None:
        self.collection_name = collection_name
        self.dim = dim
        Path(path).mkdir(parents=True, exist_ok=True)
        self.client = QdrantClient(path=str(path))
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        if not self.client.collection_exists(self.collection_name):
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(
                    size=self.dim,
                    distance=models.Distance.COSINE,
                ),
            )

    # 支持 with VectorStore() as store: 自动关闭本地文件锁
    def __enter__(self) -> "VectorStore":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        self.client.close()

    @staticmethod
    def _chunk_point_id(document_id: str, chunk_index: int) -> str:
        """由 document_id + chunk_index 生成稳定的 UUID，重复导入同一文档不会产生重复点。"""
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"dream-rag:{document_id}:{chunk_index}"))

    def has_document(self, sha256: str) -> bool:
        """按 sha256 判断文档是否已导入（改名后重复导入也能识别）。"""
        records, _ = self.client.scroll(
            collection_name=self.collection_name,
            scroll_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="sha256",
                        match=models.MatchValue(value=sha256),
                    )
                ]
            ),
            limit=1,
            with_payload=False,
            with_vectors=False,
        )
        return len(records) > 0

    def upsert_chunks(
        self,
        doc: LoadedDocument,
        chunks: Sequence[Chunk],
        vectors: Sequence[Sequence[float]],
    ) -> int:
        """写入一篇文档的所有块及其向量，返回写入的块数。"""
        if len(chunks) != len(vectors):
            raise ValueError("chunks 与 vectors 数量不一致")
        points: list[models.PointStruct] = []
        for chunk, vector in zip(chunks, vectors):
            chunk_id = self._chunk_point_id(doc.doc_id, chunk.chunk_index)
            payload: dict[str, Any] = {
                "chunk_id": chunk_id,
                "document_id": doc.doc_id,
                "sha256": doc.sha256,
                "title": doc.title,
                "source_path": doc.source_path,
                "chunk_index": chunk.chunk_index,
                "page": chunk.page,
                "section": chunk.section,
                "text": chunk.text,
                "token_count": chunk.token_count,
            }
            points.append(
                models.PointStruct(
                    id=chunk_id,
                    vector=list(vector),
                    payload=payload,
                )
            )
        if points:
            self.client.upsert(
                collection_name=self.collection_name,
                points=points,
                wait=True,
            )
        return len(points)

    def search(
        self,
        query_vector: Sequence[float],
        top_k: int = 5,
        score_threshold: float | None = None,
    ) -> list[SearchHit]:
        """向量 Top-k 检索，返回按相似度从高到低排序的结果。"""
        response = self.client.query_points(
            collection_name=self.collection_name,
            query=list(query_vector),
            limit=top_k,
            with_payload=True,
            score_threshold=score_threshold,
        )
        hits: list[SearchHit] = []
        for point in response.points:
            payload = point.payload or {}
            hits.append(
                SearchHit(
                    score=float(point.score),
                    chunk_id=str(payload.get("chunk_id", point.id)),
                    document_id=str(payload.get("document_id", "")),
                    title=str(payload.get("title", "")),
                    source_path=str(payload.get("source_path", "")),
                    chunk_index=int(payload.get("chunk_index", 0)),
                    page=payload.get("page"),
                    section=payload.get("section"),
                    text=str(payload.get("text", "")),
                    token_count=int(payload.get("token_count", 0)),
                )
            )
        return hits

    def list_documents(self) -> list[dict[str, Any]]:
        """列出已导入的文档（按 document_id 去重，取每个文档的第一条记录）。"""
        docs: dict[str, dict[str, Any]] = {}
        offset = None
        while True:
            records, next_offset = self.client.scroll(
                collection_name=self.collection_name,
                limit=256,
                offset=offset,
                with_payload=["document_id", "sha256", "title", "source_path"],
                with_vectors=False,
            )
            for record in records:
                payload = record.payload or {}
                doc_id = str(payload.get("document_id", ""))
                if doc_id and doc_id not in docs:
                    docs[doc_id] = payload
            if next_offset is None:
                break
            offset = next_offset
        return list(docs.values())

    def delete_document(self, document_id: str) -> None:
        """删除某篇文档的所有块。"""
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(value=document_id),
                        )
                    ]
                )
            ),
            wait=True,
        )
