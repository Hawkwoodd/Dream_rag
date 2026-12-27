"""向量检索 CLI：把问题编码为向量，在 Qdrant(kb_chunks) 中做 Top-k 检索。

用法（在项目根目录运行）：
    python scripts/search.py "什么是 RAG？"
    python scripts/search.py "什么是 RAG？" --top-k 3 --threshold 0.4
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dream_rag.ingestion.embedder import Embedder
from dream_rag.ingestion.vector_store import SearchHit, VectorStore


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="在 DreamRAG 知识库中做向量检索")
    parser.add_argument("query", type=str, help="查询文本")
    parser.add_argument(
        "-k",
        "--top-k",
        type=int,
        default=5,
        help="返回最相似的 k 个片段（默认 5）",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="相似度阈值，低于该值的结果会被过滤（默认不过滤）",
    )
    parser.add_argument(
        "--max-chars",
        type=int,
        default=200,
        help="每条结果最多展示的字符数（默认 200）",
    )
    return parser.parse_args()


def format_hit(rank: int, hit: SearchHit, max_chars: int) -> str:
    location_parts = [f"title={hit.title}"]
    if hit.page is not None:
        location_parts.append(f"page={hit.page}")
    if hit.section:
        location_parts.append(f"section={hit.section}")
    location_parts.append(f"chunk_index={hit.chunk_index}")
    snippet = " ".join(hit.text.split())
    if len(snippet) > max_chars:
        snippet = snippet[:max_chars] + "..."
    return (
        f"[{rank}] score={hit.score:.4f}  {'  '.join(location_parts)}\n"
        f"    来源: {hit.source_path}\n"
        f"    内容: {snippet}"
    )


def main() -> None:
    args = parse_args()
    if not args.query.strip():
        print("查询内容不能为空。")
        return

    embedder = Embedder()
    query_vector = embedder.embed_query(args.query)

    with VectorStore() as store:
        hits = store.search(
            query_vector,
            top_k=args.top_k,
            score_threshold=args.threshold,
        )

    if not hits:
        print("没有检索到结果（知识库可能为空，或都被阈值过滤了）。")
        return

    print(f"查询: {args.query}\n共 {len(hits)} 条结果：\n")
    for rank, hit in enumerate(hits, start=1):
        print(format_hit(rank, hit, args.max_chars))
        print()


if __name__ == "__main__":
    main()
