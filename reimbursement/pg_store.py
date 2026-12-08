# -*- coding: utf-8 -*-
"""审核记录的 PostgreSQL 持久层（可选后端）。

设计：
  - 业务字段仍由 ``record_store._build_record`` 统一构造，这里只负责存/取，
    避免 JSON 与 PostgreSQL 两套字段口径漂移；
  - 表结构由 Alembic 迁移管理（``migrations/versions/0001_initial.py``）；
  - ``payload`` 存完整 JSONB，决策/工号/时间列冗余出来供索引与筛选；
  - 只有显式设置 ``REIMBURSE_DB_BACKEND=postgres`` 才会启用，
    未配置/连接失败时由 record_store 标记 ``persisted=False`` 并给出原因，不静默冒充成功。

连接：DATABASE_URL=postgresql://user:pass@host:5432/db
"""
from __future__ import annotations

import json
import os


def dsn() -> str:
    return os.environ.get("DATABASE_URL", "").strip()


def available() -> bool:
    """配置了 DSN 且能连上，才算可用（供 /health、测试与降级判断）。"""
    if not dsn():
        return False
    try:
        import psycopg  # noqa: F401
        with psycopg.connect(dsn(), connect_timeout=3) as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:
        return False


def _connect():
    import psycopg
    if not dsn():
        raise RuntimeError("未配置 DATABASE_URL")
    return psycopg.connect(dsn(), connect_timeout=5)


def _payload(rec: dict) -> str:
    """JSONB 参数：psycopg 可直接接收 dict，这里统一转字符串兼容旧驱动。"""
    return json.dumps(rec, ensure_ascii=False)


def insert(record: dict) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT INTO audit_records (id, ts, decision, employee_id, payload) "
            "VALUES (%s, %s, %s, %s, %s) "
            "ON CONFLICT (id) DO UPDATE SET "
            "ts=EXCLUDED.ts, decision=EXCLUDED.decision, "
            "employee_id=EXCLUDED.employee_id, payload=EXCLUDED.payload, updated_at=now()",
            (record["id"], record["ts"], record.get("decision", ""),
             record.get("employee_id", ""), _payload(record)),
        )


def load_all() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT payload FROM audit_records ORDER BY ts").fetchall()
    out = []
    for (payload,) in rows:
        out.append(payload if isinstance(payload, dict) else json.loads(payload))
    return out


def replace_all(records: list[dict]) -> None:
    """整表替换（复核回填等需要批量更新时使用）；事务内先删后插。"""
    rows = [(r["id"], r["ts"], r.get("decision", ""), r.get("employee_id", ""),
             _payload(r)) for r in records]
    with _connect() as conn:
        with conn.transaction():
            conn.execute("DELETE FROM audit_records")
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO audit_records (id, ts, decision, employee_id, payload) "
                    "VALUES (%s, %s, %s, %s, %s)", rows)
