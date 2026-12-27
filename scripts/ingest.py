"""文档导入 CLI：解析 → 切块 → bge-m3 Embedding → Qdrant(kb_chunks)。

用法（在项目根目录运行）：
    python scripts/ingest.py                      # 导入 data/corpus 下的所有文档
    python scripts/ingest.py path/to/file.pdf     # 导入单个文件或指定目录
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dream_rag import config
from dream_rag.ingestion.chunker import chunk_segments
from dream_rag.ingestion.embedder import Embedder
from dream_rag.ingestion.loader import load_document
from dream_rag.ingestion.vector_store import VectorStore

SUPPORTED_SUFFIXES = {".md", ".txt", ".pdf"}


def collect_files(targets: list[Path]) -> list[Path]:
    """把命令行传入的文件/目录展开成待导入的文件列表。"""
    files: list[Path] = []
    for target in targets:
        if target.is_dir():
            for path in sorted(target.rglob("*")):
                if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
                    files.append(path)
        elif target.is_file():
            if target.suffix.lower() not in SUPPORTED_SUFFIXES:
                print(f"[跳过] 不支持的文件类型: {target}")
                continue
            files.append(target)
        else:
            print(f"[跳过] 路径不存在: {target}")
    return files


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="导入文档到 DreamRAG 知识库")
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        default=[config.CORPUS_DIR],
        help="文件或目录路径，默认 data/corpus",
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=config.CHUNK_SIZE,
        help=f"每块最大 token 数（默认 {config.CHUNK_SIZE}）",
    )
    parser.add_argument(
        "--overlap",
        type=int,
        default=config.CHUNK_OVERLAP,
        help=f"相邻块重叠 token 数（默认 {config.CHUNK_OVERLAP}）",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=32,
        help="Embedding 批大小（默认 32）",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    files = collect_files(args.paths)
    if not files:
        print("没有找到可导入的 .md / .txt / .pdf 文件。")
        return

    print(f"共发现 {len(files)} 个文件，开始加载 bge-m3 ...")
    embedder = Embedder()

    imported = skipped = failed = 0
    total_chunks = 0

    with VectorStore() as store:
        for path in files:
            try:
                doc = load_document(path)
                if not doc.segments:
                    print(f"[跳过] 文档内容为空: {path}")
                    skipped += 1
                    continue
                if store.has_document(doc.sha256):
                    print(f"[跳过] 已导入过（sha256 相同）: {path.name}")
                    skipped += 1
                    continue

                chunks = chunk_segments(
                    doc.segments,
                    embedder.tokenizer,
                    max_tokens=args.max_tokens,
                    overlap_tokens=args.overlap,
                )
                if not chunks:
                    print(f"[跳过] 切块结果为空: {path.name}")
                    skipped += 1
                    continue

                # 向量化时拼上文档标题/章节标题作为上下文头，提升按日期、章节提问的召回；
                # 写入 Qdrant 的 payload.text 仍是原始正文，不受影响。
                embedding_texts = [
                    "\n".join(
                        part
                        for part in (doc.title, c.section, c.text)
                        if part
                    )
                    for c in chunks
                ]
                vectors = embedder.embed_texts(
                    embedding_texts,
                    batch_size=args.batch_size,
                )
                count = store.upsert_chunks(doc, chunks, vectors)
                total_chunks += count
                imported += 1
                print(f"[成功] {doc.title}: {len(doc.segments)} 个来源片段 -> {count} 个块")
            except Exception as exc:  # 单个文件失败不影响其他文件
                failed += 1
                print(f"[失败] {path}: {type(exc).__name__}: {exc}")

    print(
        f"完成：导入 {imported} 篇（{total_chunks} 个块），"
        f"跳过 {skipped} 篇，失败 {failed} 篇。"
    )


if __name__ == "__main__":
    main()
