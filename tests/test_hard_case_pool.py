# -*- coding: utf-8 -*-
"""复核回流难例池 + 评测门禁的回归。

锁住三件事：
  1. 人工推翻规则的复核会沉淀成难例，一致样本不入池；
  2. 同一记录重复回填只更新、不重复堆积；
  3. 难例池能被当前规则引擎逐条回放（通过/失败如实统计）。
"""
import json
import os
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pytest

from reimbursement import hard_case_pool, record_store


@pytest.fixture()
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(record_store, "_RECORDS_PATH", str(tmp_path / "records.json"))
    monkeypatch.setenv("REIMBURSE_HARD_CASES_PATH", str(tmp_path / "hard_cases.json"))
    return tmp_path


def _save_record(decision="reject", items=None):
    inputs = {
        "purpose": "测试报销",
        "claimed_input": None,
        "items": items or [{"category": "交通", "date": date.today().isoformat(),
                            "amount": 30, "desc": "地铁通勤"}],
        "parse_errors": [],
    }
    verdict = {
        "decision": decision,
        "claimed_amount": 30.0,
        "approved_amount": 0.0 if decision == "reject" else 30.0,
        "rejected_amount": 30.0 if decision == "reject" else 0.0,
        "summary": "测试",
        "items_adjudication": [],
        "issues": [],
        "issue_count": 0,
        "policy_references": ["NON_REIMBURSABLE"] if decision == "reject" else [],
    }
    return record_store.save_record(inputs, verdict, False, 0.1)


def test_override_review_enters_hard_case_pool(isolated):
    rec = _save_record(decision="reject")
    res = record_store.apply_review(rec["id"], "approve", reviewer="财务A", note="业务相关")
    assert res["ok"] and res["hard_case"]["added"] is True

    data = hard_case_pool.load()
    assert len(data["cases"]) == 1
    case = data["cases"][0]
    assert case["source_record_id"] == rec["id"]
    assert case["rule_decision"] == "reject"
    assert case["expected_decision"] == "approve"
    assert case["review_note"] == "业务相关"


def test_agreement_review_does_not_enter_pool(isolated):
    rec = _save_record(decision="reject")
    res = record_store.apply_review(rec["id"], "reject", reviewer="财务A")
    assert res["ok"] and res["hard_case"]["added"] is False
    assert hard_case_pool.load()["cases"] == []


def test_repeat_review_updates_not_duplicates(isolated):
    rec = _save_record(decision="reject")
    record_store.apply_review(rec["id"], "approve")
    record_store.apply_review(rec["id"], "partial", note="改为部分")
    cases = hard_case_pool.load()["cases"]
    assert len(cases) == 1
    assert cases[0]["expected_decision"] == "partial"
    assert hard_case_pool.stats()["total"] == 1


def test_hard_case_evaluate_replays_rules(isolated):
    # 一条规则能判对（地铁 30 元应通过），一条规则判错（个人消费期望通过）
    cases = [
        {"id": "hc_ok", "source_record_id": "R1", "purpose": "合规",
         "items": [{"category": "交通", "date": date.today().isoformat(),
                    "amount": 30, "desc": "地铁通勤"}],
         "claimed_input": None, "rule_decision": "reject", "rule_refs": [],
         "expected_decision": "approve", "review_note": ""},
        {"id": "hc_fail", "source_record_id": "R2", "purpose": "个人消费",
         "items": [{"category": "其他", "date": date.today().isoformat(),
                    "amount": 300, "desc": "面膜/护肤品"}],
         "claimed_input": None, "rule_decision": "approve", "rule_refs": [],
         "expected_decision": "approve", "review_note": ""},
    ]
    path = os.environ["REIMBURSE_HARD_CASES_PATH"]
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"version": 1, "updated_at": "", "cases": cases}, f, ensure_ascii=False)

    res = hard_case_pool.evaluate()
    assert res["total"] == 2
    assert res["passed"] == 1
    assert res["accuracy"] == 0.5
    assert [r["id"] for r in res["failed"]] == ["hc_fail"]


def test_review_stats_reports_hard_case_count(isolated):
    rec = _save_record(decision="reject")
    record_store.apply_review(rec["id"], "approve")
    assert record_store.review_stats()["hard_cases"] == 1
