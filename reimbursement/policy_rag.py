# -*- coding: utf-8 -*-
"""政策知识库 RAG：把规则库变成可检索的条款库，走「改写 → 混合召回 → 精排 → 引用」全链路。

为什么单独做：
  - 审核记录 RAG 解决"这笔单为什么被拒"，但回答不了"制度规定是多少"；
  - 规则 JSON 是给引擎用的结构化配置，不是给检索用的自然语言条款；
  - 这里把 ``reimbursement_rules.json`` 转成 16 条自包含条款（金额仍以 JSON 为唯一事实来源），
    提供 BM25 + 可选向量 + RRF 融合 + 轻量精排 + 条款引用，供问答/Agent 工具复用。

设计取舍：
  - 向量检索依赖 sentence-transformers，CI 未安装时自动降级 BM25，不阻断；
  - 默认不调 LLM，直接返回抽取式条款答案，数字与引用可核验；
  - 问句先做领域同义词扩展（差旅/打车/发票等），补足短查询的召回。
"""
from __future__ import annotations

import json
import os
import re
import threading
from functools import lru_cache

_RULES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "reimbursement_rules.json")
_VECTOR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "policy_vector_db")
_COLLECTION = "reimbursement_policy"
_MIN_SCORE = 0.08

_SYNONYMS = {
    "住宿": "住宿 酒店 房费 每晚 上限",
    "酒店": "住宿 酒店 房费 每晚",
    "差旅": "住宿 餐饮 交通 报销 标准",
    "打车": "出租 网约车 日限额",
    "出租车": "出租 网约车 日限额",
    "机票": "航空 公务舱 经济舱 机票",
    "飞机": "航空 公务舱 经济舱",
    "吃饭": "餐饮 餐费 日限额 商务宴请",
    "餐费": "餐饮 日限额 早餐 午餐 晚餐",
    "发票": "发票 凭证 重复报销",
    "期限": "提交 期限 超期 30天",
    "过期": "超期 期限 提交",
    "黑名单": "供应商 黑名单 拒付",
    "个人消费": "个人消费 个人用品 不可报销",
    "冲突": "规则冲突 版本 权威 专项条款",
    "杂项": "杂项 其他 机动 明细不清",
}

# 条款关键词加权：短查询里出现这些词时，直接给对应条款加分，避免只靠 BM25 排名。
# 例："软件可以个人购买吗" 不能被"个人"带到禁报条款；"面膜"必须命中禁报条款。
_KEYWORD_BOOST = {
    "lodging.standard": ("住宿标准", "一线城市", "每晚", "上限", "北京", "上海", "深圳",
                         "广州", "杭州", "三亚"),
    "lodging.itemization": ("明细", "房型", "入住晚数", "缺明细"),
    "meals.daily": ("餐饮", "餐费", "早餐", "午餐", "晚餐", "宴请", "日限额"),
    "transport.air": ("机票", "航空", "公务舱", "经济舱"),
    "transport.taxi": ("打车", "出租", "网约车", "出租车"),
    "transport.vehicle": ("自驾", "租车", "公里", "油费"),
    "transport.train": ("高铁", "火车", "二等座", "一等座", "商务座"),
    "business.telecom": ("通讯", "话费", "电话费", "软件"),
    "non_reimbursable": ("不能报销", "不可报销", "不予报销", "禁报", "个人消费",
                         "个人用品", "面膜", "护肤", "化妆品", "礼品", "娱乐", "罚款",
                         "家庭账单"),
    "supplier.blacklist": ("供应商", "黑名单", "XX商贸", "金玉轩"),
    "invoice.uniqueness": ("重复报销", "同一发票", "发票号", "重复提交"),
    "submission.window": ("期限", "多久", "30天", "超期", "过期", "提交"),
    "receipt.threshold": ("凭证", "发票要求", "多少钱", "以上要发票", "单笔"),
    "conflict.strategy": ("冲突", "版本", "权威", "专项条款"),
    "cash.no_reason": ("现金", "无说明", "业务说明"),
    "generic.itemization": ("杂项", "其他", "机动", "待定", "零星", "明细不清"),
    "currency": ("币种", "人民币", "CNY", "货币"),
}

_CATEGORY_HINTS = {
    "住宿": ("住宿", "酒店", "房费", "房型", "每晚"),
    "餐饮": ("餐饮", "餐费", "吃饭", "早餐", "午餐", "晚餐", "宴请"),
    "交通": ("交通", "打车", "出租", "网约车", "机票", "航空", "高铁", "火车", "自驾", "租车"),    "通讯/软件": ("通讯", "话费", "电话费", "软件"),
    "发票": ("发票", "凭证", "重复报销"),
    "供应商": ("供应商", "黑名单"),
    "期限": ("期限", "超期", "30天", "提交"),
    "规则": ("冲突", "版本", "权威"),
}

_POLICY_WORDS = (
    "制度", "规定", "标准", "上限", "额度", "限额", "能报", "可以报", "报销吗",
    "怎么报", "多久", "期限", "超期", "发票", "凭证", "黑名单", "重复", "明细",
    "审批", "币种", "冲突", "超标", "住宿", "餐饮", "交通", "打车", "机票",
    "通讯", "软件", "现金", "个人消费", "礼品", "租车", "自驾",
)
_RECORD_WORDS = ("这笔", "这单", "该笔", "该单", "我那笔", "记录", "审核结果",
                 "被拒", "拒了", "哪笔", "命中规则")


def _rules() -> dict:
    with open(_RULES_PATH, encoding="utf-8") as f:
        return json.load(f)


def build_policy_docs(rules: dict | None = None) -> list[dict]:
    """把规则 JSON 转成自包含条款文档（金额引用 JSON，不二次硬编码）。"""
    r = rules or _rules()
    lod, meals, trans = r["lodging"], r["meals"], r["transport"]
    services = r.get("business_services", {})
    docs: list[dict] = []

    def add(doc_id: str, category: str, title: str, text: str, source: str):
        docs.append({
            "id": doc_id,
            "text": f"{title}：{text}",
            "metadata": {
                "category": category, "title": title, "source": source,
                "effective_date": r.get("last_updated", ""), "authority": 1.0,
            },
        })

    add("lodging.standard", "住宿", "住宿标准",
        f"住宿费按城市分档：普通城市每晚上限 {lod['cap_standard']} 元；"
        f"{'、'.join(lod['high_cost_cities'])} 等城市每晚上限 {lod['cap_high_cost']} 元。"
        f"超出上限的部分不予报销。", "reimbursement_rules.json#lodging")
    add("lodging.itemization", "住宿", "住宿明细要求",
        "住宿报销需提供房型、入住晚数等明细；缺少明细时转人工复核，不会直接通过。",
        "reimbursement_rules.json#lodging")
    add("meals.daily", "餐饮", "餐饮日限额",
        f"餐饮费单日累计上限 {meals['daily_limit']} 元；参考拆分为早餐 {meals['breakdown']['早餐']} 元、"
        f"午餐 {meals['breakdown']['午餐']} 元、晚餐 {meals['breakdown']['晚餐']} 元。"
        f"商务宴请需说明事由。", "reimbursement_rules.json#meals")
    add("transport.air", "交通", "航空/机票标准",
        f"机票默认经济舱；公务舱等高端舱位超过 {trans['airline_high_end_threshold']} 元需补充说明并转人工复核。",
        "reimbursement_rules.json#transport")
    add("transport.taxi", "交通", "出租/网约车限额",
        f"出租汽车、网约车单日累计上限 {trans['taxi_daily_expense_cap']} 元，超出部分不予报销。",
        "reimbursement_rules.json#transport")
    add("transport.train", "交通", "火车/高铁标准",
        "火车默认二等座；一等座、商务座需说明公务原因并转人工复核。",
        "reimbursement_rules.json#transport")
    add("transport.vehicle", "交通", "自驾与租车标准",
        f"自驾按 {trans['personal_vehicle_rate_per_km']} 元/公里报销；"
        f"租车、网约车单日上限 {trans['rental_car_rideshares_daily_cap']} 元。",
        "reimbursement_rules.json#transport")
    add("business.telecom", "通讯/软件", "通讯与软件采购",
        f"通讯费单日上限 {services.get('telecom_daily_cap', 0)} 元；"
        f"软件由公司统一采购，个人购买需单独审批（{services.get('software_rules', '')}）。",
        "reimbursement_rules.json#business_services")
    add("non_reimbursable", "禁报", "不可报销类别",
        f"以下类别不予报销：{'、'.join(r['non_reimbursable_categories'])}。"
        f"个人护理、服饰、化妆品、数码等个人用品同样不可报销。",
        "reimbursement_rules.json#non_reimbursable_categories")
    add("supplier.blacklist", "供应商", "供应商黑名单",
        f"供应商黑名单：{'、'.join(r['supplier_blacklist'])}。命中黑名单的票据整单拒付。",
        "reimbursement_rules.json#supplier_blacklist")
    add("invoice.uniqueness", "发票", "发票唯一性",
        "同一发票号不可重复报销；重复提交视为重复报销，整单拒付并标记风险。",
        "reimbursement_rules.json#invoice_uniqueness")
    add("submission.window", "期限", "报销提交期限",
        f"费用发生后 {r['submission_window_days']} 天内提交报销；超期需转人工复核并说明原因。",
        "reimbursement_rules.json#submission_window_days")
    add("receipt.threshold", "凭证", "发票/凭证要求",
        f"单笔金额 {r['receipt_threshold']} 元以上的费用需提供发票或合规凭证；无凭证转人工复核。",
        "reimbursement_rules.json#receipt_threshold")
    add("conflict.strategy", "规则", "规则冲突裁决",
        f"多条规则冲突时按 {' → '.join(r['conflict_strategy']['precedence'])} 的顺序裁决；"
        f"仍无法判断时转人工复核。", "reimbursement_rules.json#conflict_strategy")
    add("cash.no_reason", "支付", "现金支付要求",
        "现金支付且无业务说明的费用需转人工复核，不能直接通过。",
        "reimbursement_rules.json#red_flags.cash_no_reason")
    add("generic.itemization", "明细", "条目描述要求",
        "条目描述为杂项、其他、机动、待定、零星等笼统表述时，视为明细不清，转人工复核。",
        "reimbursement_rules.json#red_flags.generic_itemization")
    add("currency", "币种", "币种",
        f"系统金额币种为 {r['currency']}，所有金额按人民币计算。",
        "reimbursement_rules.json#currency")
    return docs


def expand_query(query: str) -> str:
    """领域同义词扩展：把短查询补成可检索的词组（确定性，不调 LLM）。"""
    q = (query or "").strip()
    extra = [words for key, words in _SYNONYMS.items() if key in q]
    return " ".join([q] + extra) if extra else q


def infer_category(query: str) -> str:
    for cat, hints in _CATEGORY_HINTS.items():
        if any(h in query for h in hints):
            return cat
    return ""


def is_policy_question(query: str) -> bool:
    """判断是否为"问制度"而非"问某一笔单"；记录指代词优先。"""
    q = query or ""
    if any(w in q for w in _RECORD_WORDS):
        return False
    return any(w in q for w in _POLICY_WORDS)


def _terms(text: str) -> set[str]:
    cleaned = re.sub(r"[^一-鿿\w]", " ", (text or "").lower())
    out: set[str] = set()
    for word in cleaned.split():
        if len(word) <= 3:
            out.add(word)
        else:
            out.update(word[i:i + 2] for i in range(len(word) - 1))
    return out


def _coverage(query: str, text: str) -> float:
    q = _terms(query)
    if not q:
        return 0.0
    return len(q & _terms(text)) / len(q)


# ---------------- 向量后端（可选，CI 无模型时自动跳过） ----------------

_vec_state = {"built": False, "ok": False}
_vec_lock = threading.Lock()


def _embedder():
    from rag.embedder import Embedder
    if "embedder" not in _vec_state:
        _vec_state["embedder"] = Embedder()
    return _vec_state["embedder"]


def _pg_vector_search(query: str, top_k: int) -> list[dict]:
    """pgvector 后端：首次调用时把 17 条条款 embedding 写入 PostgreSQL。"""
    try:
        from reimbursement import policy_vector_pg as pgv
    except Exception:
        return []
    if not pgv.available():
        return []
    with _vec_lock:
        if not _vec_state.get("pg_built"):
            docs = build_policy_docs()
            pgv.upsert(docs, _embedder().encode_batch([d["text"] for d in docs]))
            _vec_state["pg_built"] = True
    try:
        return pgv.search(_embedder().encode(query), top_k=top_k)
    except Exception:
        return []


def _vector_search(query: str, top_k: int) -> list[dict]:
    if os.getenv("POLICY_RAG_VECTOR", "1").strip() == "0":
        return []
    backend = os.getenv("POLICY_VECTOR_BACKEND", "local").strip().lower()
    if backend == "pgvector":
        hits = _pg_vector_search(query, top_k)
        if hits:
            return hits
    try:
        from rag.chroma_store import ChromaStore
        from rag.embedder import Embedder
    except Exception:
        return []
    try:
        with _vec_lock:
            if not _vec_state["built"]:
                store = ChromaStore(collection_name=_COLLECTION, persist_dir=_VECTOR_DIR)
                docs = build_policy_docs()
                store.add_batch([d["id"] for d in docs],
                                _embedder().encode_batch([d["text"] for d in docs]),
                                [d["text"] for d in docs],
                                [d["metadata"] for d in docs])
                _vec_state.update(built=True, ok=True)
                _vec_state["store"] = store
            if not _vec_state["ok"]:
                return []
            qv = _embedder().encode(query)
            return _vec_state["store"].search(qv, top_k=top_k)
    except Exception:
        _vec_state.update(built=True, ok=False)
        return []


@lru_cache(maxsize=1)
def _index():
    from rag.hybrid_search import BM25Scorer
    docs = build_policy_docs()
    bm25 = BM25Scorer()
    bm25.add_corpus([d["text"] for d in docs])
    return docs, bm25, {d["id"]: d for d in docs}


def search_policy(query: str, top_k: int = 5, category: str | None = None) -> list[dict]:
    """混合召回 + RRF 融合 + 轻量精排，返回带引用元数据的条款。"""
    from rag.hybrid_search import reciprocal_rank_fusion

    docs, bm25, id2doc = _index()
    q = expand_query(query)
    if not q.strip():
        return []
    cat = category or infer_category(query)

    bm25_hits = bm25.search(q, top_k=min(20, len(docs)))
    bm25_results = [{"id": docs[i]["id"], "text": docs[i]["text"],
                     "bm25_score": score} for i, score in bm25_hits]
    vec_results = _vector_search(q, top_k=min(20, len(docs)))
    fused = reciprocal_rank_fusion(vec_results, bm25_results) if vec_results else bm25_results

    ranked = []
    for rank, item in enumerate(fused):
        doc = id2doc.get(item.get("id"))
        if not doc:
            continue
        cov = _coverage(q, doc["text"])
        cat_boost = 0.15 if cat and doc["metadata"].get("category") == cat else 0.0
        kw_boost = min(0.36, 0.12 * sum(
            1 for kw in _KEYWORD_BOOST.get(doc["id"], ()) if kw in (query or "")))
        score = 1.0 / (60 + rank + 1) + 0.6 * cov + cat_boost + kw_boost
        ranked.append({
            "id": doc["id"], "text": doc["text"], "score": round(score, 4),
            "coverage": round(cov, 3), "title": doc["metadata"]["title"],
            "category": doc["metadata"]["category"],
            "source": doc["metadata"]["source"],
            "effective_date": doc["metadata"].get("effective_date", ""),
            "via": "hybrid" if vec_results else "bm25",
        })
    ranked.sort(key=lambda x: x["score"], reverse=True)
    return ranked[:top_k]


def answer_policy(query: str, top_k: int = 3, category: str | None = None) -> dict:
    """抽取式回答：只引用检索到的条款，数字可逐条核验；无依据时明确说没有。"""
    hits = search_policy(query, top_k=top_k, category=category)
    if not hits or hits[0]["score"] < _MIN_SCORE or hits[0]["coverage"] <= 0:
        return {
            "ok": True, "intent": "policy_rag", "query": query,
            "answer": "没有检索到明确的制度依据。建议补充城市、类别或金额等信息，或转人工复核。",
            "citations": [], "grounded": False, "retrieval": {"hits": 0, "via": "none"},
        }

    keep = [h for h in hits if h["score"] >= hits[0]["score"] * 0.9][:2]
    lines = ["根据《差旅与费用报销规则库》："]
    for h in keep:
        body = h["text"].split("：", 1)[-1]
        lines.append(f"- {h['title']}：{body}")
    lines.append("依据：" + "；".join(f"{h['title']}（{h['source']}）" for h in keep))
    answer = "\n".join(lines)

    # 引用自检：答案里的数字必须能在引用条款原文中找到，避免抽取过程改写数字。
    cited_text = " ".join(h["text"] for h in keep)
    nums = re.findall(r"\d+(?:\.\d+)?", answer)
    grounded = all(n in cited_text for n in nums)
    return {
        "ok": True, "intent": "policy_rag", "query": query, "answer": answer,
        "citations": [{k: h[k] for k in ("id", "title", "category", "source",
                                          "text", "effective_date")} for h in keep],
        "grounded": grounded,
        "retrieval": {"hits": len(hits), "via": hits[0]["via"],
                      "top_score": hits[0]["score"], "category": infer_category(query)},
    }
