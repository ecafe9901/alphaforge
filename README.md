# AlphaForge

A 股量化策略研究平台 — 数据管理、因子工程、策略回测与绩效分析。

## 架构

```
┌──────────────────────────────────────────────────────┐
│            Frontend (React + Ant Design + Plotly)      │
│  概览 │ 数据管理 │ 因子探索 │ 策略设计 │ 回测报告     │
└──────────────────────┬───────────────────────────────┘
                       │ REST API (FastAPI)
┌──────────────────────▼───────────────────────────────┐
│  数据层 │ 因子工程 │ 回测引擎 │ 策略模型 │ API 路由  │
│  ~6400 行 Python · 423 测试 · ruff clean             │
└──────────────────────┬───────────────────────────────┘
                       │
┌──────────────────────▼───────────────────────────────┐
│  本地存储 (Parquet + Feather) · 无需外部数据库        │
└──────────────────────────────────────────────────────┘
```

## 快速开始

### 安装

```bash
# 后端
git clone <repo> && cd alphaforge
uv sync
```

### 一行命令跑回测

```bash
alphaforge run 600519.SH,000858.SZ,600036.SH --factor RSI_14 --start 2025-01-01 --end 2025-06-01
```

### 三行 Python 代码

```python
from alphaforge.quick import QuickBacktest

qb = QuickBacktest(["600519.SH", "000858.SZ"], start="2025-01-01", end="2025-06-01")
result = qb.run()
print(result.metrics["sharpe_ratio"])
```

### 查看因子

```bash
alphaforge factors
```

### 启动 Web 界面

```bash
# 终端 1
uvicorn alphaforge.api.main:app --reload --port 8000

# 终端 2
cd dashboard && pnpm dev          # → http://localhost:3000
```

# 查看全部 29 个注册因子
print(FactorRegistry.list_factors())

# 加载 RSI 因子（自动缓存）
loader = FactorLoader("data/cache/factors")
rsi = loader.load("RSI_14", universe=["600519.SH"],
                  date_range=("2025-01-01", "2025-06-01"), data=df)
```

### 运行回测

```python
from alphaforge.backtest import BacktestEngine
from alphaforge.strategy import SignalStrategy

strategy = SignalStrategy(max_positions=10, weight_scheme="equal")
engine = BacktestEngine()
result = engine.run(strategy, data)

print(result.metrics["sharpe_ratio"])  # 夏普比率
print(result.compute_drawdowns())      # 最大回撤
```

### 启动 API + Dashboard

```bash
# 终端 1: API 服务
cd src && uvicorn alphaforge.api.main:app --reload --port 8000

# 终端 2: 前端
cd dashboard && pnpm dev               # http://localhost:3000
```

### 运行测试

```bash
uv run pytest tests/ -v                # 423 测试
uv run ruff check src/alphaforge/      # 代码风格
```

## 功能总览

| 模块 | 文件 | 功能 |
|------|------|------|
| **数据层** | `src/alphaforge/data/` | AKShare 数据源（腾讯→东财自动回退）、跨源归一化、清洗、Parquet 存储、交易日历、Schema 验证 |
| **因子工程** | `src/alphaforge/factors/` | 29 个因子（技术14+基本面9+A股特色6）、@register_factor 注册、Winsorize/Neutralize/Standardize 管道、IC/ICIR/分位数/Fama-MacBeth 评估、Feather 缓存 |
| **回测引擎** | `src/alphaforge/backtest/` | 向量化回测（T+1/涨跌停/多权重方案）、事件驱动（逐笔订单）、15+ 绩效指标、Walk-Forward、时间序列 CV、网格优化 |
| **API 层** | `src/alphaforge/api/` | FastAPI + Pydantic 模型、数据/因子/策略/回测 4 路由、OpenAPI /docs |
| **前端** | `dashboard/` | React 19 + Ant Design + Plotly、9 页面、Zustand 状态管理 |
| **策略** | `src/alphaforge/strategy/` | Strategy ABC、SignalStrategy、MomentumStrategy 示例 |

## A 股专属特性

| 特性 | 实现 |
|------|------|
| **T+1 交收** | 回测引擎中跟踪 position_age，买入次日才可卖出 |
| **涨跌停限制** | ±10%（主板）/ ±20%（科创+创业）/ ±5%（ST），回测中禁止交易 |
| **交易成本** | 佣金 0.025%（最低 5 元）+ 印花税 0.05%（卖方）+ 过户费 0.001% |
| **财务对齐** | ann_date 对齐，按季报/年报实际可用日期防前视偏差 |
| **申万行业** | 31 行业分类，回测归因分析使用 |
| **退市保留** | survivorship bias 防御，退市股票保留在数据集中 |

## 项目状态

**全部 6 个阶段已完成**。423 测试通过，42 个源文件，~6400 行 Python。

## License

MIT
