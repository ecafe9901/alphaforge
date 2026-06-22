"""Tests for the download manifest."""

from __future__ import annotations

import tempfile

import pandas as pd

from alphaforge.data.store.manifest import DownloadManifest


def test_manifest_empty():
    with tempfile.TemporaryDirectory() as tmp:
        m = DownloadManifest(tmp)
        assert m.summary() == {}
        assert m.get_last_date("daily") is None
        assert m.get_symbols("daily") == []


def test_manifest_update():
    with tempfile.TemporaryDirectory() as tmp:
        m = DownloadManifest(tmp)
        m.update("daily", "600519.SH", pd.Timestamp("2025-01-01"), pd.Timestamp("2025-06-01"))
        m.update("daily", "000858.SZ", pd.Timestamp("2025-01-01"), pd.Timestamp("2025-06-01"))

        assert m.summary() == {"daily": 2}
        assert str(m.get_last_date("daily").date()) == "2025-06-01"
        assert set(m.get_symbols("daily")) == {"600519.SH", "000858.SZ"}


def test_manifest_persistence():
    """Manifest survives between instances."""
    with tempfile.TemporaryDirectory() as tmp:
        m1 = DownloadManifest(tmp)
        m1.update("daily", "600519.SH", pd.Timestamp("2025-01-01"), pd.Timestamp("2025-06-01"))

        m2 = DownloadManifest(tmp)
        assert m2.summary() == {"daily": 1}


def test_manifest_overwrite():
    with tempfile.TemporaryDirectory() as tmp:
        m = DownloadManifest(tmp)
        m.update("daily", "600519.SH", pd.Timestamp("2025-01-01"), pd.Timestamp("2025-06-01"))
        m.update("daily", "600519.SH", pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31"))

        assert str(m.get_last_date("daily").date()) == "2025-12-31"
        assert len(m.get_symbols("daily")) == 1


def test_manifest_coverage():
    with tempfile.TemporaryDirectory() as tmp:
        m = DownloadManifest(tmp)
        m.update("daily", "600519.SH", pd.Timestamp("2025-01-01"), pd.Timestamp("2025-06-01"))
        cov = m.get_coverage("daily")
        assert len(cov) == 1
        assert cov.iloc[0]["symbol"] == "600519.SH"
