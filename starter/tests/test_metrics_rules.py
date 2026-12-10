"""KB-001 指标口径的回归测试：手工构造一张清洗表，直接验算五个指标。"""
from __future__ import annotations

import sqlite3

import pytest

from kbqa.cleaning import _SCHEMA
from kbqa.tools import DataTools


@pytest.fixture()
def tools(tmp_path):
    db = tmp_path / "clean.db"
    con = sqlite3.connect(db)
    con.executescript(_SCHEMA)
    con.executemany(
        "INSERT INTO sales_clean VALUES (?,?,?,?,?,?,?,?)",
        [
            # 一张单点了两个菜（合法多行订单）
            ("A001", "2026-06-01", "S01", "P01", 2, 6000, "现金", 0),
            ("A001", "2026-06-01", "S01", "P02", 1, 2000, "现金", 0),
            ("A002", "2026-06-02", "S01", "P01", 1, 3000, "微信", 0),
            # 退款行：金额为负
            ("A003", "2026-06-03", "S01", "P01", 2, -6000, "现金", 1),
        ],
    )
    con.commit()
    con.close()
    return DataTools(db)


def test_summary_follows_kb001(tools):
    m = tools.query_metrics("2026-06-01", "2026-06-30")
    assert m["net_revenue"] == 50.0     # 110 元销售 - 60 元退款
    assert m["refund_amount"] == 60.0   # 退款金额取绝对值
    assert m["orders"] == 2             # A001 只算 1 单；退款行不算单
    assert m["qty"] == 2                # (2+1+1) - 2
    assert m["aov"] == 25.0             # 50 / 2


def test_empty_range_returns_zero(tools):
    m = tools.query_metrics("2026-09-01", "2026-09-30")
    assert m["net_revenue"] == 0.0
    assert m["refund_amount"] == 0.0
    assert m["orders"] == 0
    assert m["qty"] == 0
    assert m["aov"] is None


def test_daily_has_every_day(tools):
    d = tools.daily_metrics("2026-06-01", "2026-06-05")
    assert len(d["days"]) == 5
    # 6-04 没有数据，也必须出现且 aov 为 None
    assert d["days"][3]["date"] == "2026-06-04"
    assert d["days"][3]["net_revenue"] == 0.0
    assert d["days"][3]["aov"] is None