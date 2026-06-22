"""Tests for code conversion and symbol helpers."""

from __future__ import annotations

from alphaforge.data.normalizer import (
    code_to_ak_symbol,
    ensure_suffix,
    infer_exchange,
    to_tx_symbol,
)


def test_code_to_ak_symbol():
    assert code_to_ak_symbol("600519.SH") == "600519"
    assert code_to_ak_symbol("000001.SZ") == "000001"
    assert code_to_ak_symbol("688001.SH") == "688001"


def test_infer_exchange():
    assert infer_exchange("600519") == "SH"
    assert infer_exchange("000001") == "SZ"
    assert infer_exchange("300001") == "SZ"
    assert infer_exchange("688001") == "SH"
    assert infer_exchange("830001") == "BJ"


def test_ensure_suffix():
    assert ensure_suffix("600519") == "600519.SH"
    assert ensure_suffix("000001") == "000001.SZ"
    assert ensure_suffix("600519.SH") == "600519.SH"
    assert ensure_suffix("000001.SZ") == "000001.SZ"


def test_to_tx_symbol():
    assert to_tx_symbol("600519.SH") == "sh600519"
    assert to_tx_symbol("000001.SZ") == "sz000001"
    assert to_tx_symbol("688001.SH") == "sh688001"
