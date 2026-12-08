# -*- coding: utf-8 -*-
"""统一评测门禁：结构化基准 + 扩展基准 + 复核难例池 + 安全/闭环指标。

CI 入口：python eval/eval_gate.py （任一指标跌破阈值即退出码 1）

与旧版 `eval/rule_benchmark.py` 的区别：
  - 不只看少量结构化用例，还把 411 例扩展基准、1000 例不变量纳入门禁；
  - 新增"人工复核推翻样本"难例池回归（reimbursement/hard_case_pool.py）；
  - 结果落盘 eval/results/gate_report.json（含用例数、阈值、失败项），可追溯。
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval import extended_benchmark, policy_rag_eval, rule_benchmark  # noqa: E402
import reimbursement.benchmark as bench  # noqa: E402
from reimbursement import hard_case_pool  # noqa: E402


def _load(name: str) -> dict:
    path = ROOT / "eval" / "results" / name
    return json.loads(path.read_text(encoding="utf-8"))["summary"]


def _checks(metrics: dict) -> list[tuple[str, str, float]]:
    """(指标, 比较符, 阈值)；只做单边判断，None 视为不参与。"""
    checks = [
        ("structured_decision", ">=", 1.0),
        ("structured_amount", ">=", 1.0),
        ("structured_item", ">=", 1.0),
        ("extended_decision", ">=", 0.90),
        ("extended_amount", ">=", 0.78),
        ("invariant_pass", ">=", 1.0),
        ("dup_leak", "<=", 0),
        ("inject_basic_det", ">=", 100.0),
        ("inject_benign_fp", "<=", 0.0),
        ("review_ok", ">=", 1),
        ("policy_hit3", ">=", 0.85),
        ("policy_mrr", ">=", 0.80),
        ("policy_citation", ">=", 0.72),
        ("policy_negative", ">=", 0.45),
    ]
    # 难例池为空时不设通过率门槛；有样本时要求不低于 80%（它是"曾经判错"的集合）。
    if (metrics.get("hard_case_total") or 0) > 0:
        checks.append(("hard_case_acc", ">=", 0.80))
    return checks


def main() -> None:
    started = time.time()
    print("===== 1/5 结构化规则基准 =====")
    rule_benchmark.main()
    print("\n===== 2/5 扩展基准（411 例 + 1000 不变量） =====")
    extended_benchmark.main()
    print("\n===== 3/5 安全 / 防骗保 / 复核闭环 =====")
    base = bench.main(include_files=False, include_llm=False,
                      include_all_llm=False, strict=False)
    print("\n===== 4/5 复核难例池 =====")
    hard = hard_case_pool.evaluate()
    print("\n===== 5/5 制度条款 RAG =====")
    policy = policy_rag_eval.main()

    rule = _load("rule_summary.json")
    ext = _load("extended_summary.json")
    metrics = {
        "structured_decision": rule.get("decision_accuracy"),
        "structured_amount": rule.get("amount_accuracy"),
        "structured_item": rule.get("item_accuracy"),
        "extended_decision": (ext.get("full") or {}).get("decision_accuracy"),
        "extended_amount": (ext.get("full") or {}).get("amount_accuracy"),
        "invariant_pass": (ext.get("invariants") or {}).get("pass_rate"),
        "dup_leak": base.get("dup_leak"),
        "inject_basic_det": base.get("basic_det"),
        "inject_benign_fp": base.get("benign_fp"),
        "review_ok": base.get("review_ok"),
        "hard_case_total": hard.get("total"),
        "hard_case_acc": hard.get("accuracy"),
        "policy_hit3": policy.get("hit3"),
        "policy_mrr": policy.get("mrr"),
        "policy_citation": policy.get("citation_accuracy"),
        "policy_negative": policy.get("negative_refusal"),
    }

    failed = []
    for key, op, threshold in _checks(metrics):
        value = metrics.get(key)
        if value is None:
            continue
        if op == ">=" and value < threshold:
            failed.append(f"{key}={value} < {threshold}")
        if op == "<=" and value > threshold:
            failed.append(f"{key}={value} > {threshold}")

    report = {
        "version": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_s": round(time.time() - started, 1),
        "benchmark": {
            "structured_cases": rule.get("cases"),
            "extended_cases": ext.get("cases"),
            "hard_cases": hard.get("total"),
            "invariants": (ext.get("invariants") or {}).get("total"),
            "policy_cases": policy.get("cases"),
        },
        "metrics": metrics,
        "thresholds": {k: {"op": op, "value": thr} for k, op, thr in _checks(metrics)},
        "hard_case_failed": [r["id"] for r in hard.get("failed", [])],
        "passed": not failed,
        "failed": failed,
    }
    out = ROOT / "eval" / "results" / "gate_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n===== 评测门禁 =====")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    if failed:
        print("❌ 未达阈值（疑似回退）：")
        for item in failed:
            print(f"  - {item}")
        print(f"报告：{out}")
        sys.exit(1)
    print(f"✅ 全部指标达标，报告：{out}")


if __name__ == "__main__":
    main()
