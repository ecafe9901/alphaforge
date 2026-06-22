#!/usr/bin/env python3
"""Script to download A-share market data.

Usage:
    python scripts/download_data.py --source akshare --universe 000300.SH --start 2020-01-01 --end 2025-12-31
    python scripts/download_data.py --source akshare --tables daily financial --limit 10
"""

from __future__ import annotations

import argparse
import sys
import time

from alphaforge.data.downloader import DataDownloader
from alphaforge.utils.logger import get_logger, setup_logger

logger = get_logger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download A-share market data")
    parser.add_argument("--source", default="akshare", choices=["akshare", "tushare"])
    parser.add_argument("--universe", default="000300.SH", help="Index code for universe")
    parser.add_argument("--tables", nargs="+", default=["daily"], help="Data tables to download")
    parser.add_argument("--start", default="2020-01-01", help="Start date YYYY-MM-DD")
    parser.add_argument("--end", default="", help="End date YYYY-MM-DD (default: today)")
    parser.add_argument("--data-dir", default="./data", help="Data storage directory")
    parser.add_argument("--limit", type=int, default=0, help="Limit to N symbols (for testing)")
    parser.add_argument("--incremental", action="store_true", default=True,
                        help="Skip symbols already downloaded")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    setup_logger()

    dl = DataDownloader(data_dir=args.data_dir, source=args.source)

    # If --limit, shrink the universe for quick testing
    if args.limit:
        all_syms = dl._resolve_universe(args.universe)
        symbols = all_syms[:args.limit]
        logger.info("limited to N symbols", n=len(symbols), limit=args.limit)
        # Override the source's get_daily to only fetch these symbols
        original_get_daily = dl.source.get_daily
        def limited_get_daily(**kwargs):
            kwargs["symbols"] = symbols
            return original_get_daily(**kwargs)
        dl.source.get_daily = limited_get_daily

    logger.info(
        "starting download",
        source=args.source,
        universe=args.universe,
        tables=args.tables,
        date_range=f"{args.start} → {args.end or 'today'}",
        data_dir=args.data_dir,
    )

    t0 = time.time()
    results = dl.download(
        universe=args.universe,
        tables=args.tables,
        start=args.start,
        end=args.end,
        incremental=args.incremental,
    )
    elapsed = time.time() - t0

    logger.info(
        "download complete",
        results=results,
        elapsed_seconds=f"{elapsed:.1f}",
    )

    # Print summary
    print(f"\n{'='*40}")
    print("Download Summary")
    print(f"{'='*40}")
    for table, rows in results.items():
        print(f"  {table:12s}: {rows:>6} rows written")
    print(f"  {'time':12s}: {elapsed:.1f}s")


if __name__ == "__main__":
    main()
