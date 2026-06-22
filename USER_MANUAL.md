# AlphaForge 安装与使用手册

> A 股量化策略研究平台 — 数据管理、因子工程、策略回测与绩效分析

---

## 目录

1. [环境要求](#1-环境要求)
2. [安装](#2-安装)
3. [快速上手](#3-快速上手)
4. [数据管理](#4-数据管理)
5. [因子工程](#5-因子工程)
6. [策略回测](#6-策略回测)
7. [API 服务](#7-api-服务)
8. [Dashboard 前端](#8-dashboard-前端)
9. [故障排除](#9-故障排除)
10. [附录：命令速查](#10-附录命令速查)

---

## 1. 环境要求

| 组件 | 最低版本 | 推荐版本 |
|------|---------|---------|
| Python | 3.11 | 3.12+ |
| Node.js | 18 | 22+ |
| pnpm | 8 | 11+ |
| uv | 0.4 | 最新 |
| 操作系统 | macOS / Linux | macOS Sequoia+ |

**磁盘空间**：全 A 股 10 年日线 + 因子数据约需 1 GB。仅沪深 300 约需 50 MB。

**网络**：数据从腾讯财经 API 免费获取，无需注册或 token。

---

## 2. 安装

### 2.1 克隆项目

```bash
git clone <repo-url> alphaforge
cd alphaforge
```

### 2.2 后端安装

```bash
# 创建虚拟环境并安装所有依赖
uv sync

# 激活环境
source .venv/bin/activate

# 验证安装
uv run python -c "import alphaforge; print(alphaforge.__version__)"
```

### 2.3 前端安装（可选）

仅当需要使用 Web 界面时：

```bash
cd dashboard
pnpm install
cd ..
```

### 2.4 验证安装

```bash
# 运行全部 423 个测试
uv run pytest tests/ -v --tb=short -q

# 预期输出：
# =============== 423 passed, 2 skipped in 47.89s ==================
```

---

## 3. 快速上手

### 3.1 一行命令（CLI）

```bash
# 安装后，一条命令完成数据下载 → 因子计算 → 回测 → 结果
uv run alphaforge run 600519.SH,000858.SZ,600036.SH --factor RSI_14 --start 2025-01-01 --end 2025-06-01
```

输出示例：

```
准备数据: 3 只股票, 2025-01-01 → 2025-06-01
因子: RSI_14

Backtest Results
========================================
           sharpe_ratio:    -0.0545
        cumulative_return:     0.0061
            max_drawdown:    -0.0367
```

### 3.2 三行 Python 代码

```python
from alphaforge.quick import QuickBacktest

qb = QuickBacktest(["600519.SH", "000858.SZ"], start="2025-01-01", end="2025-06-01")
result = qb.run()

print(f"夏普比率: {result.metrics['sharpe_ratio']:.4f}")
print(f"累计收益: {result.metrics['cumulative_return']:.2%}")
```

`QuickBacktest` 自动处理：数据下载 → 索引转换 → 列补齐 → 因子计算 → 回测执行 → 指标计算。不需要手动操作数据层、索引或补列。

### 3.3 分步流程（需要更多控制时）

以下分步流程等价于 `QuickBacktest` 内部执行的动作。仅在需要自定义策略或因子时使用。

---

## 4. 数据管理

### 4.1 数据源

系统目前支持的数据源：

| 数据源 | 类型 | 费用 | Token | 状态 |
|--------|------|------|-------|------|
| **AKShare (腾讯)** | 日线 | 免费 | 不需要 | ✅ 生产可用 |
| **AKShare (东财)** | 日线 + 财务 | 免费 | 不需要 | ✅ 生产可用（腾讯备用） |
| **Tushare Pro** | 日线 + 财务 + 估值 | 积分制 | 需要 | 🔧 骨架（未实现） |

AKShare 适配器自动使用腾讯 API 获取日线，获取财务数据时切换到东方财富。

### 4.2 数据格式

所有数据源输出**完全一致的列名和格式**（由 `normalize_daily()` 保证）：

```python
from alphaforge.data.normalizer import normalize_daily

# 无论输入来自哪个源，输出都一样
normalized = normalize_daily(raw_data, column_map=..., symbol_value=...)
```

统一输出列：`symbol, date, open, high, low, close, volume, amount`

### 4.3 存储

```python
from alphaforge.data.store import ParquetStore

store = ParquetStore("data/parquet")
store.write("daily", df)                           # 写入
loaded = store.read("daily", symbols=["600519.SH"]) # 读取
```

### 4.4 交易日历

```python
from alphaforge.data.calendar import TradingCalendar

cal = TradingCalendar()
days = cal.get_trading_days("2025-01-01", "2025-06-01")
print(f"2025上半年交易天数: {len(days)}")
print(f"是否交易日: {cal.is_trading_day('2025-01-01')}")  # True/False
print(f"上一个交易日: {cal.prev_trading_day('2025-01-05')}")
print(f"下一个交易日: {cal.next_trading_day('2025-01-05')}")
```

---

## 5. 因子工程

### 5.1 已注册因子一览

| 类别 | 数量 | 因子 |
|------|------|------|
| **技术因子** | 14 | SMA_20, EMA_20, MACD, ADX_14, RSR_6M, RSI_14, WR_14, BB_%B, BB_width, ATR_14, OBV, VOL_RATIO, MFI_14, RSRS_18 |
| **基本面因子** | 9 | PE_TTM, PB, PS_TTM, REVENUE_GROWTH_YOY, NP_GROWTH_YOY, EPS_GROWTH_YOY, ROE_TTM, NET_MARGIN_TTM, DEBT_TO_EQUITY |
| **A 股特色因子** | 6 | SIZE, TURNOVER_1M, TURNOVER_3M, LIMIT_COUNT, IPO_AGE, ST_FLAG |

共 **29 个因子**。

### 5.2 查看和获取因子

```python
from alphaforge.factors import FactorRegistry, FactorLoader

# 列出所有因子
FactorRegistry.list_factors()

# 按类别过滤
FactorRegistry.list_factors(category="technical")
FactorRegistry.list_factors(category="fundamental")
FactorRegistry.list_factors(category="alternative")

# 获取单个因子的定义
fcls = FactorRegistry.get("RSI_14")
print(f"依赖列: {fcls.requires}")
print(f"参数:   {fcls.params}")

# 带缓存的加载（第二次直接命中缓存）
loader = FactorLoader("data/cache/factors")
rsi = loader.load("RSI_14", universe=["600519.SH", "000858.SZ"],
                  date_range=("2025-01-01", "2025-06-01"), data=df)
```

### 5.3 因子处理管道

```python
from alphaforge.factors.processor import Winsorize, Neutralize, Standardize, build_pipeline

# 方式一：>> 操作符链式组合
pipeline = (
    Winsorize(method="mad", threshold=5)
    >> Standardize(method="zscore")
)
processed = pipeline.process(df.join(results), "RSI_14")

# 方式二：从配置字典构建
config = build_pipeline([
    {"type": "winsorize", "method": "percentile", "min_pct": 0.01, "max_pct": 0.99},
    {"type": "neutralize", "by": "industry"},       # 需要 industry_shenwan 列
    {"type": "standardize", "method": "zscore"},
])
processed = config.process(data_with_industry, "PE_TTM")
```

### 5.4 全面因子评估

```python
from alphaforge.factors import (
    compute_forward_returns,
    ic, icir,
    decile_analysis,
    fama_macbeth,
    factor_correlation_matrix,
    factor_turnover,
)

fwd = compute_forward_returns(df["close"], periods=[1, 5, 20])

# IC 分析
ic_series = ic(results["RSRS_18"], fwd["ret_1d"])
print(f"IC 均值: {ic_series.mean():.4f}, ICIR: {icir(ic_series):.4f}")

# 分位数分析
da = decile_analysis(results["RSRS_18"], fwd["ret_5d"])
print(f"多空组合 t 统计量: {da['spread_t_stat']:.2f}")

# Fama-MacBeth 回归
fm = fama_macbeth(results["RSRS_18"], fwd["ret_1d"])
print(f"FM Gamma: {fm['mean_gamma']:.4f}, t: {fm['t_stat']:.2f}")

# 因子相关矩阵
corr = factor_correlation_matrix(results[["RSI_14", "MACD", "RSRS_18", "SMA_20"]])

# 因子换手率
to = factor_turnover(results["RSI_14"], quantiles=10)
print(f"因子换手率: {to:.2%}")
```

### 5.5 注册自定义因子

```python
from alphaforge.factors import FactorBase, register_factor, FactorRegistry

@register_factor(name="MY_FACTOR", category="technical",
                 requires=["close", "volume"], params={"window": 10})
class MyFactor(FactorBase):
    """10 日均价 × 成交量（自定义因子示例）。"""
    def compute(self, df):
        avg_price = df.groupby("symbol")["close"].transform(
            lambda x: x.rolling(10).mean()
        )
        return avg_price * df["volume"]
```

---

## 6. 策略回测

### 6.1 编写策略

```python
from alphaforge.strategy import SignalStrategy

class MomentumStrategy(SignalStrategy):
    """动量策略：买入过去 N 日涨幅最大的股票。"""
    max_positions = 10

    def generate_signals(self, data, context=None):
        momentum = data.groupby("symbol")["close"].transform(
            lambda x: x.pct_change(20)
        )
        return momentum.fillna(0)
```

策略核心接口：

- `max_positions`：最大持仓数
- `generate_signals(data)`：返回 Signal Series（值越高越倾向买入）
- 可选：`before_rebalance(context)`：调仓前钩子

### 6.2 运行回测

```python
# 基本回测
engine = BacktestEngine()
result = engine.run(MomentumStrategy(), data)
print(result.summary())
```

**向量化回测参数**：

```python
result = engine.run(
    strategy,
    data,
    weight_scheme="equal",            # equal | signal_weighted | volatility_weighted
    t_plus_1=True,                     # 启用 T+1 锁定
    price_limit_check=True,            # 启用涨跌停检查
    max_position_weight=0.15,          # 单只股票最大权重
    min_position_weight=0.001,         # 最低持仓阈值
    signal_decay=1.0,                  # 信号衰减
)
```

### 6.3 查看回测结果

```python
# 绩效指标
for key, value in sorted(result.metrics.items()):
    print(f"  {key:>24s}: {value:.4f}")

# 回撤分析
dd = result.compute_drawdowns(top_n=5)
for _, r in dd.iterrows():
    print(f"  {r['start_date']:%Y-%m-%d} → {r['end_date']:%Y-%m-%d}  "
          f"depth={r['depth']:.2%}  duration={r['duration']}d")

# 月度分解
pb = result.compute_period_breakdown(freq="ME")
print(pb)

# 交易日记
print(result.trades.head())

# 行业归因（需要行业映射）
attr = result.compute_attribution(industry_map_df)
print(attr["allocation_effect"])
```

### 6.4 事件驱动回测

```python
from alphaforge.backtest.event_driven.engine import EventDrivenBacktest

ed = EventDrivenBacktest(
    initial_capital=1_000_000.0,
    t_plus_1=True,
    price_limit_check=True,
    fill_model="full",           # full | volume_likelihood
)
result = ed.run(MomentumStrategy(), data)
```

### 6.5 参数优化

```python
from alphaforge.strategy.optimizer.grid import GridSearchOptimizer

optimizer = GridSearchOptimizer(
    engine,
    param_grid={
        "max_positions": [5, 10, 20],
        "rebalance_freq": ["weekly", "monthly"],
    },
    metric="sharpe_ratio",
    maximize=True,
)

results_df = optimizer.optimize(MomentumStrategy, data)
print(results_df.head())  # 按 Sharpe 排序
```

### 6.6 Walk-Forward 验证

```python
wf_result = engine.walk_forward(
    MomentumStrategy, data,
    param_grid={"max_positions": [5, 10]},
    metric="sharpe_ratio",
)

print(f"OOS Sharpe 均值: {wf_result.aggregate_metrics.get('sharpe_ratio_mean', 0):.4f}")
print(f"参数稳定性: {wf_result.parameter_stability}")
```

---

## 7. API 服务

### 7.1 启动

```bash
cd src
uvicorn alphaforge.api.main:app --reload --port 8000
```

### 7.2 可用端点

| 方法 | 路径 | 功能 |
|------|------|------|
| `GET` | `/health` | 健康检查 |
| `GET` | `/api/v1/data/status` | 数据状态 |
| `POST` | `/api/v1/data/download` | 触发下载 |
| `GET` | `/api/v1/data/symbols` | 获取股票列表 |
| `GET` | `/api/v1/factors` | 因子列表（支持 `?category=technical`）|
| `GET` | `/api/v1/factors/{name}` | 因子详情 |
| `POST` | `/api/v1/factors/{name}/compute` | 因子计算请求 |
| `GET` | `/api/v1/strategies` | 策略列表 |
| `POST` | `/api/v1/strategies` | 创建策略 |
| `POST` | `/api/v1/strategies/{id}/backtest` | 触发回测 |
| `GET` | `/api/v1/backtests/{id}` | 回测结果 |
| `GET` | `/api/v1/backtests/{id}/report` | 回测报告 |
| `GET` | `/api/v1/backtests/{id}/trades` | 交易记录 |

交互式文档：`http://localhost:8000/docs`

---

## 8. Dashboard 前端

### 8.1 启动

```bash
cd dashboard
pnpm dev
```

前端运行在 `http://localhost:3000`，自动将 `/api` 请求代理到 `http://127.0.0.1:8000`。

### 8.2 页面功能

| 菜单 | 路径 | 功能 |
|------|------|------|
| **概览** | `/` | 系统统计卡片（因子数/策略数/数据记录） |
| **数据管理** | `/data` | 查看数据状态、触发下载 |
| **因子研究** | `/factors` | 因子列表（支持按类别筛选）|
| | `/factors/:name` | 因子详情（参数/依赖列） |
| **策略管理** | `/strategies` | 策略列表 |
| | `/strategies/new` | 创建新策略 |
| | `/strategies/:id` | 编辑已有策略 |
| **回测运行** | `/backtest` | 选择策略+参数，运行回测 |
| | `/backtest/:id` | 回测报告（指标+净值曲线） |

### 8.3 构建生产版本

```bash
cd dashboard
pnpm build   # 输出到 dashboard/dist/
```

---

## 9. 故障排除

### 9.1 腾讯 API 返回空数据

腾讯 API 对部分冷门股票可能不返回数据。切换股票或使用东方财富源即可：

```python
adapter = AKShareAdapter()
# 适配器内部自动使用东财作为备用，无需手动切换
```

### 9.2 因子全是 NaN

检查所需列是否在数据中存在：

```python
fcls = FactorRegistry.get("RSI_14")
print(f"RSI_14 需要列: {fcls.requires}")  # {'close'}
print(f"数据中的列:     {set(df.columns)}")
```

### 9.3 回测返回空结果

常见原因：

1. **数据中没有 `close` 列** → 回测引擎需要收盘价计算收益率
2. **信号全部为 NaN 或 0** → 检查 `generate_signals()` 返回的是否有值
3. **T+1 锁定 + 持仓太少** → 少于 `max_positions` 的活跃持仓无法交易

```python
# 调试信号
signals = strategy.generate_signals(data)
print(f"有效信号数: {signals.notna().sum()}")
print(f"非零信号数: {(signals != 0).sum()}")
```

### 9.4 mypy 类型检查失败

项目中尚有 18 个已知 ruff 问题（主要在历史代码中，不影响功能）：

```bash
# 查看具体问题
uv run ruff check src/alphaforge/

# 跳过 tushare 骨架代码的问题
uv run ruff check src/alphaforge/ --ignore ARG002,ARG001
```

### 9.5 获取帮助

查看所有文档：

```bash
ls docs/
# BOOKDOWN.md             架构设计文档
# E2E-VALIDATION.md        端到端验证报告
# PRD.md                  产品需求文档
# QUALITY_ASSURANCE.md    质量保障流程
# review-phase2-*.md      Phase 2-5 代码审查报告
```

---

## 10. 附录：命令速查

### 后端

```bash
uv sync                    # 安装依赖
uv run pytest tests/ -v    # 运行测试
uv run ruff check src/alphaforge/  # 代码检查
uv run python script.py    # 运行脚本
uv add <package>           # 添加依赖
```

### 前端

```bash
pnpm install               # 安装依赖
pnpm dev                   # 启动开发服务器（端口 3000）
pnpm build                 # 构建生产版本
pnpm lint                  # ESLint 检查
```

### API 服务器

```bash
uvicorn alphaforge.api.main:app --reload --port 8000
uvicorn alphaforge.api.main:app --host 0.0.0.0 --port 8000
```

### 数据

```python
# 离线查看数据状态
from alphaforge.data.store import ParquetStore
store = ParquetStore("data/parquet")
print(store.read("daily", nrows=5))

# 清除因子缓存
from alphaforge.factors import FactorLoader
loader = FactorLoader("data/cache/factors")
loader.invalidate()     # 清除全部
# 或者 loader.invalidate("RSI_14")  -- 清除单个
```
