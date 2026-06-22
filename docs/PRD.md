# AlphaForge — A 股量化策略研究系统 · 需求文档

## 项目概述

从空白目录构建一个专业级、本地优先的 A 股量化投资研究平台，支持数据管理、因子研究、策略回测和绩效分析全流程。

**技术选型：** Python 后端（数据处理/回测引擎） + TypeScript/React 前端（可视化 Dashboard）
**目标市场：** A 股（中国沪深市场）
**当前阶段：** 输出完整的 PRD，确认后再分阶段实现

---

## 架构总览

```
Frontend (React/TypeScript + Ant Design + Plotly)
       │ REST API
Backend (FastAPI/Python)
       │
  ┌────┼────────────┐
  │    │            │
Data  Factors   Backtest
Layer Engine    Engine
       │
  Local Storage (Parquet + Feather + Parquet Manifest)
```

### 跨源数据归一化架构

```
 Tencent API       East Money API        Tushare Pro           Spot EM
(date,open,close,  (日期,开盘,收盘,      (ts_code,trade_date,  (代码,最新价,
 high,low,amount)   最高,最低,成交量...)    open,close,vol...)    涨跌幅,成交额...)
       │                  │                    │                   │
       ▼                  ▼                    ▼                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     normalize_daily()                                │
│                                                                     │
│  1. rename(columns=column_map)   ← 每源一份映射表,中文→英文统一     │
│  2. symbol = ensure_suffix(code) ← 代码统一为 600519.SH 格式         │
│  3. 缺失必选列填充 None          ← 列集合统一                       │
│  4. 列序重排 fixed order         ← 列顺序统一                       │
│  5. date → datetime64[ns]        ← dtype 统一                       │
└─────────────────────────────────────────────────────────────────────┘
       │
       ▼
     symbol, date, open, high, low, close, volume, amount
     (所有适配器输出格式完全一致)
```

---

## 核心模块

### 1. 数据层 (Data Layer)
- **抽象数据源接口**：支持 AKShare（免费）和 Tushare Pro（需 Token），可扩展
- **本地存储**：Parquet（原始行情/财务数据）+ Feather（因子缓存）+ SQLite（元数据）
- **A 股特性**：交易日历（含春节/国庆等）、ST 标记、涨跌停状态、IPO 日期、复权处理
- **禁忌避免**：财务数据按实际发布日期对齐，防止前视偏差（look-ahead bias）
- **跨源数据归一化**：不同数据源的列名/顺序/代码格式差异通过统一 `normalize_daily()` 层解决，保证输出格式一致
- **多数据源容灾**：日线行情主用 Tencent API（更稳定），自动回退到 East Money API
- **数据可靠性校验**：内置 Schema 验证器覆盖 OHLC 关系、价格非负、唯一性、涨跌停状态等
- **测试覆盖率**：121 个测试覆盖数据获取、清洗、存储、前视偏差防御、幂等性、边界条件

### 2. 因子工程 (Factor Engineering)
- **因子分类**：技术因子（趋势/动量/波动/量价）+ 基本面因子（估值/成长/质量/杠杆）+ A 股特色因子（市值/换手率/涨停/IP0 年龄）
- **因子注册**：`@register_factor` 装饰器自动发现
- **因子评估**：IC/Rank IC/ICIR、分位数收益分析、Fama-MacBeth 回归、分组 IC
- **因子处理**：去极值（MAD/百分位）、中性化（行业/市值）、标准化（Z-score）

### 3. 策略引擎 (Strategy Engine)
- **策略接口**：信号类（SignalStrategy）和组合类（PortfolioStrategy）
- **参数优化**：网格搜索 → 随机搜索 → 贝叶斯优化（optuna）
- **Walk-forward 分析**：滚动时间窗口防过拟合

### 4. 回测引擎 (Backtest Engine)
- **向量化回测**：快速，适用于大股票池批量筛选
- **事件驱动回测**：逼真模拟，支持限价单/市价单
- **A 股约束**：T+1 交割、涨跌停限制、停牌过滤、最小佣金 5 元
- **交易成本模型**：佣金(0.025%) + 印花税(卖方0.05%) + 过户费(0.001%) + 滑点
- **绩效指标**：Sharpe/Sortino/Calmar、最大回撤、Alpha/Beta、IC、胜率、盈亏比等
- **归因分析**：Brinson 归因、因子归因

### 5. API 层 (FastAPI)
- RESTful 端点覆盖数据管理、因子计算、策略回测全流程
- Pydantic 模型做请求/响应校验
- 异步支持长耗时回测任务

### 6. 前端 Dashboard (React/TypeScript)
- 数据管理页、因子探索页、回测报告页
- Plotly 交互式图表：净值曲线、月度收益率热力图、IC 时间序列、分位数收益柱状图

---

## 项目目录结构

```
alphaforge/
├── pyproject.toml       # Python 项目配置
├── config.yaml          # 用户配置文件
├── src/alphaforge/      # Python 主包
│   ├── config/          # 配置管理（Pydantic schema + YAML loader）
│   ├── data/            # 数据层
│   │   ├── base.py          # DataSource 抽象基类
│   │   ├── normalizer.py    # 跨源数据归一化（列名/顺序/symbol 格式）
│   │   ├── calendar.py      # A 股交易日历（本地缓存 Parquet）
│   │   ├── cleaner.py       # 数据清洗管道（去空/去重/涨跌停标记）
│   │   ├── downloader.py    # 下载编排器（全量+增量+Manifest 追踪）
│   │   ├── registry.py      # 数据源工厂
│   │   ├── schema/          # 统一列 Schema + 校验器（OHLC/唯一性/日期等）
│   │   ├── sources/
│   │   │   ├── akshare_adapter.py  # AKShare（腾讯主+东方财富备）
│   │   │   └── tushare_adapter.py  # Tushare Pro 骨架
│   │   └── store/
│   │       ├── __init__.py  # Parquet 读写封装
│   │       └── manifest.py  # 下载 Manifest 追踪
│   ├── factors/         # 因子工程（technical/ fundamental/ alternative/）
│   ├── strategy/        # 策略引擎（optimizer/ examples/）
│   ├── backtest/        # 回测引擎（event_driven/）
│   ├── api/             # FastAPI（routers/ models/）
│   └── utils/           # 工具函数
├── dashboard/           # 前端 React 项目
│   └── src/
│       ├── api/         # API 客户端
│       ├── pages/       # 页面组件
│       └── charts/      # 图表组件
├── data/                # 本地数据存储
├── notebooks/           # Jupyter 研究笔记本
├── tests/               # 测试
└── scripts/             # 实用脚本
```

---

## 分阶段实施路线图

| 阶段 | 内容 | 预计时长 |
|------|------|---------|
| **Phase 0**: 项目脚手架 | Python 包 + React 项目初始化、工具链配置、目录结构 | Week 1 |
| **Phase 1**: 数据层 | DataSource 抽象、AKShare 适配器、Parquet 存储、交易日历、数据下载器 | Weeks 2-3 |
| **Phase 2**: 因子库 | 50+因子实现、缓存、因子评估工具 | Weeks 4-6 |
| **Phase 3**: 回测引擎 | 向量化+事件驱动回测、A股约束、绩效指标、参数优化 | Weeks 7-9 |
| **Phase 4**: API 层 | FastAPI 端点、Pydantic 模型 | Week 10 |
| **Phase 5**: 前端 Dashboard | React 可视化页面、交互式图表 | Weeks 11-13 |
| **Phase 6**: 打磨与文档 | 测试覆盖、性能优化、文档、示例策略 | Week 14 |

---

## A 股市场注意事项（已纳入设计）

- **T+1 交收**：买入当日不可卖出
- **涨跌停板**：主板 ±10%、ST ±5%、科创/创业板 ±20%
- **最小佣金**：每笔 5 元下限
- **交易成本**：印花税仅卖方 0.05%
- **行业分类**：申万 31 个一级行业
- **常用基准**：沪深 300 / 中证 500 / 中证 1000
- **财务数据对齐**：按实际公告日期（ann_date），而非报告期
- **存续偏差**：保留退市股票

---

## 验证方式

1. **Phase 0**: `python -c "import alphaforge"` 成功 + `cd dashboard && pnpm dev` 启动
2. **Phase 1**: 运行下载脚本，检查 Parquet 文件生成 → **✅ 已完成，121 项测试通过**
   - 日线行情从 Tencent API 获取（含 East Money 自动容灾）
   - 跨源数据格式归一化验证（列名/顺序/symbol 格式完全一致）
   - 前视偏差防御测试（财务数据按公告日对齐，不能在 4 月用 Q1 报告）
3. **Phase 2**: 因子计算脚本，输出 IC 序列和分位数收益图
4. **Phase 3**: 回测脚本，输出绩效指标报告
5. **Phase 4**: 启动 FastAPI，访问 `/docs` Swagger 页面
6. **Phase 5**: 打开 localhost:3000，交互式操作全流程

## 质量保障体系

详见 [QUALITY_ASSURANCE.md](QUALITY_ASSURANCE.md)

项目采用三角色分工：

```
Dev（实现） → Reviewer（审查） → Tester（独立测试） → 合并准入
```

- **代码审查官**：审查代码正确性/可读性/性能，不修改代码
- **测试工程师**：只看接口签名，不看实现，独立设计边界/异常测试
- **合并准入**：ruff ✅ → pytest 100% ✅ → Review ✅ → Tester ✅

---

## 测试快照

| 类别 | 用例数 | 状态 |
|------|--------|------|
| 配置加载 | 6 | ✅ |
| 数据获取（AKShare 适配器） | 4 | ✅ |
| 数据清洗与一致性 | 40 | ✅ |
| 跨源格式归一化 | 21 | ✅ (2 跳过) |
| 前视偏差与 A 股特性 | 25 | ✅ |
| Manifest 追踪 | 5 | ✅ |
| Parquet 存储 | 5 | ✅ |
| Schema 校验器 | 17 | ✅ |
| **合计** | **123** | **✅ 121 passed, 2 skipped** |
