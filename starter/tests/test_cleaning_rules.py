"""KB-001 清洗规则的回归测试。

修复前这些用例是红的：判重只看 order_id，多行订单的第二行会被误删。
"""
from __future__ import annotations

from kbqa.cleaning import clean_rows

COLUMNS = ("order_id", "date", "store_id", "product_id", "qty", "amount", "payment")


def as_rows(items):
    return [dict(zip(COLUMNS, item)) for item in items]


def test_multi_line_order_is_kept():
    """同一订单号、不同商品的两行是合法多行订单，必须都保留。"""
    kept, report = clean_rows(
        as_rows([
            ("A001", "2026-06-01", "S01", "P01", "2", "50.00", "现金"),
            ("A001", "2026-06-01", "S01", "P02", "1", "20.00", "现金"),
        ]),
        {"S01"},
        {"P01", "P02"},
    )
    assert len(kept) == 2
    assert report.removed["6_duplicate_row"] == 0


def test_exact_duplicate_is_removed():
    """七个字段完全一样的行才是重复行，只保留一条。"""
    row = ("A001", "2026-06-01", "S01", "P01", "2", "50.00", "现金")
    kept, report = clean_rows(as_rows([row, row]), {"S01"}, {"P01"})
    assert len(kept) == 1
    assert report.removed["6_duplicate_row"] == 1


def test_dirty_id_forms_are_normalised_not_dropped():
    """大小写不一致、前后带空格的编号是可恢复写法，不能当脏数据删。"""
    kept, report = clean_rows(
        as_rows([
            ("A001", "2026-06-01", " s01", "P01", "1", "10.00", "现金"),
            ("A002", "2026-06-01", "S01 ", "p01", "1", "10.00", "现金"),
        ]),
        {"S01"},
        {"P01"},
    )
    assert len(kept) == 2
    assert report.removed["4_store_not_in_stores"] == 0
    assert report.removed["5_product_not_in_products"] == 0


def test_refund_row_is_kept():
    """金额为负的退款行是合法数据，要保留并打上标记。"""
    kept, _ = clean_rows(
        as_rows([("R001", "2026-06-03", "S01", "P01", "2", "-60.00", "现金")]),
        {"S01"},
        {"P01"},
    )
    assert len(kept) == 1
    assert kept[0][5] == -6000      # 金额（分）为负
    assert kept[0][-1] == 1         # is_refund = 1