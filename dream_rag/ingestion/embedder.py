"""③ 向量化：用本地 bge-m3 把文本编码成 L2 归一化的向量。"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np
from sentence_transformers import SentenceTransformer

from dream_rag import config


class Embedder:
    """封装本地 bge-m3 模型，首次创建时才加载权重。"""

    def __init__(
        self,
        model_path: str | Path = config.BGE_M3_PATH,
        device: str | None = None,
    ) -> None:
        # device=None 时 sentence-transformers 自动选择：有 CUDA 用 GPU，否则 CPU
        self.model = SentenceTransformer(str(model_path), device=device)

    @property
    def tokenizer(self):
        """暴露 tokenizer 给切块器（chunker）按 token 计数。"""
        return self.model.tokenizer

    def embed_texts(
        self,
        texts: Sequence[str],
        batch_size: int = 32,
    ) -> list[list[float]]:
        """把一组文本编码成向量列表；向量已归一化，余弦相似度可直接用点积。"""
        if not texts:
            return []
        vectors = self.model.encode(
            list(texts),
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32).tolist()

    def embed_query(self, text: str) -> list[float]:
        """编码单条查询文本。"""
        return self.embed_texts([text])[0]
