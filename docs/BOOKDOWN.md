---
title: "αlphaforge: A-Share Quantitative Research Platform"
subtitle: "Architecture, Design & Quality Assurance"
date: "2026-06"
---

# 项目概述

AlphaForge 是一个从零构建的、**本地优先的中国 A 股量化策略研究平台**，涵盖数据管理、因子工程、策略回测和绩效分析的全流程。

## 核心理念

| 维度 | 选择 |
|------|------|
| **技术栈** | Python 后端（pandas/numpy/FastAPI）+ TypeScript/React 前端（Ant Design/Plotly） |
| **数据源** | AKShare（免费，腾讯+东方财富双源容灾） |
| **存储** | Parquet（列式存储，高效压缩） |
| **市场** | A 股（沪深主板、科创、创业板） |
| **质量** | 三角色分工：Dev → Reviewer → Tester |

## 当前阶段

**全部 6 个阶段已完成**（Phase 0-6），项目进入维护与扩展期。

| 指标 | 数值 |
|------|------|
| Python 代码行 | ~6,400 |
| 测试用例 | 423 passed, 2 skipped |
| 核心包 | alphaforge |
| 前端 | Vite + React + TypeScript + Ant Design + Plotly |
| A 股覆盖面 | 5500+ 只股票，8797 个交易日 (1990-2026) |

# 架构设计

## 系统总览

```
┌──────────────────────────────────────────────────────────┐
│                    Frontend (React)                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐ │
│  │ Overview │  │ Factors  │  │Strategies│  │ Backtest │ │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘ │
└──────────────────────┬───────────────────────────────────┘
                       │ REST API (FastAPI)
┌──────────────────────▼───────────────────────────────────┐
│                   Application Layer (Python)               │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────┐ │
│  │ Data Layer    │  │Factor Engine │  │ BacktestEngine │ │
│  │ • DataSource  │  │ • 50+ factors│  │ • Vectorized   │ │
│  │ • normalizer  │  │ • IC/decile  │  │ • Event-driven │ │
│  │ • cleaner     │  │ • evaluation │  │ • A-share costs│ │
│  │ • store       │  │              │  │ • metrics      │ │
│  └──────┬───────┘  └──────────────┘  └────────────────┘ │
└─────────┼───────────────────────────────────────────────┘
          │
┌─────────▼───────────────────────────────────────────────┐
│              Local Storage                                │
│  ┌────────────┐  ┌──────────┐  ┌────────────────────┐  │
│  │ Parquet    │  │ Feather  │  │ Manifest (Parquet)  │  │
│  │ (daily/fin)│  │(factors) │  │ (date tracking)    │  │
│  └────────────┘  └──────────┘  └────────────────────┘  │
└──────────────────────────────────────────────────────────┘
```

## 模块职责

### 数据层 （`src/alphaforge/data/`）

| 模块 | 文件 | 职责 |
|------|------|------|
| **抽象接口** | `base.py` | `DataSource` ABC — 6 个方法契约 |
| **数据源适配** | `sources/akshare_adapter.py` | AKShare 实现（腾讯 → 东财自动回退） |
| **跨源归一化** | `normalizer.py` | 列名/顺序/symbol/dtype 统一化 |
| **数据清洗** | `cleaner.py` | 去空/去重/涨跌停检测 |
| **交易日历** | `calendar.py` | 本地缓存的 A 股交易日期 |
| **下载编排** | `downloader.py` | 并行下载 + tqdm 进度 + Manifest 追踪 |
| **本地存储** | `store/` | Parquet 读写 + 列序保证 |
| **下载追踪** | `store/manifest.py` | 每 symbol 每表的日期覆盖记录 |
| **Schema 校验** | `schema/` | 列 schema + OHLC/唯一性/日期验证器 |

### 因子工程 （`src/alphaforge/factors/`）

| 组件 | 功能 |
|------|------|
| `@register_factor` | 装饰器自动注册因子 |
| `FactorRegistry` | 全局因子注册表 |
| `FactorBase` | 因子抽象基类 |
| `FactorConfig` | 因子配置 |

### 回测引擎 （`src/alphaforge/backtest/`）

| 组件 | 功能 |
|------|------|
| `VectorizedBacktest` | 向量化回测（快速） |
| `AShareCostModel` | A 股交易成本模型 |
| `compute_performance_metrics` | 完整绩效指标体系 |
| `BacktestResult` | 回测结果容器 |

# 数据层深度设计

## 跨源归一化 （Normalizer）

不同数据源返回格式差异巨大，归一化层是解决这个问题的核心。

```
 Tencent API       East Money          Tushare Pro         Spot EM
(date,open,close,  (日期,开盘,收盘,    (ts_code,trade_date,  (代码,最新价,
 high,low,amount)   最高,最低,成交量)     open,close,vol)      涨跌幅,成交额)
       │                  │                    │                   │
       ▼                  ▼                    ▼                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│                     normalize_daily()                                 │
│                                                                      │
│  1. rename(columns=column_map)   ← 每源一份映射表,中文→英文统一      │
│  2. symbol = ensure_suffix(code) ← 代码统一为 600519.SH 格式          │
│  3. 缺失必选列填充 None          ← 列集合统一                       │
│  4. 列序重排 fixed order         ← 列顺序统一                       │
│  5. date → datetime64[ns]        ← dtype 统一                       │
│  6. 全列 dtype cast              ← 类型统一（volume 全部 float64）    │
└──────────────────────────────────────────────────────────────────────┘
       │
       ▼
     symbol, date, open, high, low, close, volume, amount
     (所有适配器输出格式完全一致)
```

### 列映射表

各数据源的映射关系集中在适配器文件顶部：

```python
# Tencent → 英文列名直通
DAILY_TX_COLUMN_MAP = {
    "date": "date", "open": "open", "close": "close",
    "high": "high", "low": "low", "amount": "amount",
}

# East Money → 中文列名映射
DAILY_EM_COLUMN_MAP = {
    "日期": "date", "股票代码": "symbol", "开盘": "open",
    "收盘": "close", "最高": "high", "最低": "low",
    "成交量": "volume", "成交额": "amount",
    "涨跌幅": "pct_chg", "换手率": "turnover_rate",
}
```

### dtype 单一数据源

```python
# schema/__init__.py → dtype() 是所有 dtype 定义的中心
# normalizer.py → import 后统一 cast
```

## 前视偏差防御 （Look-ahead Bias）

A 股量化最常见的错误：财务报表数据必须在发布日期之后才可用。

```
实际会计期间          监管截止日             实际可用日
Q1 (1-3月)     →    4月30日前发布   →   5月1日起可用
半年 (1-6月)   →    8月31日前发布   →   9月1日起可用
Q3 (1-9月)     →    10月31日前发布  →   11月1日起可用
年报 (1-12月)  →    4月30日前发布   →   次年5月1日起可用
```

```python
# utils/__init__.py
def align_financial_dates(report_date):
    m, y = report_date.month, report_date.year
    if m <= 3:   return pd.Timestamp(year=y, month=5, day=1)
    if m <= 6:   return pd.Timestamp(year=y, month=9, day=1)
    if m <= 9:   return pd.Timestamp(year=y, month=11, day=1)
    return pd.Timestamp(year=y+1, month=5, day=1)
```

## 数据可靠性校验器

内置验证器注册系统，Schema 验证自动覆盖：

```
validate(df, "daily")
  → _check_schema()         7 个必选列是否存在
  → _check_empty()          空数据预警
  → _validate_ohlc()        high >= max(open,close)
  → _validate_price()       price > 0
  → _validate_date()        date 无 NaT
  → _validate_unique()      (symbol, date) 唯一
  → _validate_limit()       limit_status ∈ {-1,0,1}
```

## A 股交易成本模型

```python
@dataclass
class AShareCostModel:
    commission_rate: float = 0.00025   # 佣金 0.025%
    min_commission: float = 5.0        # 最低 5 元
    stamp_duty_rate: float = 0.0005    # 印花税 0.05%（卖方）
    transfer_fee_rate: float = 0.00001 # 过户费 0.001%
    slippage_rate: float = 0.001       # 滑点 0.1%
```

## 数据规模评估

| 场景 | 日线 | 财务 | 因子 | **合计** |
|------|------|------|------|---------|
| 1 年沪深 300 | 3 MB | ~0 MB | 2 MB | **~5 MB** |
| 1 年全 A | 47 MB | 7 MB | 37 MB | **~91 MB** |
| 5 年全 A | 233 MB | 35 MB | 186 MB | **~0.45 GB** |
| 10 年全 A | 465 MB | 70 MB | 372 MB | **< 1 GB** |

每行 ~35 字节（Parquet 列压缩），10 年全 A 不足 1 GB，个人 PC 完全无压力。

# 质量保障体系

## 三角色分工

项目采用三个独立的 AI 角色，职责严格分离：

```
[需求] → [Dev（实现）] → [Reviewer（审查）] → [Tester（独立测试）] → [合并准入]
              ▲                  ▲                     ▲
              │                  │                     │
         负责实现代码       审查正确性/可读性     验证接口契约/边界
```

### 角色定义

| 角色 | 职责 | 禁止 |
|------|------|------|
| **Dev** | 实现功能、写单元测试 | 不得审查自己的代码 |
| **Reviewer** | 审查代码正确性、可维护性、性能 | 不得修改代码 |
| **Tester** | 只看接口签名写独立测试 | 不得看实现代码 |

## 工作流程

```
Dev 提交代码
    │
    ▼
Reviewer 审查（/code-review）
    │
    ├── 通过 → Tester 编写独立测试
    │              │
    │              ├── 通过 → ruff + pytest 100% → 合并
    │              │
    │              └── 失败 → 返回 Dev 修复
    │
    └── 不通过 → 返回 Dev 修复
```

## 审查重点

### Reviewer 清单

- [ ] 接口签名是否与基类一致
- [ ] 是否通过 `normalize_daily()` 归一化
- [ ] 错误处理是否完备
- [ ] 前视偏差/存续偏差防御
- [ ] 无循环依赖
- [ ] 类型注解完整

### Tester 原则

1. **只看接口签名，不看实现代码**
2. **每接口至少 3 个测试**：正常 + 边界 + 异常
3. **覆盖跨组件边界**：normalize → clean → validate → store 的衔接
4. **测试数据隔离**：不依赖外部网络

## 合并准入条件

```
□ ruff lint 零错误
□ pytest 100% 通过
□ 新增代码有对应测试
□ Review 确认无架构问题
□ Tester 确认接口测试通过
```

# 项目实施状态

## 已交付成果

### Phase 0: 项目脚手架 ✅
- `pyproject.toml` + uv 环境（50 依赖）
- Vite + React + TypeScript 前端骨架
- ruff + pre-commit 工具链
- 完整目录结构

### Phase 1: 数据层 ✅
- `DataSource` 抽象接口 + `AKShareAdapter` 实现
- 跨源数据归一化 `normalize_daily()`
- 数据清洗管道 `clean_daily()`
- A 股交易日历（本地缓存）
- 并行下载编排器（`ThreadPoolExecutor` + tqdm）
- Parquet 存储 + Manifest 追踪
- Schema 验证器系统
- 前视偏差防御

### Phase 2: 因子工程 ✅
- 29 个注册因子：技术(14) + 基本面(9) + A 股特色(6)
- `FactorRegistry` + `@register_factor` 装饰器
- 链式处理管道 `Winsorize >> Neutralize >> Standardize`
- 因子评估器：IC/ICIR/分位数/Fama-MacBeth/相关矩阵/换手率
- `FactorLoader` 透明缓存（Feather + MD5 key）

### Phase 3: 回测引擎 ✅
- `VectorizedBacktest`：T+1 锁定/涨跌停/权重方案/成本扣除
- `EventDrivenBacktest`：逐笔订单/头寸管理/填充模型
- `AShareCostModel`：佣金+印花税+过户费+滑点分离
- 15+ 绩效指标：Sharpe/Sortino/Calmar/Alpha/Beta/IR/胜率等
- `BacktestEngine`：单次运行/Walk-Forward/时间序列 CV
- `GridSearchOptimizer`：网格参数搜索
- `BacktestResult`：逐笔交易/回撤表/周期分解/Brinson 归因

### Phase 4: API 层 ✅
- FastAPI 应用工厂 + CORS + Router 注册
- 14 个 Pydantic 请求/响应模型
- 数据路由：状态查询/Symbol 列表/下载触发
- 因子路由：列表/详情/计算（连接 FactorRegistry）
- 策略路由：CRUD + 回测触发
- 回测路由：结果/报告/交易查询
- 20 个 API TestClient 测试

### Phase 5: 前端 Dashboard ✅
- 9 页：概览/数据管理/因子探索+详情/策略列表+设计器/回测运行+报告
- 真实 API 连接（axios + Zustand stores）
- Plotly 净值曲线组件
- 分类过滤、错误提示、加载态

### 质量管理
- `docs/QUALITY_ASSURANCE.md` 完整规范
- 三角色工作流程定义
- Reviewer 审查清单
- Tester 接口契约测试

## 测试覆盖率

| 类别 | 用例数 | 比例 |
|------|--------|------|
| 配置加载 | 6 | 1% |
| 数据层 | 195 | 46% |
| 因子工程 | 65 | 15% |
| 回测引擎 | 143 | 34% |
| API 层 | 20 | 5% |
| **合计** | **423** | **100%** |

## 后续路线图

所有 6 个核心阶段已完成。后续方向：

| 方向 | 内容 | 优先级 |
|------|------|--------|
| **Tushare 适配器** | 实现 Tushare Pro 数据源 | 📌 高 |
| **CI/CD** | GitHub Actions 自动测试 | 📌 高 |
| **参数优化** | Optuna 贝叶斯优化 | 中 |
| **因子报告** | 单因子自动生成报告 | 中 |
| **更多示例** | 均值回归/双均线策略 | 低 |
| **实时数据** | 行情推送/Python SDK | 低 |

# 技术选型

## Python 后端

| 组件 | 选型 | 理由 |
|------|------|------|
| **数据源** | akshare | 免费，无需 token |
| **计算** | pandas + numpy | 量化生态核心 |
| **API** | FastAPI | 异步、自动文档 |
| **存储** | pyarrow (Parquet) | 列存、高压缩 |
| **验证** | pydantic | 配置模型 |
| **日志** | structlog | 结构化 |
| **测试** | pytest + ruff | 质量保障 |

## 前端

| 组件 | 选型 |
|------|------|
| **框架** | React 19 + Vite |
| **语言** | TypeScript |
| **UI** | Ant Design 5 |
| **图表** | Plotly |
| **状态** | Zustand |
| **路由** | React Router v7 |

## A 股专属特性

| 特性 | 处理方式 |
|------|---------|
| T+1 交收 | 回测引擎内 enforce |
| 涨跌停限制 | cleaner 中 detect + backtest 中 enforce |
| 最小佣金 5 元 | cost model 内置 |
| 印花税（卖方） | cost model 内置 |
| 交易日历 | 本地缓存 Sina 数据 |
| 行业分类 | 申万 31 行业 |
| 财务发布日期 | ann_date 对齐 |
| 退市保留 | status 列追踪 |

# 附录：核心代码示例

## 使用流程

```python
from alphaforge.data.downloader import DataDownloader
from alphaforge.data.sources.akshare_adapter import AKShareAdapter
from alphaforge.data.normalizer import normalize_daily

# 1. 下载数据
dl = DataDownloader(data_dir="./data", source="akshare")
dl.download(universe="000300.SH", tables=["daily"],
            start="2025-01-01", end="2025-06-01")

# 2. 读取数据
df = dl.store.read("daily", symbols=["600519.SH"],
                   columns=["date", "close", "volume"])

# 3. 因子计算（Phase 2）
# factor = MomentumStrategy()
# signals = factor.generate_signals(data)

# 4. 回测（Phase 3）
# engine = BacktestEngine()
# result = engine.run(strategy, data)
```

## 添加新数据源

```python
from alphaforge.data.base import DataSource
from alphaforge.data.normalizer import normalize_daily

class MyCustomAdapter(DataSource):
    DAILY_COLUMN_MAP = {
        "raw_date": "date",
        "raw_code": "symbol",
        "raw_open": "open",
        # ...
    }

    def get_daily(self, symbols, start, end, **kwargs):
        raw_data = self._fetch(symbols, start, end)
        return normalize_daily(
            raw_data,
            column_map=self.DAILY_COLUMN_MAP,
            symbol_value=...,  # ensure_suffix(code)
        )
```
