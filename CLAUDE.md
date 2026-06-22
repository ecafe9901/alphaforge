# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AlphaForge is a local-first A-share quantitative research platform. Python backend (data/backtesting) + TypeScript/React frontend (dashboard, not yet built).

Current phase: All 6 phases complete (data → factors → backtest → API → frontend → polish).
423 tests passing across 9 test suites.

## Commands

```bash
# Setup
uv sync                                    # install all deps
source .venv/bin/activate                  # activate venv
cd dashboard && pnpm install               # frontend deps

# Run all tests
uv run pytest tests/ -v

# Run a single test file
uv run pytest tests/test_factors/test_technical.py -v

# Run a single test
uv run pytest tests/test_factors/test_technical.py::test_rsi_range -v

# Lint
uv run ruff check src/alphaforge/

# Type check
uv run mypy src/alphaforge/

# Start API server
cd src && uvicorn alphaforge.api.main:app --reload --port 8000

# Launch frontend (dev)
cd dashboard && pnpm dev                    # localhost:3000

# Build frontend
cd dashboard && pnpm build
```

## Architecture

```
data/              ← local Parquet storage (gitignored)
src/alphaforge/
├── api/           ← FastAPI endpoints (skeleton)
├── backtest/      ← Vectorized backtest engine, AShare cost model, metrics
├── config/        ← Pydantic schemas + YAML config loader
├── data/          ← Core data layer (see below)
├── factors/       ← @register_factor / FactorRegistry (skeleton)
├── strategy/      ← Strategy ABC, SignalStrategy, MomentumStrategy example
└── utils/         ← Date helpers, structlog logger
tests/             ← 195 tests across test_data/ + test_config.py
```

### Data layer (core module)

| file | role |
|------|------|
| `data/base.py` | `DataSource` ABC — 6 methods contract |
| `data/sources/akshare_adapter.py` | AKShare impl (Tencent → East Money fallback) |
| `data/normalizer.py` | `normalize_daily()` — cross-source column name/order/dtype unification |
| `data/cleaner.py` | `clean_daily()` — NaN removal, dedup, price-limit detection |
| `data/calendar.py` | `TradingCalendar` — local-cached A-share trading days |
| `data/downloader.py` | `DataDownloader` — parallel fetch + tqdm + manifest tracking |
| `data/store/` | `ParquetStore` (read/write Parquet) + `DownloadManifest` |
| `data/schema/` | Column schemas + `validate()` validator system |
| `data/registry.py` | Data source factory |
| **backtest/cost.py** | A-share cost model (commission, stamp duty, slippage) |
| **backtest/metrics.py** | 15+ performance metrics (Sharpe, Sortino, Alpha, Beta, IR...) |
| **backtest/vectorized.py** | VectorizedBacktest with T+1, price limits, weight schemes |
| **backtest/engine.py** | BacktestEngine — walk_forward, cross_validate |
| **backtest/event_driven/** | EventDrivenBacktest (bar-by-bar) |
| **backtest/results.py** | BacktestResult — drawdowns, attribution, period breakdown |
| **factors/** | 29 factors, FactorRegistry, processor pipeline, evaluator, loader |
| **api/** | FastAPI routers (data, factors, strategies, backtests) |
| **strategy/** | Strategy ABC, SignalStrategy, example strategies, GridSearch |

### Key design constraints

- **All DataSource.get_daily() output is identical** — goes through `normalize_daily()` which guarantees same columns/order/dtypes regardless of which source
- **No look-ahead bias** — financial data aligned to ann_date (actual publish date), not report_date; tested in `test_lookahead.py`
- **A-share transaction costs** — `AShareCostModel(commission=0.00025, min_commission=5.0, stamp_duty=0.0005 sell-side only)`
- **Shape of every DataFrame** — symbol (CODE.EXCHANGE), then date, then OHLC, then volume/amount

## Tests

423 tests across these categories:

- `test_config.py` — config loading, env var substitution (6)
- `test_data/` — data layer (195 tests across 10 files)
- `test_factors/` — factors (65 tests across 8 files)
- `test_backtest/` — backtest engine (143 tests across 6 files)
- `test_strategy/` — strategy ABC, SignalStrategy, Momentum (15)
- `test_api/` — API TestClient tests (20)

## Quality process

Three-role flow: Dev → Reviewer → Tester → merge.

- Reviewer: `/code-review` — reviews correctness/architecture, does NOT modify code
- Tester: writes independent interface-contract tests, does NOT read implementation
- Merge gate: ruff ✅ → pytest 100% ✅ → Review ✅ → Tester ✅
- Reviews completed: Phase 2 (factors), Phase 3 (backtest), Phase 4 (API), Phase 5 (frontend)

See `docs/QUALITY_ASSURANCE.md` for details.

## A-share specifics the codebase handles

- T+1 settlement (enforced in backtest engine)
- Price limits ±10%/±20%/±5% (flagged by `detect_price_limits()`)
- Stock code format: always `600519.SH` (`ensure_suffix()`)
- Trading calendar: Sina source, cache to local Parquet
- Financial report deadlines: Q1→May1, Semi→Sep1, Q3→Nov1, Annual→next May1
- Industry: Shenwan 31-industry, cached in memory after first fetch
