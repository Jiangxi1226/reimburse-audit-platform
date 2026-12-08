# -*- coding: utf-8 -*-
"""把扩展基准中已覆盖的模板固化成 pytest 用例。

与 eval/extended_benchmark.py 共用同一套用例生成器，避免“脚本里跑一套、
测试里写另一套”的漂移；已知缺口（难例）不进 pytest，由基准报告量化。
CI 只装 pytest 也能跑（不依赖模型/向量库）。
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval.extended_benchmark import _full, build_cases  # noqa: E402

# “难例”是当前规则引擎的已知缺口，由 eval/extended_benchmark.py 量化；
# pytest 只锁住已覆盖的 156 例，避免 CI 永远红着。
CASES = [c for c in build_cases() if not c["name"].startswith("难例")]


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_extended_case(case):
    got = _full(case["items"])
    expected = case["expect"]
    assert got["decision"] == expected["decision"]
    assert got["approved"] == pytest.approx(expected["approved"], abs=0.01)
    assert got["rejected"] == pytest.approx(expected["rejected"], abs=0.01)
    # 金额守恒是硬约束，任何分支都不能破坏。
    assert got["approved"] + got["rejected"] == pytest.approx(expected["claimed"], abs=0.01)
