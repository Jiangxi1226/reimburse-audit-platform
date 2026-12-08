# -*- coding: utf-8 -*-
"""规则链路基准：不调用 LLM、不需要 OCR，量化规则引擎的决策/金额/逐条表现。

与 reimbursement/benchmark.py 的区别：
  - 只跑结构化 A 组，跑得快，适合进 CI；
  - 强制 use_llm_arbitration=False，确保“零 LLM”是测出来的，不是口头说的；
  - 结果写入 eval/results/rule_summary.json，供 README / 简历引用。

用法：python eval/rule_benchmark.py
"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reimbursement.benchmark import STRUCTURED_CASES  # noqa: E402
from reimbursement.service import audit_claim  # noqa: E402

EPS = 0.01


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * p))))
    return round(ordered[idx], 2)


def main() -> None:
    # 预热一次，避免首个用例把模块导入/首次加载的耗时算进 P50/P95。
    audit_claim(items=[], use_llm_arbitration=False)

    rows = []
    latencies = []
    for case in STRUCTURED_CASES:
        t0 = time.perf_counter()
        result = audit_claim(
            items=case["items"],
            claimed_total=case.get("claimed_total"),
            purpose=case.get("name", ""),
            use_llm_arbitration=False,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000
        latencies.append(elapsed_ms)

        verdict = result["data"]["verdict"] if result["ok"] else {}
        expected = case["expect"]
        got = {
            "decision": verdict.get("decision"),
            "approved": round(verdict.get("approved_amount", -1), 2),
            "rejected": round(verdict.get("rejected_amount", -1), 2),
        }
        decision_ok = got["decision"] == expected["decision"]
        amount_ok = (
            abs(got["approved"] - expected["approved"]) < EPS
            and abs(got["rejected"] - expected["rejected"]) < EPS
        )
        expected_items = case.get("expect_items")
        got_items = [iv.get("decision") for iv in verdict.get("items_adjudication", [])]
        items_ok = None if expected_items is None else got_items == expected_items
        conserve_ok = abs(
            verdict.get("approved_amount", 0.0)
            + verdict.get("rejected_amount", 0.0)
            - verdict.get("claimed_amount", 0.0)
        ) < EPS

        rows.append({
            "name": case["name"],
            "decision_ok": decision_ok,
            "amount_ok": amount_ok,
            "items_ok": items_ok,
            "amount_conserved": conserve_ok,
            "got": got,
            "expect": expected,
            "elapsed_ms": round(elapsed_ms, 2),
            "llm_used": bool(result["data"]["llm_used"]) if result["ok"] else None,
        })

    item_rows = [r for r in rows if r["items_ok"] is not None]
    summary = {
        "scope": "结构化 A 组，规则链路，强制关闭 LLM 仲裁",
        "cases": len(rows),
        "decision_accuracy": round(sum(r["decision_ok"] for r in rows) / len(rows), 4),
        "amount_accuracy": round(sum(r["amount_ok"] for r in rows) / len(rows), 4),
        "item_accuracy": round(sum(r["items_ok"] for r in item_rows) / len(item_rows), 4),
        "amount_conservation_rate": round(sum(r["amount_conserved"] for r in rows) / len(rows), 4),
        "llm_calls": sum(1 for r in rows if r["llm_used"]),
        "latency_ms_avg": round(sum(latencies) / len(latencies), 2),
        "latency_ms_p50": _percentile(latencies, 0.50),
        "latency_ms_p95": _percentile(latencies, 0.95),
        "failed_cases": [r["name"] for r in rows if not (r["decision_ok"] and r["amount_ok"])],
        "caveat": "用例与规则同源，1.0 表示回归覆盖而非真实世界准确率；延迟为单次 audit_claim 的稳态耗时。",
    }

    out_dir = ROOT / "eval" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "rule_summary.json"
    out_path.write_text(
        json.dumps({"summary": summary, "cases": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"明细已写入 {out_path}")


if __name__ == "__main__":
    main()
