# -*- coding: utf-8 -*-
"""PostgreSQL 数据层：后端切换、显式失败、迁移结构与 pgvector 配置。

无本地 PostgreSQL 时只跑"调度/降级/迁移文件"用例；真实读写集成用例
仅在设置 TEST_DATABASE_URL 时执行（且要求已跑过 alembic upgrade head）。
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pytest

from reimbursement import pg_store, policy_vector_pg, record_store


def _inputs():
    return {"purpose": "测试", "claimed_input": None,
            "items": [{"category": "交通", "date": "2026-12-01", "amount": 30, "desc": "地铁"}],
            "parse_errors": []}


def _verdict():
    return {"decision": "approve", "claimed_amount": 30, "approved_amount": 30,
            "rejected_amount": 0, "summary": "",
            "items_adjudication": [], "issues": [], "issue_count": 0,
            "policy_references": []}


def test_default_backend_is_json(monkeypatch):
    monkeypatch.delenv("REIMBURSE_DB_BACKEND", raising=False)
    assert record_store.backend_name() == "json"


def test_pg_dispatch_save_load_replace(monkeypatch):
    monkeypatch.setenv("REIMBURSE_DB_BACKEND", "postgres")
    captured = []
    monkeypatch.setattr(pg_store, "insert", lambda rec: captured.append(rec))
    rec = record_store.save_record(_inputs(), _verdict(), False, 1.0)
    assert rec["persisted"] is True
    assert captured and captured[0]["id"] == rec["id"]

    monkeypatch.setattr(pg_store, "load_all", lambda: [rec])
    assert record_store.get_record(rec["id"])["id"] == rec["id"]
    assert record_store.load_seen_invoices() == {}
    assert record_store.review_stats()["storage_backend"] == "postgres"

    replaced = []
    monkeypatch.setattr(pg_store, "replace_all", lambda recs: replaced.extend(recs))
    record_store._save([rec])
    assert replaced and replaced[0]["id"] == rec["id"]


def test_pg_without_dsn_fails_explicitly(monkeypatch):
    monkeypatch.setenv("REIMBURSE_DB_BACKEND", "postgres")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    rec = record_store.save_record(_inputs(), _verdict(), False, 1.0)
    assert rec["persisted"] is False
    assert "PostgreSQL" in rec["persist_error"]
    assert record_store._load() == []
    assert "PostgreSQL" in record_store.last_load_error()


def test_pg_helpers_require_dsn(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert pg_store.available() is False
    assert policy_vector_pg.available() is False


def test_migration_contains_pgvector_schema():
    text = open(os.path.join(ROOT, "migrations", "versions", "0001_initial.py"),
                encoding="utf-8").read()
    assert "CREATE EXTENSION IF NOT EXISTS vector" in text
    assert "CREATE TABLE IF NOT EXISTS audit_records" in text
    assert "vector(384)" in text
    assert "hnsw" in text and "vector_cosine_ops" in text


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"),
                    reason="未设置 TEST_DATABASE_URL，跳过真实 PostgreSQL 集成")
def test_pg_roundtrip_integration(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("REIMBURSE_DB_BACKEND", "postgres")
    rec = record_store.save_record(_inputs(), _verdict(), False, 1.0)
    assert rec["persisted"] is True
    assert record_store.get_record(rec["id"]) is not None
