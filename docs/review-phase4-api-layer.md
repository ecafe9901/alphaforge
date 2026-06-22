# Code Review: Phase 4 — API 层

**Reviewer**: Claude Code (Reviewer role)
**Scope**: 7 source files, 1 test file, 20 tests
**Date**: 2026-06-20
**Status**: 7 个发现（1 CRITICAL, 4 HIGH, 2 MEDIUM）

---

## 🔴 CRITICAL 1: `/api/v1/data/symbols?exchange=SH` 过滤条件永远不生效

| Field | Value |
|-------|-------|
| **File** | [data.py:64](src/alphaforge/api/routers/data.py#L64) |

**Issue**: 用户传入的 `exchange` 参数（如 `"SH"`）被 `upper()` 后与 `akshare_adapter` 返回的 `exchange` 列比较。但适配器的值是中国名称 `"上海证券交易所"` / `"深圳证券交易所"`，不是 `"SH"` / `"SZ"`。

```python
symbols = [s for s in symbols if s.get("exchange", "").upper() == exchange.upper()]
# 实际: "SH" == "上海证券交易所" ← 永远 False
```

**Failure scenario**: `GET /api/v1/data/symbols?exchange=SH` 永远返回空列表，用户以为数据源返回了空数据。排查数小时找不到原因。

**Fix**: 将 `exchange` 映射为代码格式再比较，或删除该参数（当前没有使用方）。

---

## 🟠 HIGH 2: `models/__init__.py` 中 13/14 个模型是死代码

| Field | Value |
|-------|-------|
| **File** | [models/__init__.py](src/alphaforge/api/models/__init__.py) |
| **Cross-cutting** | 所有 4 个 router 文件 |

**Issue**: 定义了 14 个 Pydantic 模型，但只有 `FactorComputeRequest` 被 import 使用。其他 13 个从未在任何地方引用：

- `ErrorResponse`, `DataStatusResponse`, `DownloadRequest`, `DownloadResponse`
- `FactorInfo`, `FactorComputeResponse`
- `StrategyCreateRequest`, `StrategyResponse`
- `BacktestTriggerRequest`, `BacktestTriggerResponse`
- `DrawdownInfo`, `PeriodBreakdown`, `TradeInfo`

所有端点都返回 raw `dict`，没有使用 `response_model`。OpenAPI `/docs` 页面显示 `object` 类型而非结构化 schema。

**Failure scenario**: 开发者阅读 `models/__init__.py` 作为 API 契约，发现与真实行为不符。生成的 API 客户端拿到 `any` 类型。修改端点返回结构时没有任何类型约束。

**Fix**: 两种修复方式：(a) 删掉死代码，保持现状；(b) 将所有端点改为 `response_model=` 引用 canonical 模型。建议选 (b)。

---

## 🟠 HIGH 3: 三个 router 中有本地重复的 Pydantic 模型

| File | 本地模型 | models/__init__.py 中的副本 |
|------|----------|---------------------------|
| [strategies.py:22](src/alphaforge/api/routers/strategies.py#L22) | `StrategyData` | `StrategyCreateRequest` (line 76) |
| [strategies.py:31](src/alphaforge/api/routers/strategies.py#L31) | `BacktestRequest` | `BacktestTriggerRequest` (line 96) |
| [data.py:18](src/alphaforge/api/routers/data.py#L18) | `DownloadBody` | `DownloadRequest` (line 30) — 且缺 `tables` 字段 |

**Issue**: 三对模型完全重复或近乎重复。`DownloadBody` 缺了 `tables` 字段。这些副本会各自漂移。

**Failure scenario**: 开发者在 models/__init__.py 中给 `DownloadRequest` 加 `table` 字段，但在 `DownloadBody` 中没加。前端发 `{"tables":["daily"]}` 但被静默丢弃，后端永远看不到这个字段。

**Fix**: 路由中直接 `from alphaforge.api.models import ...`，删除本地副本。

---

## 🟠 HIGH 4: 所有错误路径使用 HTTP 200 + `{"error": ...}` 而非 HTTPException

| Field | Value |
|-------|-------|
| **Files** | [factors.py:23](src/alphaforge/api/routers/factors.py#L23), [factors.py:42](src/alphaforge/api/routers/factors.py#L42), [strategies.py:83](src/alphaforge/api/routers/strategies.py#L83), [backtests.py:21](src/alphaforge/api/routers/backtests.py#L21), [backtests.py:35](src/alphaforge/api/routers/backtests.py#L35), [backtests.py:49](src/alphaforge/api/routers/backtests.py#L49) |

**Issue**: 6 个 "not found" 错误均返回 `{"error": "..."}` 配合 HTTP 200。标准 REST 应为 HTTP 404。客户端无法通过状态码区分成功与失败。

**Failure scenario**: `GET /api/v1/factors/UNKNOWN` 返回 200，客户端认为找到了，尝试访问 `data["name"]` 时 KeyError。API 网关、监控、重试逻辑无法捕获 4xx 错误。

**Fix**: `raise HTTPException(status_code=404, detail=msg)`。

---

## 🟠 HIGH 5: 数据路由 `/status` 文件计数逻辑有 bug

| Field | Value |
|-------|-------|
| **File** | [data.py:31-34](src/alphaforge/api/routers/data.py#L31-L34) |

**Issue**: 第一个循环用 `p.stem` 做 key（`"daily"`），第二个循环用 `p.parent.name` 做 key（`"parquet"`）。两层结果写入同一个 dict，产生冲突：

```python
for p in store_dir.glob("*.parquet"):   # tables[p.stem] = 0
for p in store_dir.rglob("*.parquet"):  # tables[p.parent.name] += 1
```

**Failure scenario**: `data/parquet/daily.parquet` 存在时返回 `{"tables": {"daily": 0, "parquet": 1}}`。`daily` 的 0 是误导性的。

**Fix**: 用 `p.parent.name` 统一做 key，且删掉第一个循环（rglob 已覆盖全部）。

---

## 🟡 MEDIUM 6: `_strategies` 和 `_results` 是模块级可变状态，无测试隔离

| Field | Value |
|-------|-------|
| **Files** | [strategies.py:19](src/alphaforge/api/routers/strategies.py#L19), [backtests.py:13](src/alphaforge/api/routers/backtests.py#L13) |

**Issue**: `_strategies` 和 `_results` 是模块级 dict。Python 模块导入后被缓存，多个 `create_app()` 或 `TestClient` 共享同一个 dict。pytest 默认按源码顺序执行，掩藏了顺序依赖。

**Failure scenario**: `pytest --random-order` 时测试失败，因为 `test_list_strategies_empty` 可能看到前一个测试留下的策略。`_results` 虽无写入（死代码），但未来添加写入后会即刻出问题。

**Fix**: 将状态移到 `create_app()` 内的闭包或类实例中，或使用每个测试的 fixture 重置。

---

## 🟡 MEDIUM 7: compute_factor 返回额外字段不在 FactorComputeResponse 中

| Field | Value |
|-------|-------|
| **File** | [factors.py:44-51](src/alphaforge/api/routers/factors.py#L44-L51) |

**Issue**: `compute_factor` 响应 dict 包含 `"category"` 和 `"requires"`，但 `FactorComputeResponse` 模型仅定义 `status`/`factor`/`n_values`/`cache_hit`。一旦有人添加 `response_model=FactorComputeResponse`，这两个字段会被 Pydantic 静默丢弃。

**Failure scenario**: 前端期望 `response["category"]`，添加 `response_model` 后突然 KeyError。

**Fix**: 统一到 `FactorComputeResponse`（补上 `category`/`requires`）或删掉多余字段。

---

## Summary

| Severity | Count | Key Impact |
|----------|-------|------------|
| 🔴 CRITICAL | 1 | exchange 过滤永远不生效，用户以为数据为空 |
| 🟠 HIGH | 4 | models 死代码(13/14)、本地重复模型会漂移、错误没有 HTTP 状态码、status 文件计数 bug |
| 🟡 MEDIUM | 2 | 模块级可变状态无隔离、compute 响应含额外字段 |

**Criticality assessment**: 整体上 API 层的功能端点（health、factor list/detail）是正确的。主要问题集中在：`models/__init__.py` vs 实际 endpoint 行为的明显脱节（HIGH 2+3），以及 REST 规范性的缺失（HIGH 4）。建议优先修 CRITICAL 1 (exchange 过滤) 和 HIGH 4 (HTTP 状态码)，其余在 Phase 5 前端对接时一并处理。
