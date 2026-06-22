"""AlphaForge 命令行界面。

一行命令完成回测全流程：

    alphaforge run 600519.SH,000858.SZ --factor RSI_14 --start 2025-01-01 --end 2025-06-01
    alphaforge factors
    alphaforge status
"""

from __future__ import annotations

import argparse
import sys

from alphaforge import __version__


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="alphaforge",
        description="A 股量化策略研究平台 — 数据、因子、回测",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )

    sub = parser.add_subparsers(dest="command")

    # alphaforge run
    run_p = sub.add_parser("run", help="运行回测")
    run_p.add_argument("symbols", help="股票代码，逗号分隔，如 600519.SH,000858.SZ")
    run_p.add_argument("--factor", default="RSI_14", help="因子名（默认 RSI_14）")
    run_p.add_argument("--start", default="2025-01-01", help="起始日期")
    run_p.add_argument("--end", default="2025-06-01", help="结束日期")
    run_p.add_argument("--max-positions", type=int, default=5, help="最大持仓数")
    run_p.add_argument("--weight", default="equal",
                       choices=["equal", "signal_weighted", "volatility_weighted"],
                       help="权重方案")
    run_p.add_argument("--no-t-plus-1", action="store_true", help="关闭 T+1 锁定")
    run_p.add_argument("--no-price-limit", action="store_true", help="关闭涨跌停限制")

    # alphaforge factors
    sub.add_parser("factors", help="列出注册因子")

    # alphaforge status
    sub.add_parser("status", help="查看数据状态")

    args = parser.parse_args()

    if args.command == "run":
        _cmd_run(args)
    elif args.command == "factors":
        _cmd_factors()
    elif args.command == "status":
        _cmd_status()
    else:
        parser.print_help()
        sys.exit(1)


def _cmd_run(args: argparse.Namespace) -> None:
    from alphaforge.quick import QuickBacktest

    symbols = [s.strip() for s in args.symbols.split(",")]
    print(f"准备数据: {len(symbols)} 只股票, {args.start} → {args.end}")
    print(f"因子: {args.factor}")

    qb = QuickBacktest(
        symbols=symbols,
        start=args.start,
        end=args.end,
        factor=args.factor,
    )

    result = qb.run(
        max_positions=args.max_positions,
        weight_scheme=args.weight,
        t_plus_1=not args.no_t_plus_1,
        price_limit_check=not args.no_price_limit,
    )

    print(result.summary())

    # 额外关键指标
    m = result.metrics
    print(f"\n关键指标:")
    print(f"  夏普比率:      {m.get('sharpe_ratio', 0):>10.4f}")
    print(f"  累计收益:      {m.get('cumulative_return', 0):>10.2%}")
    print(f"  最大回撤:      {m.get('max_drawdown', 0):>10.2%}")
    print(f"  年化波动:      {m.get('annualized_vol', 0):>10.2%}")
    print(f"  胜率:          {m.get('hit_rate', 0):>10.1%}")
    print(f"  平均持仓:      {m.get('avg_holding_period', 0):>10.1f} 天")
    print(f"  日均换手:      {m.get('avg_daily_turnover', 0):>10.1%}")


def _cmd_factors() -> None:
    from alphaforge.factors import FactorRegistry

    factors = FactorRegistry.list_factors()
    if not factors:
        print("未注册因子。")
        return

    print(f"已注册 {len(factors)} 个因子:\n")
    cat_order = {"technical": "技术因子", "fundamental": "基本面因子",
                 "alternative": "A股特色"}
    for cat_label in ["technical", "fundamental", "alternative"]:
        cat_factors = [f for f in factors if f["category"] == cat_label]
        if not cat_factors:
            continue
        print(f"  {cat_order.get(cat_label, cat_label)} ({len(cat_factors)}):")
        for f in cat_factors:
            req = ", ".join(f["requires"])
            print(f"    {f['name']:20s} 需要: {req}")
        print()


def _cmd_status() -> None:
    from pathlib import Path

    data_dir = Path("data/parquet")
    if data_dir.exists():
        tables = {}
        for p in data_dir.rglob("*.parquet"):
            table_name = p.parent.name
            tables[table_name] = tables.get(table_name, 0) + 1
        print(f"数据目录: {data_dir.resolve()}")
        print(f"数据表:")
        for name, count in tables.items():
            print(f"  {name}: {count} 个文件")
    else:
        print(f"数据目录 {data_dir} 不存在。请先下载数据。")
