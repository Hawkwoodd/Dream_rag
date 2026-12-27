"""CLI 问答：检索知识库 → DeepSeek 生成带引用回答 → 会话/消息写入 SQLite。

用法（在项目根目录运行）：
    python scripts/ask.py "北京12月14日至20日最低气温是多少？"
    python scripts/ask.py "那上海呢？" --session-id 1
    python scripts/ask.py "哈尔滨暴雪天气出行要注意什么？" --show-context
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dream_rag import config
from dream_rag.rag.service import AnswerService


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="DreamRAG 知识库问答")
    parser.add_argument("question", type=str, help="要提问的问题")
    parser.add_argument(
        "--session-id",
        type=int,
        default=None,
        help="继续已有会话；不传则新建会话",
    )
    parser.add_argument(
        "-k",
        "--top-k",
        type=int,
        default=config.RETRIEVAL_TOP_K,
        help=f"检索片段数量（默认 {config.RETRIEVAL_TOP_K}）",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="相似度阈值，低于该值的结果会被过滤",
    )
    parser.add_argument(
        "--show-context",
        action="store_true",
        help="展示检索到的参考资料片段和相似度",
    )
    return parser.parse_args()


def print_context(result) -> None:
    print("\n--- 检索片段 ---")
    for index, hit in enumerate(result.hits, start=1):
        location = hit.title
        if hit.section:
            location += f" / {hit.section}"
        if hit.page is not None:
            location += f" / 第 {hit.page} 页"
        snippet = " ".join(hit.text.split())[:120]
        print(f"[{index}] score={hit.score:.4f} | {location}")
        print(f"    {snippet}...")


def print_citations(result) -> None:
    if not result.citations:
        print("引用来源: （本次回答未标注引用）")
        return
    print("引用来源:")
    for c in result.citations:
        location = [f"[{c['index']}] 《{c['title']}》"]
        if c.get("section"):
            location.append(f"章节：{c['section']}")
        if c.get("page") is not None:
            location.append(f"页码：{c['page']}")
        print("  " + "  ".join(location))
        print(f"      文件: {c['source_path']}")


def main() -> None:
    args = parse_args()
    try:
        with AnswerService() as service:
            result = service.answer(
                args.question,
                session_id=args.session_id,
                top_k=args.top_k,
                score_threshold=args.threshold,
            )
    except Exception as exc:
        print(f"回答失败: {type(exc).__name__}: {exc}")
        sys.exit(1)

    if args.show_context:
        print_context(result)

    print(f"\n会话 ID: {result.session_id}")
    print(f"问题: {result.question}")
    print(f"\n回答:\n{result.answer}\n")
    print_citations(result)
    print(
        f"\nToken 用量: prompt={result.prompt_tokens}, "
        f"completion={result.completion_tokens}"
    )


if __name__ == "__main__":
    main()
