# 多模态 RAG 知识库助手 — Dockerfile
# 多阶段构建：前端构建 + Python 依赖构建 + 运行阶段，减少镜像体积

# ═══ 前端构建阶段（React + Vite） ═══
FROM node:20-alpine AS frontend-builder

WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ═══ 构建阶段 ═══
FROM python:3.13-slim AS builder

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ═══ 运行阶段 ═══
FROM python:3.13-slim

WORKDIR /app

# 从构建阶段复制已安装的包
COPY --from=builder /root/.local /root/.local

# 复制应用代码
COPY . .

# 用前端构建阶段的产物覆盖本地可能不存在的 frontend/dist
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# 环境变量：Python 包路径
ENV PATH=/root/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1
# 审核记录放到挂载卷里，容器重建不丢历史与发票去重依据
ENV REIMBURSE_RECORDS_PATH=/app/data/audit_records.json

# 模型文件目录（运行时挂载宿主机模型到容器内）
# docker run -v /path/to/local_models:/app/../local_models ...
VOLUME ["/app/../local_models", "/app/chroma_data", "/app/data", "/app/logs", "/app/traces"]

# 健康检查：默认 CMD 启动 Gradio（7860）；API 模式（api.py）监听 8000。
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:7860/')" || exit 1

EXPOSE 7860 8000

# 默认启动 Gradio Web UI（app.py）
# 如需启动 API 服务，运行: docker run ... multimodal-rag python api.py
CMD ["python", "app.py"]
