"""DreamRAG 检索评测脚本（v0.1 基线）。

功能：
1. 把企业知识库示例语料（eval/corpus/enterprise）切块并写入独立的 Qdrant 集合；
2. 读取 eval/questions.jsonl 中的 30 道金标题；
3. 对每道题做 Top-K 向量检索，计算 Recall@K、MRR，并保存逐题结果到 eval/results/。

用法（在项目根目录运行，需先配置好 Python 环境和本地 bge-m3 模型）：
    python eval/run_eval.py --rebuild
    python eval/run_eval.py --top-k 5
    python eval/run_eval.py --questions eval/questions.jsonl --corpus eval/corpus/enterprise

注意：
- 本脚本独立使用 eval/eval_qdrant，不会改动主知识库 data/qdrant；
- 所有指标由脚本真实计算，不修改、不编造；
- 该脚本目前只评估“检索”部分；回答质量/引用正确率评测在后续阶段（v0.5）扩展。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dream_rag import config
from dream_rag.ingestion.chunker import chunk_segments
from dream_rag.ingestion.embedder import Embedder
from dream_rag.ingestion.loader import load_document
from dream_rag.ingestion.vector_store import SearchHit, VectorStore

SUPPORTED_SUFFIXES = {".md", ".txt", ".pdf"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="DreamRAG 企业知识库检索评测")
    parser.add_argument(
        "--corpus",
        type=Path,
        default=ROOT / "eval" / "corpus" / "enterprise",
        help="评测语料目录（默认 eval/corpus/enterprise）",
    )
    parser.add_argument(
        "--questions",
        type=Path,
        default=ROOT / "eval" / "questions.jsonl",
        help="金标题 JSONL 路径（默认 eval/questions.jsonl）",
    )
    parser.add_argument(
        "--store",
        type=Path,
        default=ROOT / "eval" / "eval_qdrant",
        help="评测专用 Qdrant 本地目录（默认 eval/eval_qdrant）",
    )
    parser.add_argument(
        "--collection",
        type=str,
        default="kb_chunks_eval",
        help="评测专用 Qdrant collection 名（默认 kb_chunks_eval）",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
        help="检索返回的 Top-K（默认 5）",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="相似度阈值；不传则不过滤",
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=config.CHUNK_SIZE,
        help=f"切块大小（默认 {config.CHUNK_SIZE}）",
    )
    parser.add_argument(
        "--overlap",
        type=int,
        default=config.CHUNK_OVERLAP,
        help=f"切块重叠（默认 {config.CHUNK_OVERLAP}）",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="清空评测专用向量库后重新建库（不影响主知识库）",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="结果 JSON 输出路径；默认写入 eval/results/",
    )
    return parser.parse_args()


def load_questions(path: Path) -> list[dict]:
    questions: list[dict] = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                questions.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path} 第 {line_no} 行 JSON 解析失败: {exc}") from exc
    return questions


def build_index(
    corpus_dir: Path,
    store_dir: Path,
    collection: str,
    embedder: Embedder,
    max_tokens: int,
    overlap: int,
) -> int:
    files = sorted(
        p
        for p in corpus_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES
    )
    if not files:
        raise FileNotFoundError(f"评测语料目录为空: {corpus_dir}")

    total_chunks = 0
    with VectorStore(path=store_dir, collection_name=collection) as store:
        for path in files:
            doc = load_document(path)
            if not doc.segments:
                print(f"[跳过] 内容为空: {path.name}")
                continue
            if store.has_document(doc.sha256):
                print(f"[跳过] 已存在（sha256 相同）: {path.name}")
                continue
            chunks = chunk_segments(
                doc.segments,
                embedder.tokenizer,
                max_tokens=max_tokens,
                overlap_tokens=overlap,
            )
            if not chunks:
                print(f"[跳过] 切块为空: {path.name}")
                continue
            # 与 scripts/ingest.py 保持一致：拼接 文档标题 + 章节 + 正文 做 embedding
            embedding_texts = [
                "\n".join(part for part in (doc.title, c.section, c.text) if part)
                for c in chunks
            ]
            vectors = embedder.embed_texts(embedding_texts)
            count = store.upsert_chunks(doc, chunks, vectors)
            total_chunks += count
            print(f"[入库] {doc.title}: {len(doc.segments)} 段 -> {count} 块")
    return total_chunks


def is_gold(hit: SearchHit, gold_document: str, gold_section: str | None) -> bool:
    if hit.title != gold_document:
        return False
    if gold_section and (hit.section or "") != gold_section:
        return False
    return True


def first_gold_rank(hits: list[SearchHit], gold_document: str, gold_section: str | None) -> int | None:
    for rank, hit in enumerate(hits, start=1):
        if is_gold(hit, gold_document, gold_section):
            return rank
    return None


def hit_to_dict(rank: int, hit: SearchHit) -> dict:
    return {
        "rank": rank,
        "score": round(float(hit.score), 6),
        "title": hit.title,
        "section": hit.section,
        "page": hit.page,
        "chunk_index": hit.chunk_index,
        "snippet": " ".join(hit.text.split())[:120],
    }


def evaluate(
    questions: list[dict],
    store_dir: Path,
    collection: str,
    embedder: Embedder,
    top_k: int,
    threshold: float | None,
) -> dict:
    results = []
    with VectorStore(path=store_dir, collection_name=collection) as store:
        for q in questions:
            qvec = embedder.embed_query(q["question"])
            hits = store.search(qvec, top_k=top_k, score_threshold=threshold)
            gold_doc = q["gold_document"]
            gold_section = q.get("gold_section")
            rank = first_gold_rank(hits, gold_doc, gold_section)
            results.append(
                {
                    "id": q.get("id"),
                    "language": q.get("language"),
                    "question": q["question"],
                    "gold_document": gold_doc,
                    "gold_section": gold_section,
                    "rank": rank,
                    "recall_at_k": rank is not None,
                    "recall_at_1": rank == 1,
                    "reciprocal_rank": (1.0 / rank) if rank else 0.0,
                    "hits": [hit_to_dict(i, h) for i, h in enumerate(hits, start=1)],
                }
            )

    n = len(results)
    summary = {
        "n": n,
        "top_k": top_k,
        "threshold": threshold,
        "recall_at_k": sum(r["recall_at_k"] for r in results) / n if n else 0.0,
        "recall_at_1": sum(r["recall_at_1"] for r in results) / n if n else 0.0,
        "mrr": sum(r["reciprocal_rank"] for r in results) / n if n else 0.0,
    }
    by_lang: dict[str, dict] = {}
    for r in results:
        lang = r.get("language") or "unknown"
        bucket = by_lang.setdefault(lang, {"n": 0, "recall_at_k": 0, "mrr": 0.0})
        bucket["n"] += 1
        bucket["recall_at_k"] += int(r["recall_at_k"])
        bucket["mrr"] += r["reciprocal_rank"]
    for lang, bucket in by_lang.items():
        bucket["recall_at_k"] = bucket["recall_at_k"] / bucket["n"]
        bucket["mrr"] = bucket["mrr"] / bucket["n"]

    return {"summary": summary, "by_language": by_lang, "results": results}


def main() -> None:
    args = parse_args()
    if args.top_k <= 0:
        raise SystemExit("--top-k 必须大于 0")
    if args.rebuild and args.store.exists():
        # 只删除 eval 目录下的专用向量库，绝不碰 data/qdrant
        print(f"清空评测专用向量库: {args.store}")
        shutil.rmtree(args.store)

    questions = load_questions(args.questions)
    if not questions:
        raise SystemExit("金标题为空")

    print(f"加载本地 bge-m3，准备评测 {len(questions)} 道题 ...")
    embedder = Embedder()
    chunks = build_index(
        args.corpus,
        args.store,
        args.collection,
        embedder,
        args.max_tokens,
        args.overlap,
    )
    print(f"评测索引块数（本次新增）: {chunks}")

    report = evaluate(
        questions,
        args.store,
        args.collection,
        embedder,
        args.top_k,
        args.threshold,
    )
    report["meta"] = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "corpus": str(args.corpus),
        "questions": str(args.questions),
        "max_tokens": args.max_tokens,
        "overlap": args.overlap,
        "model": "BAAI/bge-m3",
        "vector_store": "Qdrant local",
    }

    if args.output is None:
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        out_path = ROOT / "eval" / "results" / f"results_{stamp}_chunk{args.max_tokens}_overlap{args.overlap}.json"
    else:
        out_path = args.output
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    s = report["summary"]
    print("\n=== 检索评测结果 ===")
    print(f"题目数: {s['n']}  Top-K: {s['top_k']}  threshold: {s['threshold']}")
    print(f"Recall@{s['top_k']}: {s['recall_at_k']:.2%}")
    print(f"Recall@1 : {s['recall_at_1']:.2%}")
    print(f"MRR      : {s['mrr']:.4f}")
    print("按语言:")
    for lang, bucket in report["by_language"].items():
        print(f"  {lang}: n={bucket['n']} Recall@{s['top_k']}={bucket['recall_at_k']:.2%} MRR={bucket['mrr']:.4f}")
    misses = [r for r in report["results"] if not r["recall_at_k"]]
    if misses:
        print(f"\n未命中 ({len(misses)} 题):")
        for r in misses:
            print(f"  {r['id']} [{r['language']}] {r['question']}")
    print(f"\n结果已保存: {out_path}")


if __name__ == "__main__":
    main()
