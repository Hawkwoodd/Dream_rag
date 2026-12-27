"""① 文档解析：把 .pdf / .md / .txt 读成带来源信息的段落列表。"""
import hashlib
from dataclasses import dataclass, field
from pathlib import Path
import fitz  # PyMuPDF


@dataclass
class DocSegment:
    """文档中的一个来源片段 PDF 一页一个 md/txt 可整篇一个。"""
    text: str
    page: int | None = None      # PDF 页码从 1 开始；md/txt 为 None
    section: str | None = None   # md 的当前标题；没有则为 None


@dataclass
class LoadedDocument:
    doc_id: str                  # 取 sha256 前 16 位，作为文档的稳定 ID
    title: str                   # 一般用文件名（不含扩展名）
    source_path: str
    sha256: str
    segments: list[DocSegment] = field(default_factory=list)


def compute_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    # TODO: 分块读取文件（例如每次 1MB），用 hashlib.sha256 算整个文件的哈希
    #       目的是去重：同一份文件改了名再导入也能认出来
    # chunk_size 把内存占用控制在极小范围内，同时保持计算速度。防止大文件一次性读入内存导致 OOM。
    sha256 = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(chunk_size):
            sha256.update(chunk)    # 多次调用 .update(...) 拼接喂入整份文件，和一次性喂入整份文件的最终结果完全一致。
    return sha256.hexdigest()


def load_document(path: Path) -> LoadedDocument:
    # TODO: 按后缀分发：
    
    #   .pdf  -> import fitz；逐页 page.get_text() 得到文本，
    #            非空页记录 DocSegment(text, page=页码从 1 开始)
    #   其他后缀 raise ValueError
    #   最后组装 LoadedDocument（doc_id = sha[:16]，title = path.stem）
    path = Path(path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"文件不存在: {path}")

    suffix = path.suffix.lower()
    sha = compute_sha256(path)
    doc_id = sha[:16]
    title = path.stem
    segments: list[DocSegment] = []

    # .txt  -> 整篇读成一个 DocSegment(text, page=None, section=None)
    if suffix == ".txt":
        text = path.read_text(encoding="utf-8")
        if text.strip():
            segments.append(DocSegment(text=text, page=None, section=None))

    #   .md   -> 按行扫描，以 "# " 开头的行更新 current_section，
    #            把正文累积成一个 DocSegment(text,page = None, section=current_section)
    #            （先做个简单版即可，不用处理代码块/复杂标题层级）
    elif suffix == ".md":
        current_section: str | None = None
        lines = path.read_text(encoding="utf-8").splitlines()
        buffer: list[str] = []

        def flush_buffer() -> None:
            content = "\n".join(buffer).strip()
            if content:
                segments.append(
                    DocSegment(text=content, page=None, section=current_section)
                )
            buffer.clear()

        for line in lines:
            if line.startswith("# "):
                # 遇到新的一级标题，先保存之前累积的正文
                flush_buffer()
                current_section = line[2:].strip()  # 去掉开头的 "# "
            else:
                buffer.append(line)

        # 文件结尾的最后一段正文也要落入 segments
        flush_buffer()

    elif suffix == ".pdf":
        
        with fitz.open(path) as doc:
            for page_idx, page in enumerate(doc, start=1):
                text = page.get_text().strip()
                if text:
                    segments.append(
                        DocSegment(text=text, page=page_idx, section=None)
                    )

    else:
        raise ValueError(f"不支持的文档后缀: {suffix}, 仅支持 .txt / .md / .pdf")

    return LoadedDocument(
        doc_id=doc_id,
        title=title,
        source_path=str(path.resolve()),
        sha256=sha,
        segments=segments,
    )
