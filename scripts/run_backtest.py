#!/usr/bin/env python3
"""Quick backtest from command line using high-level API.

Usage:
    python scripts/run_backtest.py --symbols 600519.SH,000858.SZ --factor RSI_14
    python scripts/run_backtest.py --symbols 600519.SH --factor MACD --start 2025-01-01 --end 2025-06-01 --max-positions 3
"""

from __future__ import annotations

import argparse

from alphaforge.quick import QuickBacktest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="快速回测")
    parser.add_argument("--symbols", default="600519.SH,000858.SZ,600036.SH",
                        help="股票代码，逗号分隔")
    parser.add_argument("--factor", default="RSI_14",
                        help="因子名（默认 RSI_14，设为 '' 用收盘价）")
    parser.add_argument("--start", default="2025-01-01")
    parser.add_argument("--end", default="2025-06-01")
    parser.add_argument("--max-positions", type=int, default=5)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    symbols = [s.strip() for s in args.symbols.split(",")]

    qb = QuickBacktest(
        symbols=symbols,
        start=args.start,
        end=args.end,
        factor=args.factor or None,
    )
    result = qb.run(max_positions=args.max_positions)
    print(result.summary())


if __name__ == "__main__":
    main()
