import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
# 在项目根目录统一加载 .env，其他模块直接读环境变量即可
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
CORPUS_DIR = DATA_DIR / "corpus"
QDRANT_PATH = DATA_DIR / "qdrant"
DB_PATH = DATA_DIR / "dream_rag.db"
BGE_M3_PATH = ROOT / "bge-m3"

COLLECTION_NAME = "kb_chunks"
EMBED_DIM = 1024

CHUNK_SIZE = 400       # 每块最多多少 token（用 bge-m3 的 tokenizer 计数）
CHUNK_OVERLAP = 80     # 相邻块重叠多少 token

# DeepSeek LLM 配置
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")

LLM_TEMPERATURE = 0.2   # 知识库问答以事实为主，温度取低一点更稳定
LLM_MAX_TOKENS = 1024

RETRIEVAL_TOP_K = 5
MAX_QUESTION_CHARS = 2000  # 输入长度上限，防止超长输入带来异常成本