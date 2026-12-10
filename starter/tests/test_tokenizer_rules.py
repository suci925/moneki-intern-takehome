"""中文分词的回归测试。

修复前 tokenize 按空白切词，整句中文只会得到一个 token，检索永远 0 分。
"""
from __future__ import annotations

from kbqa.tokenizer import tokenize


def test_chinese_is_split_into_bigrams():
    tokens = tokenize("申请退款")
    assert "申请" in tokens
    assert "退款" in tokens


def test_long_sentence_is_not_one_token():
    tokens = tokenize("外卖订单多久内可以申请退款")
    assert len(tokens) > 1
    assert "外卖" in tokens
    assert "退款" in tokens


def test_english_words_stay_whole():
    assert tokenize("Salmon Poke") == ["salmon", "poke"]


def test_mixed_text_keeps_both_parts():
    tokens = tokenize("S03 停业一天")
    assert "s03" in tokens
    assert "停业" in tokens