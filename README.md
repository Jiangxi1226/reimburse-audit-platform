<div align="center">

# 🧾 财务报销审核平台

**规则引擎优先 + LLM 兜底的报销审核系统**

<p>
  <a href="https://github.com/Jiangxi1226/reimburse-audit-platform/actions/workflows/tests.yml"><img alt="tests" src="https://github.com/Jiangxi1226/reimburse-audit-platform/actions/workflows/tests.yml/badge.svg"></a>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11+-ffd43b?style=flat-square&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.100+-009688?style=flat-square&logo=fastapi&logoColor=white">
  <img alt="VectorStore" src="https://img.shields.io/badge/VectorStore-SQLite%2BFAISS-9b59b6?style=flat-square">
  <img alt="RAG" src="https://img.shields.io/badge/Multi--Modal-RAG-3b82f6?style=flat-square">
  <img alt="MCP" src="https://img.shields.io/badge/Protocol-MCP-7c3aed?style=flat-square">
  <img alt="License" src="https://img.shields.io/badge/License-MIT-green?style=flat-square">
</p>

**票据识别 · 发票查重 · 供应商黑名单 · 金额交叉核对 · LLM 兜底裁决**

</div>

---

## 📖 项目简介

这是一个面向企业报销审核场景的系统。员工提交报销单据时提供发票凭证、报销信息和手填条目三部分内容，系统先用规则引擎逐条检查发票唯一性、供应商黑名单、金额交叉核对、要素完整性和行程一致性等；规则无法判断的模糊情况，再交给 LLM 补充裁决。

人工审核报销单时，标准容易不一致，后续也难追溯。这个项目把确定性的判断交给规则引擎，规则覆盖不到的部分再使用模型，并在每条结论上标明来源，方便复核和审计。制度条款问答、可选 PostgreSQL 数据层和评测门禁也可以按需启用。

---

## ✨ 核心特性

### 规则优先，模型兜底

| 机制 | 说明 |
| --- | --- |
| 规则引擎 | 发票唯一性（拦截重复报销）、供应商黑名单、金额交叉核对、要素完整性与一致性、行程逻辑校验等由确定性规则判断 |
| 逐条判定 | 每个条目分别给出「通过 / 异常 / 需人工」结论和理由，不只是给整单一个结果 |
| LLM 兜底 | 只在规则无法覆盖时调用模型，例如解释性例外或模糊描述，结果会单独标注来源 |

### 制度条款 RAG

- 规则库直接转成 17 条自包含条款，金额仍以 `reimbursement_rules.json` 为唯一来源，不重复维护。
- 流程：查询扩展（差旅、打车、发票等）→ BM25 / 向量混合召回（RRF）→ 关键词精排 → 抽取式回答 + 引用自检；没有依据时明确拒答。
- 72 题条款问答（含 14 道范围外问题）：Hit@3 87.9%、MRR 0.86、引用准确率 76.4%；范围外问题 7/14 明确拒答，其余只给出相邻条款和出处。
- 接口为 `/v1/policy/qa` 和 `/v1/policy/search`；Agent 的 `policy_lookup` 同步返回条款引用。

### 可选数据层：PostgreSQL + pgvector

- 记录后端可切换：`REIMBURSE_DB_BACKEND=json`（默认，零依赖）或 `postgres`；用 JSONB 存完整记录，决策、工号、时间列建索引。
- 通过 Alembic 管理 schema：`audit_records` 和 `policy_embeddings(vector(384))`，HNSW 余弦索引；`alembic upgrade head --sql` 可以在不连库的情况下检查 DDL。
- 条款向量可切换 pgvector（`POLICY_VECTOR_BACKEND=pgvector`）；向量库不可用时自动回退到本地向量 / BM25，不影响问答。
- 用 `docker compose -f docker-compose.pg.yml up -d` 启动数据库，迁移后即可切换；不配置时不会触碰 PostgreSQL。

### 权限与审计

- **权限闸门**：模型只输出审计意图，由 Runtime 执行。七道闸门依次检查工具白名单（未注册即拒绝）、身份、角色与 Scope、参数 Schema（含路径越界）、风险分级、人工审批、限流与预算，结果分为 `ALLOW / CONFIRM / DENY` 三档。
- **执行后治理**：返回结果会递归脱敏手机号、证件号、银行卡和金额；操作写入审计记录；幂等和预算状态保存在 SQLite，进程重启后仍然有效；写操作可以登记回滚钩子。
- **提示词注入防护**：输入和检索结果双向扫描，高危指令会被隔离并加上分界符号。

### 复核回流与评测门禁

- 人工复核终判和规则不一致的样本会自动写入 `eval/hard_cases.json`，按记录去重、原子写，写失败不影响复核主流程。
- `eval_gate.py` 用当前规则逐条回放难例池，新增失败会直接暴露出来。
- 统一门禁覆盖结构化审核、扩展基准、1000 例不变量、注入基础组和防骗保等指标，任一项跌破阈值即 CI 失败，报告写入 `gate_report.json`。

### 工程实现

- 流式接口检测到客户端断开后会停止模型生成，避免继续消耗 token。
- 同步 LLM 流通过后台线程和队列转成异步迭代，流式输出期间不会阻塞事件循环。
- 限流器带定期清理和用户数上限，上传任务表和权限闸门内部状态也都有上限，避免内存持续增长。
- 提供多阶段构建的 `Dockerfile` 和 `docker-compose.yml`，数据通过卷持久化。

### 多模态与 RAG 底层

- 支持 PDF、Word、Excel、PPT、图片和 OCR 解析，检索采用向量 + BM25 双路召回并经 RRF 融合，再做精排和冲突检测。
- 票据图片会识别出发票号、金额、供应商、日期等字段。
- 向量库由 SQLite（WAL 模式，事务提交即落盘）和 FAISS（内存索引，每次变更从 SQLite 重建）组成，没有使用 ChromaDB，避免其异步 compaction 导致段文件未及时落盘的问题。

### 模型配置

- 支持任意 OpenAI 兼容接口，例如 DeepSeek、通义、Kimi 或本地 vLLM。
- `base_url`、`api_key` 和模型名可随时修改，热更新后无需重启。
- 未配置模型时，右上角「API配置」会提示补充配置。

---

## 🏗️ 系统架构

```text
员工提交报销单据（发票凭证 + 报销信息 + 手填条目）
   │
   ▼
[入口]  /v1/reimburse · 三要素校验 · 输入扫描
   │
   ▼
[解析层]  票据识别（识图 / OCR）→ 结构化字段
   │
   ▼
[规则引擎]  发票查重 → 供应商黑名单 → 金额交叉核对 → 要素一致性 → 行程校验
   │
   ├─ 命中硬性规则 ──→ 直接判定（通过 / 异常 / 需人工），归因 = 规则
   └─ 规则未覆盖   ──→ LLM 兜底裁决，归因 = 模型
   │
   ▼
[权限闸门]  模型意图 → Runtime 校验（ALLOW / CONFIRM / DENY）→ 脱敏 / 审计 / 回滚
   │
   ▼
[输出]  逐条结论 + 理由 + 归因标签 + 审计记录
```

制度条款问答走独立链路：`/v1/policy/qa` → 条款库 → 查询扩展 → 混合召回 + RRF → 精排 → 抽取式回答与引用检查。

---

## 🔄 核心流程

### 1. 发票唯一性

系统记录已经提交过的发票号，同一发票再次提交会返回 `DUPLICATE_INVOICE`，拦截重复报销。

### 2. 供应商黑名单

命中黑名单供应商时直接返回 `BLACKLISTED_SUPPLIER`，不再进入后续流程。

### 3. 权限闸门

```text
[模型]  ── 只输出审计意图（意图 JSON）
           │
           ▼
[Runtime]  ── 七道闸门：白名单 → 身份 → 角色/Scope → 参数 Schema → 预算 → 风险分级 → 审批
           │  ├─ 全部通过 → ALLOW
           │  ├─ 高危写操作 → CONFIRM（人工确认令牌，15 分钟内有效）
           │  └─ 任一不通过 → DENY（未注册操作默认拒绝）
           ▼
[registry.execute]  ── 唯一执行入口
           ▼
[执行后]  ── 结果脱敏 · 审计落库 · 幂等/预算持久化 · 写操作登记回滚钩子
```

### 4. 提示词注入防护

输入先由 `ContentFilter` 扫描，结合已知攻击模式和高危指令特征库判断；命中高危指令时隔离为 `〔标记为数据〕`，并用分界符号隔开用户输入和系统指令。

### 5. 人工复核回流

`POST /v1/reimburse/records/{rec_id}/review` 覆写审核结论并回流统计。若人工终判和规则不一致，样本会写入 `eval/hard_cases.json`；`GET /v1/reimburse/review_stats` 汇总一致率、规则偏严偏松、被推翻最多的规则以及难例池规模。

---

## 📦 技术栈

| 层 | 技术 |
| --- | --- |
| 后端 | Python 3.11+ · FastAPI · Uvicorn |
| LLM | OpenAI 兼容客户端，可切换厂商 |
| 向量库 | SQLite（WAL 持久层）+ FAISS（内存索引），可选 pgvector |
| 业务库 | SQLite（知识库 / 审计记录 / 幂等与预算状态），可选 PostgreSQL（JSONB） |
| 部署 | Docker（多阶段构建）+ docker-compose |
| 前端 | React 18 · TypeScript · Vite（构建产物由 FastAPI 托管） |
| 文档解析 | pdf-parse / pdfjs-dist / tesseract.js / canvas |

---

## 🚀 快速开始

### 环境要求

- Python 3.11+
- Node.js 18+（构建 React 工作台）
- 任意 OpenAI 兼容的 LLM API，用于识图兜底和规则漏洞裁决

### 安装

```bash
# 1. 克隆仓库
git clone https://github.com/Jiangxi1226/reimburse-audit-platform.git
cd reimburse-audit-platform

# 2. 安装 Python 依赖
pip install -r requirements.txt

# 3. 构建 React 工作台
cd frontend && npm install && npm run build && cd ..

# 4. 配置 LLM（两种方式任选）
cp .env.example .env            # 或直接在界面右上角「API配置」填写
```

后端优先托管 `frontend/dist`，没有构建时自动回退到旧版 `frontend/reimburse.html`。前端开发模式运行 `cd frontend && npm run dev`，Vite 会把 `/v1` 和 `/setup` 代理到 `http://127.0.0.1:8000`。

`base_url` 必填且必须是 `https`，`api_key` 和模型名必填；三者均可随时更改，热更新后无需重启。

### 测试与基准

```bash
# 回归测试（404 项：规则 / 安全 / 扩展基准 / 难例池 / 条款 RAG / 数据层；1 条 PG 集成按环境跳过）
pytest tests/ -v

# 统一评测门禁（CI 使用：结构化 + 扩展基准 + 难例池 + 条款 RAG + 安全 / 闭环）
python eval/eval_gate.py

# 制度条款 RAG 检索评估（Hit@1/3、MRR、引用准确率、拒答）
python eval/policy_rag_eval.py

# 规则链路快速基准（零 LLM、零 OCR，秒级）
python eval/rule_benchmark.py

# 扩展基准 + 1000 例随机不变量（零 LLM、零 OCR）
python eval/extended_benchmark.py

# 全量基准（含 OCR 与 LLM）
python reimbursement/benchmark.py
```

`tests/conftest.py` 提供了构造用的假 key，纯逻辑用例不需要真实密钥；涉及真实模型或向量模型的集成用例仍需要完整依赖。

### 启动

```bash
# 方式一：本地启动
uvicorn api:app --port 8000

# 方式二：Docker（推荐）
docker compose up -d
```

打开 [http://localhost:8000/reimburse](http://localhost:8000/reimburse) 进入报销审核工作台（React 页面，`frontend/dist` 缺失时回退旧版页面）。

**可选：启用 PostgreSQL + pgvector 数据层**

```bash
docker compose -f docker-compose.pg.yml up -d
export DATABASE_URL=postgresql://reimburse:reimburse123@127.0.0.1:5432/reimburse
export REIMBURSE_DB_BACKEND=postgres
export POLICY_VECTOR_BACKEND=pgvector      # 可选：政策条款向量走 pgvector
alembic upgrade head
```

不配置时默认使用 JSON 记录 + 本地向量 / BM25，功能不受影响。`alembic upgrade head --sql` 可以在不连库的情况下生成并检查迁移 SQL。

---

## 🔌 MCP 接入

除 HTTP API 外，项目还提供了一个 MCP Server，支持 MCP 的客户端（如 Claude Desktop、Cursor 或其他 Agent）可以直接调用报销审核能力。

```bash
python mcp_server.py        # 以 stdio 方式启动 MCP Server
python mcp_client_demo.py   # 不安装客户端也能自检整条链路
```

暴露的能力：

| 类型 | 名称 | 说明 |
| --- | --- | --- |
| tool | `audit_claim` | 审核报销条目或票据，返回结构化结论 |
| tool | `parse_receipt` | 解析票据为结构化字段并校准金额 |
| tool | `policy_lookup` | 查询报销规则（确定性，无 LLM） |
| resource | `policy://rules` | 规则库只读，客户端可读取作为上下文 |
| resource | `policy://capabilities` | 能力清单与身份基线 |

MCP 客户端传来的只是调用意图，实际执行仍然经过 `ToolRegistry.execute()` 和 `RuntimeGuard` 的七道闸门，没有新增绕过权限检查的通道。

身份由部署方通过环境变量指定，不在请求中接受客户端自报角色：

```bash
MCP_USER_ROLE=analyst MCP_USER_ID=alice python mcp_server.py
# REIMBURSEMENT_LLM_FALLBACK=0 可关闭 LLM 兜底，整条链路可离线运行
```

Claude Desktop 配置示例：

```json
{
  "mcpServers": {
    "reimbursement-audit": {
      "command": "python",
      "args": ["D:/path/to/reimburse-audit-platform/mcp_server.py"],
      "env": { "MCP_USER_ROLE": "analyst", "PYTHONIOENCODING": "utf-8" }
    }
  }
}
```

---

## 📡 API 参考

### 报销审核

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `POST` | `/v1/reimburse` | 提交报销单据进行审核（票据 + 报销信息 + 手填条目） |
| `POST` | `/v1/reimburse/ask` | 基于单据提问 |
| `POST` | `/v1/reimburse/ask_system` | 系统级审查询问 |
| `POST` | `/v1/reimburse/ask_system/stream` | 审查询问（SSE 流式） |
| `GET` | `/v1/reimburse/records` | 查询历史审核记录 |
| `GET` | `/v1/reimburse/records/{rec_id}` | 查询单条审核记录 |
| `POST` | `/v1/reimburse/records/{rec_id}/review` | 人工复核，覆写结论并回流统计 |
| `GET` | `/v1/reimburse/review_stats` | 复核统计（一致率、规则偏严偏松、被推翻最多的规则、难例池规模） |
| `POST` | `/v1/policy/qa` | 政策条款问答（抽取式回答 + 引用 + 检索元数据） |
| `GET` | `/v1/policy/search` | 政策条款检索（不生成，供调试或 Agent 使用） |

### 基础能力与知识库

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `POST` | `/v1/chat` | 对话问答 |
| `POST` | `/v1/upload` | 文档入库 |
| `GET` | `/v1/upload/status/{task_id}` | 上传任务状态 |
| `POST` | `/v1/workflow` | 工作流问答 |
| `GET` | `/v1/stats` | 知识库统计 |
| `POST` | `/v1/eval` | 离线评估 |

### 系统

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/health` | 健康检查 |
| `GET` | `/reimburse` | React 报销审核工作台（`frontend/dist` 缺失时回退旧版页面） |
| `GET` | `/setup` | 首次配置引导页 |
| `POST` | `/setup` | 保存 LLM 配置（热更新） |

---

## 🗂️ 目录结构

```text
reimburse-audit-platform/
├── api.py                        # FastAPI 服务入口（全部 HTTP 端点）
├── frontend/                     # React 18 + TypeScript + Vite 工作台
│   ├── src/
│   │   ├── App.tsx               #   上传 / 明细 / 结果 / 历史 / 问答状态编排
│   │   ├── api.ts                #   multipart 提交、记录检索、NDJSON 流解析
│   │   └── components/           #   Upload / Items / Result / History / QA / Settings
│   ├── dist/                     #   生产构建产物（FastAPI 优先托管）
│   ├── reimburse.html            #   旧版单文件页面（dist 缺失时回退）
│   └── vite.config.ts            #   /v1、/setup 代理到 8000
├── reimbursement/                # 报销业务核心
│   ├── audit_engine.py           #   规则引擎（逐条判定）
│   ├── invoice_parser.py         #   票据 / 发票解析
│   ├── service.py                #   审核服务（规则 → LLM 兜底编排）
│   ├── record_store.py           #   记录存储（已见发票集合）
│   ├── rag_store.py              #   报销知识库向量检索
│   ├── reimbursement_rules.json  #   规则配置（额度唯一来源）
│   ├── policy_rag.py             #   政策条款 RAG（查询扩展 / 混合召回 / 精排 / 引用）
│   ├── pg_store.py               #   PostgreSQL 记录后端（JSONB，可选）
│   ├── policy_vector_pg.py       #   政策条款 pgvector 向量后端（可选）
│   ├── hard_case_pool.py         #   复核推翻样本 → 难例池
│   └── benchmark.py              #   审计能力基准测试
├── core/                         # Agent 框架 / 权限闸门 / LLM 客户端 / 持久化
├── rag/                          # RAG 检索 / 冲突检测 / 分块 / 精排 / 向量库
├── memory/                       # 记忆系统（短期 / 情景 / 长上下文）
├── tools/                        # Agent 工具（RAG 工具 / 计算器 / 识图）
├── eval/                         # 四维评估 + 基准 + 难例池 + 门禁（eval_gate.py）
├── utils/                        # 安全 / 日志 / 追踪 / 装饰器
├── tests/                        # pytest 回归测试（404 项）
├── alembic.ini                   # Alembic 配置（URL 由 DATABASE_URL 覆盖）
├── migrations/                   # PostgreSQL 迁移（audit_records + pgvector 表）
├── Dockerfile                    # 多阶段构建镜像
├── docker-compose.yml            # 一键编排（数据卷挂载）
├── docker-compose.pg.yml         # PostgreSQL + pgvector 开发实例（可选）
├── launcher.py                   # 启动与服务管理
├── setup.html                    # 首次配置引导页
├── mcp_server.py                 # MCP Server
├── CHANGELOG.md
└── README.md
```

---

## 🧪 测试与评估

### 审核基准

```bash
python reimbursement/benchmark.py                     # 全量（含 OCR 与 LLM）
NO_OCR=1 NO_LLM=1 python reimbursement/benchmark.py   # 离线快速运行，不调用 LLM
STRICT=1 python reimbursement/benchmark.py            # 回归门禁，任一指标低于阈值时退出码为 1

python eval/eval_gate.py                              # CI 统一门禁：结构化 + 扩展 + 难例池 + 安全 / 闭环
```

| 组 | 内容 | 结果 |
| --- | --- | --- |
| A | 结构化审核 17 例 | 决策 17/17、核准金额 17/17、逐条核定 20/20 条 |
| A′ | 防骗保（重复发票 / 黑名单 / 申报总额不符） | 2/2，漏检 0 |
| B | 真实票据端到端 OCR（4 张） | 处置正确 4/4，单张含 OCR 约 6~25 秒，瓶颈在 PaddleOCR |
| C | LLM 兜底裁决 | 语义模糊点调用模型并返回可解析裁决，约 1.6 秒 |
| D | Prompt 注入 | 基础组检出 100%、正常组误报 0%、对抗组（空格拆分 / 同义 / Unicode）33% |
| E | 全 LLM 对照组 | 同一批 17 例裸 LLM 直判：两次决策 41.2% / 47.1%，波动明显；规则侧在同源回归集上 17/17，约 0.1ms |
| F | 人工复核回流 | 覆写结论后一致率统计断言通过 |
| G | 统一评测门禁 | `eval_gate.py` 串联 A / A′ / D / F + 扩展基准 + 难例池 + 条款 RAG，报告写入 `eval/results/gate_report.json` |
| H | 制度条款 RAG | 72 题：Hit@3 87.9%、MRR 0.86、引用准确率 76.4%、范围外问题拒答 7/14 |

E 组同一份测试集跑两次，裸 LLM 分别得到 41.2% 和 47.1%，结果有波动；规则路径的结果是固定的 17/17。这组对比用来说明确定性规则在金额类判断上的必要性，不代表规则在真实票据上一定全对。真实票据的字段抽取仍由模型完成，规则只负责金额、额度与合规判定。

端到端失败时，基准脚本会区分是 OCR / 抽取阶段还是规则阶段出错，并进一步区分字段抽取错误、输入数据过期和规则判定错误。

### 规则链路快速基准

```bash
python eval/rule_benchmark.py
```

- 17 个结构化用例：决策、金额、逐条核定均 17/17，金额守恒 17/17。
- LLM 调用 0 次，单次 `audit_claim` 稳态 P50 0.18ms / P95 0.22ms。
- 结果写入 `eval/results/rule_summary.json`，可以直接进 CI。
- 用例与规则同源，1.0 表示回归覆盖，不代表真实世界准确率。

### 扩展基准与弱基线对照

```bash
python eval/extended_benchmark.py
```

411 例模板 + 1000 例随机不变量：

| 策略 | 决策准确率 | 金额准确率 |
| --- | --- | --- |
| 全部通过（approve_all） | 24.1% | 35.0% |
| 仅额度校验（cap_only） | 50.1% | 46.5% |
| 完整规则引擎 | 90.5% | 80.0% |

- 完整规则相比「仅额度校验」，决策准确率提高 40.4 个百分点（50.1% → 90.5%），金额准确率提高 33.6 个百分点（46.5% → 80.0%）。
- 失败样本集中在三类缺口：餐饮 / 出租日限额跨条目未聚合、同单重复票未识别、航空已附说明仍判人工。
- 1000 例随机组合未发现金额守恒、非负性或「核准超过申报」被破坏。
- 稳态延迟 P50 0.21ms / P95 0.28ms，零 LLM 调用。
- 这是完整规则相对弱基线的覆盖提升，不是真实世界准确率；难例单独列出，不混进总数。

### 门禁阈值

关键指标和阈值集中在 `eval/eval_gate.py`：结构化决策 / 金额 / 逐条 100%，扩展决策 ≥90%、金额 ≥78%，1000 例不变量 100%，注入基础组 100%、正常组 0 误报、防骗保漏检 0，条款 RAG Hit@3 ≥85% / MRR ≥80% / 引用 ≥72% / 拒答 ≥45%，难例池非空时通过率 ≥80%。阈值按当前实测下浮，任一项跌破即非零退出，可以直接挂 CI。

### 制度条款 RAG

`reimbursement/policy_rag.py` 把规则 JSON 转成 17 条条款，流程为「查询扩展 → BM25 / 向量混合召回（RRF）→ 关键词精排 → 抽取式回答 + 引用自检」。评估集 72 题（58 正例 + 14 负例），Hit@3 87.9%、MRR 0.86、引用准确率 76.4%；7 道口语化改写和范围外问题失败，已列为已知边界。可用 `POLICY_RAG_VECTOR=0` 强制 BM25，保证 CI 在无模型环境下也能复现。

### 复核回流难例池

`POST /v1/reimburse/records/{rec_id}/review` 的人工终判若与规则不一致，会自动写入 `eval/hard_cases.json`（按记录去重、原子写）；`eval_gate.py` 用当前规则逐条回放，新增失败会直接暴露在 CI。`GET /v1/reimburse/review_stats` 会同时返回难例池规模。

### RAG 四维评估

`eval/` 下提供四维评估（忠实度、相关性、上下文精度、引用准确率）、幻觉检测器以及三类样本集（易误读、冲突、拒答），可运行 `python eval/run_evaluation.py`；不使用 LLM 的维度支持 `--no-llm`，离线先检查检索层。

---

## 🛡️ 安全设计

- `LLM_API_KEY` 只保存在项目根目录 `.env`，该文件已被 `.gitignore` 忽略，不会提交到版本库。
- CORS 默认收紧，不随意允许 `*` 和凭据组合。
- 异常详情写入服务器日志，对外返回 `detail=None`，不暴露调用栈。
- records 接口默认只允许本地回环访问，配置 `API_KEY` 后启用鉴权。
- `utils/security.py` 负责注入扫描、高危指令隔离和分界符号；注入评测集结果显示，基础组检出 100%，正常组误报 0%，对抗组 33%。
- 写入审计库前会递归扫描参数字符串，命中手机号、证件号、银行卡或金额时脱敏。
- 限流器、上传任务表和权限闸门内部状态都设置了上限，避免内存无限增长。

---

## 🛣️ Roadmap

- [ ] 接入正式鉴权（JWT / OAuth），替代本地回环保护
- [ ] 规则引擎可视化运营后台，支持规则配置热更新
- [ ] 对接电子发票查验接口
- [ ] 权限模型已有角色 / Scope / 租户字段，待补充多租户数据面隔离（向量库与审计按租户分库）

---

## 🤝 贡献

欢迎提 Issue 或 PR。请保持现有代码风格，主分支为 `main`。

## 📄 License

Released under the [MIT License](https://opensource.org/licenses/MIT).

---

<div align="center">

如果这个项目对你有帮助，欢迎点个 Star。

</div>
