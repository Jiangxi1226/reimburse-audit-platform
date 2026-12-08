# -*- coding: utf-8 -*-
"""复核推翻样本的回流难例池 —— 让"人工终判"真正进入回归门禁。

背景：`record_store.apply_review` 已经把人工终判落回记录并产出统计，但统计只是
"看板"：规则被推翻后没有任何机制阻止同类错误再次发生。这里把
「规则建议 ≠ 人工终判」的样本沉淀成难例池（eval/hard_cases.json），
再由 eval/eval_gate.py 在 CI 中回归，形成"复核 → 难例 → 门禁"的闭环。

设计约束：
  - 只收人工推翻的样本（agreement != agree）；一致样本没有信息量。
  - 以 source_record_id 去重，人工重复回填只更新期望值，不重复堆积。
  - 写盘原子替换；池文件损坏时留证后重建，绝不阻断审核主流程。
  - 默认存 eval/hard_cases.json（随仓库版本化）；测试用
    REIMBURSE_HARD_CASES_PATH 指向临时文件。
"""
from __future__ import annotations

import json
import os
import threading
import time

_DEFAULT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "eval", "hard_cases.json",
)
_lock = threading.Lock()
_LAST_ERROR = ""


def _path() -> str:
    return (os.environ.get("REIMBURSE_HARD_CASES_PATH", "").strip()
            or _DEFAULT_PATH)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _empty() -> dict:
    return {"version": 1, "updated_at": "", "cases": []}


def load() -> dict:
    """读取难例池；损坏文件改名留证并返回空池。"""
    global _LAST_ERROR
    path = _path()
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
            _LAST_ERROR = "难例池结构非法，已忽略"
            return _empty()
        _LAST_ERROR = ""
        return data
    except FileNotFoundError:
        return _empty()
    except json.JSONDecodeError as exc:
        _LAST_ERROR = f"{type(exc).__name__}: {exc}"
        try:
            os.replace(path, f"{path}.corrupt-{int(time.time())}")
        except OSError:
            pass
        return _empty()


def last_error() -> str:
    return _LAST_ERROR


def _save(data: dict) -> None:
    path = _path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}.{threading.get_ident()}"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def add_from_review(record: dict) -> dict:
    """把一条人工复核记录转入难例池；一致样本直接跳过。

    返回 {ok, added, updated, id, total} 或 {ok: False, error}。
    """
    review = (record or {}).get("review") or {}
    agreement = review.get("agreement")
    if agreement == "agree":
        return {"ok": True, "added": False, "updated": False,
                "reason": "规则与人工一致，无信息量"}
    expected = str(review.get("final_decision", "") or "").strip()
    items = (record or {}).get("items") or []
    if not expected or not items:
        return {"ok": False, "error": "记录缺少 items 或人工终判，未入池"}

    case = {
        "id": f"hc_{(record.get('id') or '')[:24]}",
        "source_record_id": record.get("id", ""),
        "created_at": review.get("ts") or _now(),
        "purpose": record.get("purpose", "") or "",
        "items": items,
        "claimed_input": record.get("claimed_input"),
        "rule_decision": record.get("decision", ""),
        "rule_refs": record.get("policy_refs", []) or [],
        "expected_decision": expected,
        "review_note": review.get("note", "") or "",
    }

    try:
        with _lock:
            data = load()
            cases = data.setdefault("cases", [])
            idx = next((i for i, c in enumerate(cases)
                        if c.get("source_record_id") == case["source_record_id"]), None)
            added = idx is None
            if added:
                cases.append(case)
            else:
                cases[idx] = {**cases[idx], **case}
            data["updated_at"] = _now()
            _save(data)
        return {"ok": True, "added": added, "updated": not added,
                "id": case["id"], "total": len(cases)}
    except Exception as exc:  # 池写失败不能影响复核主流程
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:300]}


def stats() -> dict:
    """难例池规模与分布，供 review_stats / 报告展示。"""
    data = load()
    cases = data.get("cases", [])
    by_expected: dict[str, int] = {}
    by_rule: dict[str, int] = {}
    for c in cases:
        exp = c.get("expected_decision", "")
        by_expected[exp] = by_expected.get(exp, 0) + 1
        for ref in c.get("rule_refs", []):
            by_rule[ref] = by_rule.get(ref, 0) + 1
    return {
        "total": len(cases),
        "updated_at": data.get("updated_at", ""),
        "by_expected_decision": by_expected,
        "top_overridden_rules": sorted(by_rule.items(), key=lambda kv: -kv[1])[:5],
    }


def evaluate() -> dict:
    """用当前规则引擎回归难例池：期望决策与引擎决策逐条比对。

    注意：难例池里就是"规则曾经判错"的样本，因此通过率不必是 100%；
    门禁只要求不低于基线，新增失败会直接暴露。
    """
    from reimbursement.service import audit_claim  # 延迟导入，避免环依赖

    rows = []
    for c in load().get("cases", []):
        result = audit_claim(
            items=c.get("items", []),
            claimed_total=c.get("claimed_input"),
            purpose=c.get("purpose", ""),
            use_llm_arbitration=False,
        )
        verdict = (result.get("data") or {}).get("verdict", {}) if result.get("ok") else {}
        got = verdict.get("decision")
        rows.append({
            "id": c.get("id", ""),
            "source_record_id": c.get("source_record_id", ""),
            "expected": c.get("expected_decision", ""),
            "got": got,
            "ok": got == c.get("expected_decision"),
            "rule_refs": c.get("rule_refs", []),
        })
    total = len(rows)
    passed = sum(1 for r in rows if r["ok"])
    return {
        "total": total,
        "passed": passed,
        "accuracy": round(passed / total, 4) if total else None,
        "failed": [r for r in rows if not r["ok"]],
        "cases": rows,
    }
