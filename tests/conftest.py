# -*- coding: utf-8 -*-
"""测试环境默认值：单元测试只构造 LLM 客户端，不真正发请求。

没有真实 key 时，构造 OpenAI() 会直接抛 ValueError，导致与网络无关的
解析/工具测试一起失败。这里用 setdefault，不覆盖本机已有的真实配置。
"""
import os

os.environ.setdefault("LLM_API_KEY", "test-key")
os.environ.setdefault("LLM_BASE_URL", "http://127.0.0.1:9/v1")
os.environ.setdefault("LLM_TEXT_MODEL", "test-model")
# 单测固定走 JSON / BM25，避免本机 DATABASE_URL 把用例带到真实 PostgreSQL。
os.environ.setdefault("REIMBURSE_DB_BACKEND", "json")
os.environ.setdefault("POLICY_RAG_VECTOR", "0")
