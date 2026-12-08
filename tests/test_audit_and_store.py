# -*- coding: utf-8 -*-
"""核心规则与审核记录的量化回归。

覆盖两类最容易“看起来对、实际会错”的地方：
  1. 规则引擎的决策/金额/逐条核定是否与基准一致，且金额守恒；
  2. 审核记录在并发、损坏、写失败时是否还能保持可恢复、可发现。
"""
import json
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reimbursement import record_store  # noqa: E402
from reimbursement.audit_engine import ReimbursementEngine  # noqa: E402
from reimbursement.benchmark import STRUCTURED_CASES  # noqa: E402
from reimbursement.service import audit_claim  # noqa: E402


def _run_case(case):
    return audit_claim(
        items=case["items"],
        claimed_total=case.get("claimed_total"),
        purpose=case.get("name", ""),
        use_llm_arbitration=False,
    )


@pytest.mark.parametrize("case", STRUCTURED_CASES, ids=[c["name"] for c in STRUCTURED_CASES])
def test_structured_case_matches_expected(case):
    result = _run_case(case)
    assert result["ok"], result
    verdict = result["data"]["verdict"]
    expected = case["expect"]

    assert verdict["decision"] == expected["decision"]
    assert verdict["approved_amount"] == pytest.approx(expected["approved"], abs=0.01)
    assert verdict["rejected_amount"] == pytest.approx(expected["rejected"], abs=0.01)
    # 金额守恒：核准 + 拒付必须等于申报，任何分支都不能凭空多钱/少钱。
    assert verdict["approved_amount"] + verdict["rejected_amount"] == pytest.approx(
        verdict["claimed_amount"], abs=0.01
    )
    # 该链路不调用 LLM；这是“规则为主”的硬约束。
    assert result["data"]["llm_used"] is False

    expected_items = case.get("expect_items")
    if expected_items is not None:
        got_items = [iv["decision"] for iv in verdict.get("items_adjudication", [])]
        assert got_items == expected_items


def test_duplicate_invoice_is_rejected_and_reported():
    engine = ReimbursementEngine(seen_invoices={"INV-001": "R-old"})
    verdict = engine.audit([
        {
            "category": "交通",
            "date": "2026-12-01",
            "amount": 100,
            "desc": "打车",
            "invoice_no": "INV-001",
        }
    ])
    codes = [i["issue_code"] for i in verdict["issues"]]
    assert "DUPLICATE_INVOICE" in codes
    assert verdict["decision"] == "reject"
    assert verdict["rejected_amount"] == 100


def _record_input(i: int) -> dict:
    return {
        "purpose": f"并发测试-{i}",
        "items": [
            {
                "desc": f"地铁-{i}",
                "category": "交通",
                "amount": 10,
                "invoice_no": f"INV-{i}",
            }
        ],
        "employee_id": "E1001",
    }


_VERDICT = {
    "decision": "approve",
    "claimed_amount": 10,
    "approved_amount": 10,
    "rejected_amount": 0,
    "summary": "合规",
    "items_adjudication": [],
    "issues": [],
    "issue_count": 0,
    "policy_references": [],
}


def test_record_store_atomic_write_and_unique_ids(tmp_path, monkeypatch):
    path = tmp_path / "records.json"
    monkeypatch.setattr(record_store, "_RECORDS_PATH", str(path))

    n = 30
    errors = []

    def work(i):
        try:
            record_store.save_record(_record_input(i), _VERDICT, False, 0.1)
        except Exception as exc:  # noqa: BLE001 - 测试需要收集线程异常
            errors.append(exc)

    threads = [threading.Thread(target=work, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    records = json.loads(path.read_text(encoding="utf-8"))
    assert len(records) == n
    assert len({r["id"] for r in records}) == n
    assert all(r["persisted"] for r in records)


def test_record_store_keeps_all_invoice_numbers(tmp_path, monkeypatch):
    path = tmp_path / "records.json"
    monkeypatch.setattr(record_store, "_RECORDS_PATH", str(path))

    data = _record_input(0)
    data["items"].append(
        {"desc": "住宿", "category": "住宿", "amount": 400, "invoice_no": "INV-0-B"}
    )
    record_store.save_record(data, _VERDICT, False, 0.1)

    seen = record_store.load_seen_invoices()
    assert set(seen) == {"INV-0", "INV-0-B"}


def test_record_store_corruption_is_preserved(tmp_path, monkeypatch):
    path = tmp_path / "records.json"
    path.write_text("{not-json", encoding="utf-8")
    monkeypatch.setattr(record_store, "_RECORDS_PATH", str(path))

    assert record_store._load() == []
    assert record_store.last_load_error()
    backups = list(tmp_path.glob("records.json.corrupt-*"))
    assert len(backups) == 1
    # 原始坏文件被留证，而不是被静默覆盖。
    assert backups[0].read_text(encoding="utf-8") == "{not-json"


def test_record_store_save_failure_is_visible(tmp_path, monkeypatch):
    path = tmp_path / "records.json"
    monkeypatch.setattr(record_store, "_RECORDS_PATH", str(path))

    def fail(_recs):
        raise record_store.RecordStoreError("disk full")

    monkeypatch.setattr(record_store, "_save", fail)
    record = record_store.save_record(_record_input(0), _VERDICT, False, 0.1)
    assert record["persisted"] is False
    assert "disk full" in record["persist_error"]
