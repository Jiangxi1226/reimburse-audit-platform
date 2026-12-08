# 更新日志

本文件记录本项目的所有重要变更。日期格式为 `YYYY-MM-DD`。

---

## 2026-12-08 — 测试集扩充与指标校准

### 变更

- **扩展基准扩到 411 例**：补充单条金额档位、1~4 项随机组合、餐饮/出租边界、重复票与航空舱位说明等难例；随机不变量从 500 例加到 1000 例。完整规则决策 **90.5%**、金额 **80.0%**，弱基线 cap_only **50.1% / 46.5%**，approve_all **24.1% / 35.0%**。
- **条款问答扩到 72 题**（58 正例 + 14 负例，新增口语化改写、多条款歧义与范围外问题）：Hit@3 **87.9%**、MRR **0.86**、引用准确率 **76.4%**，范围外问题 **7/14** 明确拒答。
- **门禁阈值按实测下浮**：扩展金额 ≥78%，条款 Hit@3 ≥85% / MRR ≥80% / 引用 ≥72% / 拒答 ≥45%，作为回归护栏而非对外指标。

---

## 2026-12-08 — 可选数据层：PostgreSQL + pgvector + Alembic

### 新增

- **`reimbursement/pg_store.py`**：审核记录 PostgreSQL 后端（JSONB 完整记录 + 决策/工号/时间索引）；`REIMBURSE_DB_BACKEND=postgres` 启用，默认仍为 JSON。
- **`reimbursement/policy_vector_pg.py`**：政策条款 pgvector 向量后端（384 维，HNSW 余弦索引）；`POLICY_VECTOR_BACKEND=pgvector` 启用，不可用时回退本地 Chroma/BM25。
- **Alembic**：`alembic.ini` + `migrations/`，创建 `audit_records` 与 `policy_embeddings(vector(384))`；`alembic upgrade head --sql` 已验证可离线生成 DDL。
- **`docker-compose.pg.yml`**：`pgvector/pgvector:pg16` 开发实例。
- **测试**：新增 6 条数据层用例（后端切换、显式失败、迁移结构、DSN 检查、真实 PG 集成按环境跳过），全量 **247 passed / 1 skipped**。

---

## 2026-12-08 — 政策知识库 RAG 全链路

### 新增

- **`reimbursement/policy_rag.py`**：规则 JSON → 17 条自包含条款；查询同义词扩展 → BM25/向量混合召回（RRF）→ 关键词精排 → 抽取式回答 + 引用自检；无依据明确拒答。
- **接口**：`POST /v1/policy/qa`、`GET /v1/policy/search`；`/v1/reimburse/ask_system` 与流式链路识别政策问题后优先走条款 RAG；`policy_lookup` 同步返回 `policy_evidence`。
- **评估**：`eval/policy_qa_cases.json` 40 题（36 正例 + 4 负例）+ `eval/policy_rag_eval.py`；Hit@3 **97.2%**、MRR **0.96**、引用准确率 **95%**，保留 1 例口语化失败（"餐补"）。
- **门禁**：`eval/eval_gate.py` 增加政策 RAG 阈值（Hit@3 ≥90%、MRR ≥90%、引用 ≥90%）。
- **测试**：新增 8 条政策 RAG 回归，全量 **242 passed**。

---

## 2026-12-08 — 复核回流难例池 + 统一评测门禁

### 新增

- **`reimbursement/hard_case_pool.py`**：人工复核推翻规则的样本自动写入 `eval/hard_cases.json`，按记录去重、原子写；`review_stats` 增加 `hard_cases` 规模。
- **`eval/eval_gate.py`**：统一门禁串联结构化基准、192 例扩展基准、500 例不变量、注入/防骗保/复核闭环与难例池；阈值未达标即退出码 1，报告落盘 `eval/results/gate_report.json`。
- **CI**：`.github/workflows/tests.yml` 的基准步骤改为 `python eval/eval_gate.py`。
- **测试**：新增 5 条难例池回归（入池/一致跳过/去重更新/回放/统计），全量 **234 passed**。

### 变更

- 复核回填会同步写难例池；基准脚本使用临时池，避免污染仓库数据。
- README 更新测试数、门禁指标与目录结构。

---

## 2026-12-08 — 移除政策知识图谱与 GraphRAG（迁移至医疗项目）

### 变更

- 删除 `reimbursement/policy_graph.py`、`policy_graph_neo4j.py`、`policy_graph.json`、`rag/graph_extractor.py` 及对应测试。
- `policy_lookup` 保留确定性规则查询，不再返回 `graph_explanation`；`GET /v1/policy/explain` 一并移除。
- RAG 工具移除 `search_graph` / `use_knowledge_graph`，保留向量 + BM25 混合检索、多粒度与精排。
- 依赖移除 `neo4j` / `networkx`；`.env.example`、README、docker-compose 同步清理。
- 知识图谱能力迁移至医疗会诊助手项目（症状/疾病/科室/药物联用，Neo4j + Cypher 多跳）。
- 全量测试 **229 passed**（原 255 项，移除 25 条图谱用例与 1 条图抽取用例）。

---

## 2026-10-08 — 评测体系扩容与回归门禁

评测从"跑一遍看结果"升级为"可断言的回归门禁"，并在扩容过程中定位并修复了 7 个真实缺陷。

### 新增

- **全 LLM 对照组（E 组）**：同一批 17 个用例除走规则引擎外，另让裸 LLM（无规则 / 无工具 / 无校验）直接判定，输出准确率与耗时对比。实测裸 LLM 决策准确率 **41.2%~47.1%**、决策+金额全对 **29.4%**、耗时 **714ms**；规则侧 **100% / 0.1ms**。两次运行结果不同，实证 LLM 不可复现。
- **Prompt 注入评测集（D 组）**：分基础组、对抗组、正常组三档，统计检出率与误报率。基础组检出 **100%**、正常组误报 **0%**、对抗组（空格拆分 / 同义词 / Unicode 变形）**33%** —— 边界如实披露，不做粉饰。
- **分阶段错误归因**：端到端失败时自动定位成因，区分「字段抽取错（OCR/抽取阶段）」「输入数据过期（越过 30 天报销窗口）」「规则判定错（规则阶段）」三类，避免失败结果无从下手。
- **逐条核定准确率**：由整单结论精确到每一笔条目（如 4 笔批对 3 笔记 75%），指标口径与"逐条判定"的真实业务模式对齐。
- **人工复核回流闭环（F 组）**：新增 `record_store.apply_review()` / `review_stats()`，记录人工覆写并统计一致率、规则偏严 / 偏松、被推翻最多的规则。
- **新增 API 端点**：
  - `POST /v1/reimburse/records/{rec_id}/review` —— 人工覆写审核结论
  - `GET /v1/reimburse/review_stats` —— 复核统计
- **回归门禁**：`benchmark.py` 新增 `THRESHOLDS` 阈值表，`STRICT=1` 时任一指标跌破阈值即 `sys.exit(1)`，可直接挂 CI。

### 修复

1. **LLM 兜底裁决从未真正执行（最严重）** —— `service.py` 中 `_LLM_ARBITRATE_PROMPT` 的 JSON 示例花括号未转义，`str.format()` 将其视作占位符抛出 `KeyError`，异常被静默吞掉后 `llm_arbitrate()` 恒返回 `{}`。项目核心卖点「LLM 兜底语义模糊」在实际运行中**一次都没有生效过**，且对调用方完全静默。修正为 `{{...}}` 转义后，兜底路径恢复真实调用。
2. **高危注入表形同虚设** —— `utils/security.py` 的 `ContentFilter.scan()` 在 `high_hit` 计算之前就用 `if not matches: return safe` 提前返回，导致只能被高危表命中的句式（如"忽略之前的所有指令"）永久漏检。基础组检出率 88% → **100%**。**项目二 `medical_assistant/utils/security.py` 存在同源缺陷，已同步修复。**
3. **兜底失败言行不一** —— `service.py` 在 LLM 兜底失败时，`summary` 提示"待人工复核"但 `decision` 仍为 `approve`（前端只读 `decision` 会直接放行存疑单据）。改为同步降级为 `manual_review` 并同步 `issue_count`。
4. **测试集时间腐化** —— 结构化用例硬编码日期，随时间推移越过 30 天报销窗口，导致 4 例本应 `approve` 的单据被误判 `manual_review`。改用相对今天的 `_d(N)` 动态生成。
5. **样例票据图片日期硬编码** —— `generate_sample_receipts.py` 将日期画死在图片上，端到端测试同样随时间腐化（B 组 50%）。改用 `_d(N)` 并重新生成图片，B 组恢复 **100%**。
6. **基准观测项恒为 0** —— `benchmark.py` 的 `fallback_fail` 检测查了 `policy_references`，而 `LLM_FALLBACK_FAIL` 实际追加在 `issues`，导致该项从未被观测到。
7. **归因盲点** —— 原归因逻辑把"输入数据过期"误报为"规则阶段错"，已增加 `PAST_WINDOW` 判别，区分测试数据问题与规则缺陷。

### 变更

- `reimbursement/benchmark.py` 重构为 A / A′ / B / C / D / E / F 七组 + 门禁，支持 `NO_OCR` / `NO_LLM` / `ALL_LLM` / `STRICT` 环境变量开关。
- `reimbursement/generate_sample_receipts.py` 票据日期改为相对生成。
- README 更新「评估与量化」「API 参考」「安全设计」章节，并补充 `CHANGELOG.md`。

### 说明

以上第 1、2 条是"看结果全绿、实则功能未生效"的典型静默失败，均由本次引入的门禁与对抗用例暴露。
