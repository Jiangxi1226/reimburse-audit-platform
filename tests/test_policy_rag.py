# -*- coding: utf-8 -*-
"""政策知识库 RAG：条款完整性、检索命中、引用自检与意图路由。

固定 POLICY_RAG_VECTOR=0，避免测试依赖 embedding 模型下载；混合召回路径由
`rag/hybrid_search` 的既有测试覆盖。
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["POLICY_RAG_VECTOR"] = "0"

from reimbursement import policy_rag  # noqa: E402
from reimbursement.audit_engine import ReimbursementEngine  # noqa: E402


def test_policy_docs_integrity():
    docs = policy_rag.build_policy_docs()
    assert len(docs) >= 17
    ids = [d["id"] for d in docs]
    assert len(ids) == len(set(ids))
    for d in docs:
        assert d["text"].strip()
        assert d["metadata"]["category"]
        assert d["metadata"]["source"]


def test_search_lodging_standard():
    hits = policy_rag.search_policy("北京住宿一晚最多报多少")
    assert hits and hits[0]["id"] == "lodging.standard"
    assert "800" in hits[0]["text"]


def test_search_meal_limit():
    hits = policy_rag.search_policy("餐饮一天最多报多少")
    assert hits and hits[0]["id"] == "meals.daily"


def test_search_blacklist_and_invoice():
    assert policy_rag.search_policy("供应商黑名单有哪些")[0]["id"] == "supplier.blacklist"
    assert policy_rag.search_policy("同一张发票重复报销")[0]["id"] == "invoice.uniqueness"


def test_answer_citations_and_grounding():
    res = policy_rag.answer_policy("北京住宿一晚最多报多少")
    assert res["citations"]
    assert res["grounded"] is True
    assert all(c["id"] for c in res["citations"])
    assert "800" in res["answer"]


def test_no_evidence_for_unrelated_query():
    res = policy_rag.answer_policy("今天天气怎么样")
    assert res["citations"] == []
    assert res["grounded"] is False


def test_policy_intent_routing():
    assert policy_rag.is_policy_question("住宿标准是多少")
    assert not policy_rag.is_policy_question("这笔住宿为什么被拒")


def test_policy_lookup_returns_evidence():
    out = ReimbursementEngine().policy_lookup(category="住宿", city="北京", amount=900)
    assert out.get("policy_evidence")
    assert out["policy_evidence"][0]["id"] == "lodging.standard"
