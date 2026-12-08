"""audit_records + policy_embeddings(pgvector)

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-08
"""
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # pgvector 扩展：政策条款向量检索；镜像使用 pgvector/pgvector:pg16
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.execute("""
        CREATE TABLE IF NOT EXISTS audit_records (
            id text PRIMARY KEY,
            ts timestamptz NOT NULL,
            decision text NOT NULL DEFAULT '',
            employee_id text NOT NULL DEFAULT '',
            payload jsonb NOT NULL,
            updated_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_audit_records_ts ON audit_records (ts DESC)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_audit_records_decision ON audit_records (decision)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_audit_records_employee ON audit_records (employee_id)")

    op.execute("""
        CREATE TABLE IF NOT EXISTS policy_embeddings (
            id text PRIMARY KEY,
            text text NOT NULL,
            metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
            embedding vector(384) NOT NULL
        )
    """)
    # 384 维与 paraphrase-multilingual-MiniLM-L12-v2 对齐；余弦距离 HNSW 索引
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_policy_embeddings_hnsw
        ON policy_embeddings USING hnsw (embedding vector_cosine_ops)
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS policy_embeddings")
    op.execute("DROP TABLE IF EXISTS audit_records")
    # 不删除 vector 扩展：同库可能有其他表在用
