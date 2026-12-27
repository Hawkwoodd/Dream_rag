"""② 切块：按段落打包成不超过 max_tokens 的块，相邻块带重叠。"""
from dataclasses import dataclass

from dream_rag.ingestion.loader import DocSegment


@dataclass
class Chunk:
    chunk_index: int             # 在整篇文档中的序号，从 0 开始
    text: str
    token_count: int
    page: int | None
    section: str | None


def count_tokens(tokenizer, text: str) -> int:
    # TODO: 用 tokenizer.encode(text, add_special_tokens=False) 的长度计 token 数
    return len(tokenizer.encode(text, add_special_tokens=False))


def split_paragraphs(text: str) -> list[str]:
    # TODO: 按空行切分段落，去掉首尾空白，过滤掉空字符串
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    return paragraphs



def chunk_segments(
    segments: list[DocSegment],
    tokenizer,
    max_tokens: int,
    overlap_tokens: int,
) -> list[Chunk]:
    """核心算法。建议思路：
    1. 把每个 segment 切成段落，段落附带自己的 (page, section)；
    2. 顺序遍历段落，往当前缓冲区 current 里追加；
    3. 如果追加后超过 max_tokens：先把 current 输出为一个 Chunk，然后重置缓冲区；
    4. 重置时从上一个块里挑出最后若干段落，只要它们的 token 总数 <= overlap_tokens，
        就作为下一个块的开头（这就是“重叠”）；
    5. Chunk 的 page/section 记的是它第一个段落的来源；
    6. 单个段落本身超过 max_tokens 时，可以简单截断或按 token 硬切（记个注释说明）。
    """

# 为什么这样切：以段落为最小单位、按 token 预算打包、块间带上一块结尾的段落做重叠。
# 比“按字符固定长度硬切”好，因为不会把一句话/一个论点从中间切开；又不依赖 LangChain
# 之类的切分器，逻辑你自己掌控。
    if max_tokens <= 0:
        raise ValueError("max_tokens 必须大于 0")
    if overlap_tokens < 0 or overlap_tokens >= max_tokens:
        raise ValueError("overlap_tokens 必须满足 0 <= overlap_tokens < max_tokens")

    sep_tokens = count_tokens(tokenizer, "\n\n")

    def _hard_split(paragraph: str) -> list[str]:
        """单个段落超过 max_tokens 时，按字符二分找最长可容纳前缀来硬切。

        不用 decode(token_ids[:max_tokens]) 是因为 decode 后再编码 token 数可能变多
        （101 > 100）；这里每一段都用 count_tokens 实测，保证不超过 max_tokens。
        """
        pieces: list[str] = []
        remaining = paragraph.strip()
        while remaining:
            if count_tokens(tokenizer, remaining) <= max_tokens:
                pieces.append(remaining)
                break
            # 二分查找最长前缀：其 token 数 <= max_tokens（token 数随长度单调不减）
            lo, hi = 1, len(remaining)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if count_tokens(tokenizer, remaining[:mid]) <= max_tokens:
                    lo = mid
                else:
                    hi = mid - 1
            piece = remaining[:lo].strip()
            if piece:
                pieces.append(piece)
            remaining = remaining[lo:].strip()
        return pieces

    # 每个 segment（PDF 的一页 / md 的一个章节）单独切块、不跨 segment 合并，
    # 这样每个块的 page/section 元数据对块内所有内容都准确，引用溯源不会指错页/章节。
    chunks: list[Chunk] = []

    for segment in segments:
        paragraphs: list[tuple[str, int, int | None, str | None]] = []
        for paragraph in split_paragraphs(segment.text):
            tok = count_tokens(tokenizer, paragraph)
            if tok > max_tokens:
                # 超长段落无法整体放入一个块，退化为按 token 硬切（尽量少出现）
                for piece in _hard_split(paragraph):
                    paragraphs.append(
                        (piece, count_tokens(tokenizer, piece), segment.page, segment.section)
                    )
            else:
                paragraphs.append((paragraph, tok, segment.page, segment.section))

        current: list[tuple[str, int, int | None, str | None]] = []
        current_tokens = 0  # 当前缓冲区正文的 token 总和（不含段落间分隔符）

        def flush() -> None:
            """把 current 输出为一个 Chunk，并从块尾截取不超过 overlap_tokens 的段落作为下一块开头。"""
            nonlocal current, current_tokens
            if not current:
                return
            text = "\n\n".join(item[0] for item in current)
            first = current[0]
            chunks.append(
                Chunk(
                    chunk_index=len(chunks),
                    text=text,
                    token_count=count_tokens(tokenizer, text),
                    page=first[2],
                    section=first[3],
                )
            )

            # 从后往前挑段落，只要总 token（含分隔符）不超过 overlap_tokens 就保留
            tail: list[tuple[str, int, int | None, str | None]] = []
            tail_tokens = 0
            for item in reversed(current):
                extra = item[1] + (sep_tokens if tail else 0)
                if tail_tokens + extra > overlap_tokens:
                    break
                tail.insert(0, item)
                tail_tokens += extra
            current = tail
            current_tokens = tail_tokens

        for item in paragraphs:
            tok = item[1]
            # 计算追加该段落后整个缓冲区的 token 数（含段落间 "\n\n"）
            while current and current_tokens + sep_tokens + tok > max_tokens:
                flush()
                # flush 后 current 可能带着重叠尾部；若它加上新段落仍超限，就从头部丢弃重叠段落
                while current and current_tokens + sep_tokens + tok > max_tokens:
                    removed = current.pop(0)
                    current_tokens -= removed[1] + (sep_tokens if current else 0)
            if current:
                current_tokens += sep_tokens
            current.append(item)
            current_tokens += tok

        flush()

    return chunks

