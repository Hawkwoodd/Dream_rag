# DreamRAG Streamlit demo
# 使用方法：
#   docker build -t dream-rag .
#   docker run --rm -p 8501:8501 --env-file .env \
#     -v "${PWD}/bge-m3:/app/bge-m3:ro" \
#     -v "${PWD}/data:/app/data" \
#     dream-rag
# 或直接：docker compose up --build

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

WORKDIR /app

# PyMuPDF / sentence-transformers 运行时常见依赖
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 libgl1 curl \
    && rm -rf /var/lib/apt/lists/*

# 安装 CPU 版 torch（避免拉取 CUDA 依赖导致镜像过大）
RUN pip install --upgrade pip \
    && pip install --index-url https://download.pytorch.org/whl/cpu torch

COPY requirements-docker.txt ./
RUN pip install -r requirements-docker.txt

# 复制项目代码（bge-m3/data/.env 通过 .dockerignore 排除，运行时挂载）
COPY . .

RUN mkdir -p data eval/results

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -fsS http://localhost:8501/_stcore/health || exit 1

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
