# -*- coding: utf-8 -*-
"""政策条款的 pgvector 向量后端（可选）。

表结构与索引由 Alembic 创建：
  policy_embeddings(id text pk, text text, metadata jsonb, embedding vector(384))
  CREATE INDEX ... USING hnsw (embedding vector_cosine_ops)

启用：POLICY_VECTOR_BACKEND=pgvector + DATABASE_URL；不可用时 policy_rag
自动回退本地 ChromaStore 或纯 BM25，不影响政策问答可用性。
"""
from __future__ import annotations

import json
import os


def dsn() -> str:
    return os.environ.get("DATABASE_URL", "").strip()


def available() -> bool:
    if not dsn():
        return False
    try:
        import psycopg  # noqa: F401
        from pgvector.psycopg import register_vector  # noqa: F401
        with psycopg.connect(dsn(), connect_timeout=3) as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:
        return False


def _connect():
    import psycopg
    from pgvector.psycopg import register_vector
    if not dsn():
        raise RuntimeError("未配置 DATABASE_URL")
    conn = psycopg.connect(dsn(), connect_timeout=5)
    register_vector(conn)
    return conn


def upsert(docs: list[dict], vectors: list[list[float]]) -> int:
    rows = [(d["id"], d["text"], json.dumps(d["metadata"], ensure_ascii=False), v)
            for d, v in zip(docs, vectors)]
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO policy_embeddings (id, text, metadata, embedding) "
                "VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (id) DO UPDATE SET text=EXCLUDED.text, "
                "metadata=EXCLUDED.metadata, embedding=EXCLUDED.embedding",
                rows)
    return len(rows)


def search(query_vector: list[float], top_k: int = 10) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, text, metadata, 1 - (embedding <=> %s) AS similarity "
            "FROM policy_embeddings ORDER BY embedding <=> %s LIMIT %s",
            (query_vector, query_vector, top_k),
        ).fetchall()
    out = []
    for doc_id, text, meta, similarity in rows:
        out.append({"id": doc_id, "text": text,
                    "metadata": meta if isinstance(meta, dict) else json.loads(meta or "{}"),
                    "similarity": float(similarity or 0.0)})
    return out
