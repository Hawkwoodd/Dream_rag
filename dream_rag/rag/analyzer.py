"""Analyzer：调用 DeepSeek 基于检索结果生成带引用的回答，并解析引用编号。"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from dream_rag.ingestion.vector_store import SearchHit
from dream_rag.llm import DeepSeekClient
from dream_rag.rag.prompts import build_prompt_messages

# 支持 [1]、[1][2]、[1, 2]、[1，2] 等写法
_CITATION_PATTERN = re.compile(r"\[(\d+(?:\s*[,，]\s*\d+)*)\]")


@dataclass
class AnalyzerResult:
    answer: str
    citations: list[dict] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0


def extract_citations(answer: str, hits: Sequence[SearchHit]) -> list[dict]:
    """从回答中提取引用的编号，并映射回检索结果的来源元数据。"""
    citations: list[dict] = []
    seen: set[int] = set()
    for match in _CITATION_PATTERN.finditer(answer):
        for part in re.split(r"\s*[,，]\s*", match.group(1)):
            index = int(part)
            if index < 1 or index > len(hits) or index in seen:
                continue
            seen.add(index)
            hit = hits[index - 1]
            citations.append(
                {
                    "index": index,
                    "chunk_id": hit.chunk_id,
                    "document_id": hit.document_id,
                    "title": hit.title,
                    "section": hit.section,
                    "page": hit.page,
                    "source_path": hit.source_path,
                    "score": hit.score,
                }
            )
    citations.sort(key=lambda item: item["index"])
    return citations


class AnalyzerAgent:
    """Analyzer Agent：接收问题与检索结果，生成带引用的回答。"""

    name = "AnalyzerAgent"

    def __init__(self, llm: DeepSeekClient | None = None) -> None:
        self.llm = llm or DeepSeekClient()

    def analyze(self, question: str, hits: Sequence[SearchHit]) -> AnalyzerResult:
        messages = build_prompt_messages(question, hits)
        response = self.llm.chat(messages)
        citations = extract_citations(response.content, hits)
        return AnalyzerResult(
            answer=response.content,
            citations=citations,
            prompt_tokens=response.prompt_tokens,
            completion_tokens=response.completion_tokens,
        )
