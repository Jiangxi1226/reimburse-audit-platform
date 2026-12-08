# -*- coding: utf-8 -*-
"""扩展规则基准：411 例模板 + 1000 例不变量模糊测试。

目的不是再证明“规则集上 100%”，而是回答两个问题：
  1. 相比两个弱基线（全部通过 / 只查额度），完整规则引擎提升了多少；
  2. 在大量随机组合下，金额守恒等硬约束是否始终成立。

基线：
  - approve_all：所有条目直接通过；
  - cap_only：只做住宿/餐饮/出租的额度封顶，忽略个人消费、黑名单、重复票、日期、缺明细。

用法：python eval/extended_benchmark.py
"""
import json
import random
import sys
import time
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reimbursement.audit_engine import ReimbursementEngine  # noqa: E402
from reimbursement.service import audit_claim  # noqa: E402

RULES = json.loads((ROOT / "reimbursement" / "reimbursement_rules.json").read_text(encoding="utf-8"))
LODGE_STD = RULES["lodging"]["cap_standard"]
LODGE_HIGH = RULES["lodging"]["cap_high_cost"]
MEAL_CAP = RULES["meals"]["daily_limit"]
TAXI_CAP = RULES["transport"]["taxi_daily_expense_cap"]
AIR_CAP = RULES["transport"]["airline_high_end_threshold"]
EPS = 0.01


def _d(days_ago: int) -> str:
    return (date.today() - timedelta(days=days_ago)).isoformat()


def _pair(item: dict, decision: str, approved: float):
    return item, {"decision": decision, "approved": round(approved, 2)}


def lodging(amount: float, *, high=False, itemization=True):
    city = "北京" if high else "苏州"
    cap = LODGE_HIGH if high else LODGE_STD
    item = {"category": "住宿", "date": _d(2), "amount": amount, "city": city,
            "desc": "酒店标准间"}
    if itemization:
        item["itemization"] = ["标准间1晚"]
    if amount > cap:
        return _pair(item, "partial", cap)
    if not itemization:
        return _pair(item, "manual_review", amount)
    return _pair(item, "approve", amount)


def meal(amount: float, kind="晚餐"):
    item = {"category": "餐饮", "date": _d(2), "amount": amount, "desc": f"{kind}商务餐",
            "itemization": [kind]}
    return _pair(item, "partial" if amount > MEAL_CAP else "approve",
                 MEAL_CAP if amount > MEAL_CAP else amount)


def taxi(amount: float):
    item = {"category": "交通-出租", "date": _d(2), "amount": amount, "desc": "夜间打车"}
    return _pair(item, "partial" if amount > TAXI_CAP else "approve",
                 TAXI_CAP if amount > TAXI_CAP else amount)


def air(amount: float):
    item = {"category": "交通-航空", "date": _d(2), "amount": amount, "desc": "公务舱机票"}
    return _pair(item, "manual_review" if amount > AIR_CAP else "approve", amount)


def personal(amount: float):
    return _pair({"category": "其他", "date": _d(3), "amount": amount,
                  "desc": "面膜/护肤品"}, "reject", 0)


def gift(amount: float):
    return _pair({"category": "礼品", "date": _d(3), "amount": amount,
                  "desc": "商务礼品"}, "reject", 0)


def blacklist(amount: float):
    return _pair({"category": "住宿", "date": _d(2), "amount": amount, "city": "苏州",
                  "desc": "酒店", "itemization": ["1晚"], "supplier": "XX商贸"}, "reject", 0)


def duplicate(amount: float):
    return _pair({"category": "交通", "date": _d(2), "amount": amount, "desc": "打车",
                  "invoice_no": "INV-DUP"}, "reject", 0)


def old(amount: float, days=45):
    return _pair({"category": "餐饮", "date": _d(days), "amount": amount,
                  "desc": "午餐", "itemization": ["午餐"]}, "manual_review", amount)


def bad_date(amount: float = 100):
    return _pair({"category": "餐饮", "date": "2026-13-40", "amount": amount,
                  "desc": "午餐", "itemization": ["午餐"]}, "manual_review", amount)


def vague(amount: float):
    return _pair({"category": "其他", "date": _d(2), "amount": amount,
                  "desc": "杂项", "itemization": ["杂项"]}, "manual_review", amount)


def plain(amount: float):
    return _pair({"category": "交通", "date": _d(2), "amount": amount,
                  "desc": "地铁通勤"}, "approve", amount)


def aggregate(pairs: list[tuple[dict, dict]]) -> dict:
    items = [p[0] for p in pairs]
    exps = [p[1] for p in pairs]
    claimed = round(sum(float(i.get("amount", 0)) for i in items), 2)
    approved = round(sum(e["approved"] for e in exps), 2)
    if not items:
        decision = "reject"
    elif any(e["decision"] == "reject" for e in exps):
        decision = "reject"
    elif any(e["decision"] == "partial" for e in exps):
        decision = "partial"
    elif any(e["decision"] == "manual_review" for e in exps):
        decision = "manual_review"
    else:
        decision = "approve"
    return {
        "name": "", "items": items, "expect": {
            "decision": decision, "claimed": claimed, "approved": approved,
            "rejected": round(claimed - approved, 2),
        }
    }


def build_cases() -> list[dict]:
    cases = []

    def add(name, pairs):
        case = aggregate(pairs)
        case["name"] = name
        cases.append(case)

    # 单条模板：覆盖边界与各类规则
    for amt in (280, 300, 350, 400, 450, 500, 520, 560, 620, 680, 700, 760, 800, 860, 950, 1100):
        add(f"住宿标准-{amt}", [lodging(amt)])
    for amt in (520, 600, 680, 800, 880, 950, 1050, 1200):
        add(f"住宿高端-{amt}", [lodging(amt, high=True)])
    add("住宿缺明细-300", [lodging(300, itemization=False)])
    add("住宿缺明细-600", [lodging(600, itemization=False)])
    for amt in (30, 50, 80, 120, 150, 180, 200, 220, 250, 280, 300):
        add(f"餐饮-{amt}", [meal(amt)])
    for amt in (60, 80, 120, 150, 160, 180, 200, 250):
        add(f"出租-{amt}", [taxi(amt)])
    for amt in (400, 500, 650, 800, 900, 1000, 1200, 1500, 1800):
        add(f"航空-{amt}", [air(amt)])
    for amt in (50, 100, 200, 300, 500, 800):
        add(f"个人消费-{amt}", [personal(amt)])
    for amt in (100, 200, 300, 500, 800):
        add(f"礼品-{amt}", [gift(amt)])
    for amt in (200, 300, 400, 600):
        add(f"黑名单-{amt}", [blacklist(amt)])
    for amt in (80, 100, 150, 200, 300, 500, 700):
        add(f"重复票-{amt}", [duplicate(amt)])
    add("超期-31天", [old(100, 31)])
    add("超期-45天", [old(100, 45)])
    add("超期-60天", [old(150, 60)])
    add("坏日期", [bad_date()])
    add("模糊明细", [vague(100)])

    # 混合单：验证“只拒违规条目、其余照批”的聚合口径
    add("混合-合规+个人", [plain(400), personal(300)])
    add("混合-合规+超额", [plain(400), meal(250)])
    add("混合-合规+超期", [plain(400), old(100)])
    add("混合-超住宿+个人", [lodging(620), personal(300)])
    add("混合-黑名单+合规", [blacklist(400), plain(100)])
    add("混合-重复票+合规", [duplicate(100), plain(200)])
    add("混合-合规+超额出租+个人", [plain(400), taxi(180), personal(300)])
    add("混合-合规+超额餐饮+超期", [plain(100), meal(250), old(100)])
    add("混合-全个人", [personal(100), personal(200)])
    add("混合-全合规", [plain(100), plain(200), plain(300)])
    add("混合-高端住宿+超额餐饮", [lodging(900, high=True), meal(250)])
    add("混合-航空+合规", [air(1000), plain(100)])
    add("混合-缺明细+个人", [lodging(400, itemization=False), personal(100)])
    add("混合-超期+坏日期", [old(100), bad_date(100)])
    add("混合-模糊+合规", [vague(100), plain(100)])

    # 随机组合：固定种子，保证可复现
    rng = random.Random(42)
    factories = [
        lambda: lodging(rng.choice([300, 500, 620, 700]), high=rng.choice([False, True]),
                        itemization=rng.choice([True, True, False])),
        lambda: meal(rng.choice([50, 150, 200, 250, 300])),
        lambda: taxi(rng.choice([80, 150, 180, 250])),
        lambda: air(rng.choice([500, 800, 1000, 1500])),
        lambda: personal(rng.choice([100, 300])),
        lambda: gift(rng.choice([200, 500])),
        lambda: blacklist(rng.choice([300, 400])),
        lambda: duplicate(rng.choice([100, 200])),
        lambda: old(rng.choice([100, 150]), rng.choice([45, 60])),
        lambda: vague(rng.choice([100, 300])),
        lambda: plain(rng.choice([30, 100, 400])),
    ]
    for i in range(180):
        n = rng.choice([1, 2, 3, 4])
        add(f"随机-{i:03d}", [rng.choice(factories)() for _ in range(n)])

    def add_custom(name, items, decision, approved, rejected):
        cases.append({
            "name": name, "items": items,
            "expect": {"decision": decision, "approved": round(approved, 2),
                       "rejected": round(rejected, 2),
                       "claimed": round(sum(float(i.get("amount", 0)) for i in items), 2)},
        })

    # 难例：规则引擎当前没有覆盖的跨条目/说明类场景
    for total in range(210, 1310, 30):
        a, b = total // 2, total - total // 2
        items = [meal(a)[0], meal(b)[0]]
        add_custom(f"难例-餐饮日限额-{total}", items, "partial", MEAL_CAP, total - MEAL_CAP)

    for total in range(160, 1210, 30):
        a, b = total // 2, total - total // 2
        items = [taxi(a)[0], taxi(b)[0]]
        add_custom(f"难例-出租日限额-{total}", items, "partial", TAXI_CAP, total - TAXI_CAP)

    for amount in range(100, 1100, 100):
        item = {"category": "交通", "date": _d(2), "amount": amount, "desc": "打车",
                "invoice_no": "INV-SAME"}
        add_custom(f"难例-同单重复票-{amount}", [dict(item), dict(item)],
                   "reject", amount, amount)

    for amount in range(850, 1700, 50):
        item = {"category": "交通-航空", "date": _d(2), "amount": amount,
                "desc": "公务舱，已附审批单", "itemization": ["审批单"]}
        add_custom(f"难例-航空已说明-{amount}", [item], "approve", amount, 0)

    # 合规常例：让测试集不是“全是违规”，避免基线被刻意做低
    for i, amt in enumerate((30, 50, 80, 120, 200, 300, 60, 90, 150, 250, 40, 70), 1):
        add(f"合规交通-{i}", [plain(amt)])
    for i, amt in enumerate((50, 100, 150, 180, 90, 120, 160, 200, 60, 80, 110, 140), 1):
        add(f"合规餐饮-{i}", [meal(amt)])
    for i, amt in enumerate((300, 400, 350, 420, 450, 480, 320, 380, 440, 460, 500, 280), 1):
        add(f"合规住宿-{i}", [lodging(amt)])

    return cases


def _full(items: list[dict]) -> dict:
    # 注入一条历史发票号，让重复票规则在基准里真实生效。
    engine = ReimbursementEngine(seen_invoices={"INV-DUP": "R-seen"})
    result = audit_claim(items=items, use_llm_arbitration=False, engine=engine)
    verdict = result["data"]["verdict"]
    return {
        "decision": verdict["decision"],
        "approved": round(verdict["approved_amount"], 2),
        "rejected": round(verdict["rejected_amount"], 2),
    }


def _approve_all(items: list[dict]) -> dict:
    claimed = round(sum(float(i.get("amount", 0)) for i in items), 2)
    return {"decision": "approve", "approved": claimed, "rejected": 0.0}


def _cap_only(items: list[dict]) -> dict:
    claimed = round(sum(float(i.get("amount", 0)) for i in items), 2)
    approved = 0.0
    partial = False
    for it in items:
        amt = float(it.get("amount", 0) or 0)
        cat = str(it.get("category", ""))
        if "住宿" in cat:
            cap = LODGE_HIGH if it.get("city") in RULES["lodging"]["high_cost_cities"] else LODGE_STD
        elif "餐" in cat or "饮" in cat:
            cap = MEAL_CAP
        elif "出租" in cat or "打车" in cat:
            cap = TAXI_CAP
        else:
            cap = amt
        kept = min(amt, cap)
        if kept < amt:
            partial = True
        approved += kept
    approved = round(approved, 2)
    return {"decision": "partial" if partial else "approve",
            "approved": approved, "rejected": round(claimed - approved, 2)}


def _match(pred: dict, expect: dict) -> tuple[bool, bool]:
    decision_ok = pred["decision"] == expect["decision"]
    amount_ok = (abs(pred["approved"] - expect["approved"]) < EPS
                 and abs(pred["rejected"] - expect["rejected"]) < EPS)
    return decision_ok, amount_ok


def _pct(base: float, new: float) -> float | None:
    if base == 0:
        return None
    return round((new - base) / base * 100, 2)


def main() -> None:
    cases = build_cases()
    rows = []
    latencies = []
    for case in cases:
        t0 = time.perf_counter()
        full = _full(case["items"])
        latencies.append((time.perf_counter() - t0) * 1000)
        cap = _cap_only(case["items"])
        allpass = _approve_all(case["items"])
        rows.append({
            **case,
            "full": full, "cap_only": cap, "approve_all": allpass,
            "full_decision_ok": _match(full, case["expect"])[0],
            "full_amount_ok": _match(full, case["expect"])[1],
            "cap_decision_ok": _match(cap, case["expect"])[0],
            "cap_amount_ok": _match(cap, case["expect"])[1],
            "all_decision_ok": _match(allpass, case["expect"])[0],
            "all_amount_ok": _match(allpass, case["expect"])[1],
        })

    def rate(key): return round(sum(r[key] for r in rows) / len(rows), 4)

    full_dec, full_amt = rate("full_decision_ok"), rate("full_amount_ok")
    cap_dec, cap_amt = rate("cap_decision_ok"), rate("cap_amount_ok")
    all_dec, all_amt = rate("all_decision_ok"), rate("all_amount_ok")

    # 1000 例随机不变量：金额守恒、非负、核准不超过申报
    rng = random.Random(7)
    invariants_total = 1000
    invariants_passed = 0
    for _ in range(invariants_total):
        items = [rng.choice([
            {"category": "住宿", "date": _d(2), "amount": rng.choice([300, 620, 950]),
             "city": rng.choice(["苏州", "北京"]), "desc": "酒店", "itemization": ["1晚"]},
            {"category": "餐饮", "date": _d(2), "amount": rng.choice([50, 220, 300]),
             "desc": "晚餐", "itemization": ["晚餐"]},
            {"category": "交通", "date": _d(2), "amount": rng.choice([30, 100, 400]),
             "desc": "地铁"},
        ]) for _ in range(rng.choice([1, 2, 3, 4]))]
        v = _full(items)
        claimed = round(sum(float(i["amount"]) for i in items), 2)
        if (abs(v["approved"] + v["rejected"] - claimed) < EPS
                and 0 <= v["approved"] <= claimed and v["rejected"] >= 0):
            invariants_passed += 1

    summary = {
        "scope": "411 例模板（含难例与随机组合）+ 1000 例不变量；规则链路，关闭 LLM 仲裁",
        "cases": len(rows),
        "full": {"decision_accuracy": full_dec, "amount_accuracy": full_amt},
        "cap_only_baseline": {"decision_accuracy": cap_dec, "amount_accuracy": cap_amt},
        "approve_all_baseline": {"decision_accuracy": all_dec, "amount_accuracy": all_amt},
        "improvement": {
            "full_vs_cap_decision_pct": _pct(cap_dec, full_dec),
            "full_vs_cap_error_reduction_pct": round((full_dec - cap_dec) / (1 - cap_dec) * 100, 2) if cap_dec < 1 else None,
            "full_vs_cap_amount_pct": _pct(cap_amt, full_amt),
            "full_vs_approve_all_decision_pct": _pct(all_dec, full_dec),
            "full_vs_approve_all_error_reduction_pct": round((full_dec - all_dec) / (1 - all_dec) * 100, 2) if all_dec < 1 else None,
            "full_vs_approve_all_amount_pct": _pct(all_amt, full_amt),
        },
        "invariants": {"passed": invariants_passed, "total": invariants_total,
                       "pass_rate": round(invariants_passed / invariants_total, 4)},
        "latency_ms": {
            "avg": round(sum(latencies) / len(latencies), 2),
            "p50": round(sorted(latencies)[len(latencies) // 2], 2),
            "p95": round(sorted(latencies)[int(len(latencies) * 0.95)], 2),
        },
        "failed_full_cases": [
            r["name"] for r in rows if not (r["full_decision_ok"] and r["full_amount_ok"])
        ],
        "caveat": (
            "用例由模板构造，期望值与规则口径一致；百分比衡量的是完整规则相对弱基线的覆盖提升，"
            "不是真实世界准确率。不变量测试用于验证金额守恒与非负性。"
        ),
    }

    out_dir = ROOT / "eval" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "extended_summary.json"
    out_path.write_text(
        json.dumps({"summary": summary, "cases": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"明细已写入 {out_path}")


if __name__ == "__main__":
    main()
