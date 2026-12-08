# -*- coding: utf-8 -*-
"""政策知识库 RAG 检索评估：Hit@1 / Hit@3 / MRR / 引用准确率 / 拒答准确率。

零 LLM、零 OCR；默认关闭向量（BM25 + 关键词精排），保证 CI 可复现。
本地想测混合召回可设 POLICY_RAG_VECTOR=1（需 sentence-transformers）。

用法：python eval/policy_rag_eval.py
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# 默认 BM25：CI 没有 embedding 模型，指标必须可复现；本地可显式打开向量。
os.environ.setdefault("POLICY_RAG_VECTOR", "0")

from reimbursement import policy_rag  # noqa: E402


def main() -> dict:
    cases = json.loads((ROOT / "eval" / "policy_qa_cases.json").read_text(encoding="utf-8"))
    rows = []
    for case in cases:
        hits = policy_rag.search_policy(case["query"], top_k=3)
        ids = [h["id"] for h in hits]
        expected = case.get("expected") or []
        rank = 0
        if expected:
            for i, doc_id in enumerate(ids, start=1):
                if doc_id in expected:
                    rank = i
                    break
        answered = policy_rag.answer_policy(case["query"])
        cited = [c["id"] for c in answered.get("citations", [])]
        rows.append({
            "id": case["id"], "query": case["query"], "expected": expected,
            "got": ids, "rank": rank,
            "hit1": bool(expected) and rank == 1,
            "hit3": bool(expected) and 1 <= rank <= 3,
            "mrr": round(1.0 / rank, 4) if rank else 0.0,
            "answered": bool(cited),
            "citation_ok": (not expected and not cited) or (bool(expected) and bool(set(cited) & set(expected))),
            "grounded": bool(answered.get("grounded")),
        })

    positive = [r for r in rows if r["expected"]]
    negative = [r for r in rows if not r["expected"]]
    n = len(positive) or 1
    summary = {
        "scope": "政策条款问答，BM25 + 关键词精排（可通过 POLICY_RAG_VECTOR=1 切换混合召回）",
        "cases": len(rows),
        "positive_cases": len(positive),
        "hit1": round(sum(r["hit1"] for r in positive) / n, 4),
        "hit3": round(sum(r["hit3"] for r in positive) / n, 4),
        "mrr": round(sum(r["mrr"] for r in positive) / n, 4),
        "citation_accuracy": round(sum(r["citation_ok"] for r in rows) / len(rows), 4),
        "grounded_rate": round(sum(r["grounded"] for r in rows) / len(rows), 4),
        "negative_refusal": round(
            sum(1 for r in negative if not r["answered"]) / (len(negative) or 1), 4),
        "failed": [r["query"] for r in rows if r["expected"] and not r["hit3"]],
    }
    out = ROOT / "eval" / "results" / "policy_rag_summary.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "cases": rows}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"明细已写入 {out}")
    return summary


if __name__ == "__main__":
    main()
