# Code Review: Phase 3 — 回测引擎

**Reviewer**: Claude Code (Reviewer role)
**Scope**: 7 source files + 7 test files, 143 tests
**Date**: 2026-06-20
**Status**: 9 findings (3 CRITICAL, 4 HIGH, 2 MEDIUM)

---

## 🔴 CRITICAL 1: Brinson 归因使用随机噪声替代真实计算

| Field | Value |
|-------|-------|
| **File** | [results.py:214](src/alphaforge/backtest/results.py#L214) |
| **Method** | `compute_attribution()` |

**Issue**: 选股效应使用 `np.random.uniform(-0.02, 0.05)` 生成随机值，而非真实的行业回报率计算：

```python
selection = pw * np.random.uniform(-0.02, 0.05)  # simplified
```

这导致每次调用都产生不同结果，完全是不可重现的伪数。真实的 Brinson 模型应为：
- `selection = bw * (portfolio_ind_return - benchmark_ind_return)`

**Failure scenario**: 分析师运行归因，选股效应 +2.3%；不做任何数据变更立即重跑，结果为 -1.8%。下游策略决策被不可重现的数据污染。

**Fix**: 删除随机值；必须实际计算各行业组合与基准的回报差异。如果当前数据不足以支持完整计算，应返回明确的占位信息而非随机数。

---

## 🔴 CRITICAL 2: 事件驱动 `total_equity` 使用成本价而非市价估值

| Field | Value |
|-------|-------|
| **File** | [event_driven/engine.py:66](src/alphaforge/backtest/event_driven/engine.py#L66) |
| **Class** | `Portfolio.total_equity` |

**Issue**: `total_equity` 通过 `quantity * avg_cost` 对持仓估值（原始成本基础），不清算浮动盈亏：

```python
return self.cash + sum(p.quantity * p.avg_cost for p in self.positions.values())
```

文档字符串说 "market value"，但实现用的是成本价。一个翻倍的股票仍按其买入成本计入，使 `total_equity` 被严重低估。

这个值传递给 `port_value`（line 225），这是 `current_weight` 和 `weight_diff` 的分母。分母太小，导致权重计算系统性偏差。

注意：`record_equity()` 中 `equity_history` 使用了 `prices.get(pos.symbol, pos.avg_cost)` 正确按市价估值，所以历史净值曲线是对的 —— 但引擎核心循环用的是错误的值。

**Failure scenario**: 组合中某股票翻倍。`total_equity` 显示 110 万（成本），实际应为 200 万。`current_weight` 误报该股 18%，实际上只有 10%。引擎错误地卖出该股，产生不必要的交易。

**Fix**: 使用市场价代替成本价：需要传入当前价格字典。

---

## 🔴 CRITICAL 3: 向量化 T+1 权重重新归一化为空操作

| Field | Value |
|-------|-------|
| **File** | [vectorized.py:210-212](src/alphaforge/backtest/vectorized.py#L210-L212) |
| **Method** | `run()` — T+1 constraint branch |

**Issue**: T+1 锁仓后的权重重新归一化公式是数学上的空操作：

```python
total_w = weights.sum()
if total_w > 0:
    weights = weights / total_w * weights.sum()
```

`weights.sum()` 在 line 210 和 line 212 是同一个值（weights 在 line 208 后被修改但 sum 没有改）。所以 `weights / total_w * total_w = weights`，不做任何事。

**Failure scenario**: 持仓 A=0.40, B=0.40。目标 A=0.60, B=0.40。A 在 T+1 锁定期。约束后 A=0.40, B=0.40。应该重新归一化为 A=0.50, B=0.50（或 `weights/sum`），但 weights 保持不变。0.20 资本闲置在现金中，且永远不会被分配。

**Fix**: `weights = weights / total_w`（简单归一化到 1.0）。

---

## 🟠 HIGH 4: `benchmark_returns` 和 `turnover` 从未传递给 metrics

| Field | Value |
|-------|-------|
| **File** | [engine.py:96](src/alphaforge/backtest/engine.py#L96) |
| **Method** | `BacktestEngine.run()` |

**Issue**: `BacktestResult` 有 `benchmark_returns` 字段，但没有代码路径设置它。engine.py 的 metrics 调用也只传了 returns：

```python
metrics = compute_performance_metrics(result.returns)
```

没有传 `result.turnover` 或 `benchmark_returns`。这导致 alpha/beta/information_ratio 永远不在 metrics 中，turnover-based 指标（avg_holding_period）也永远缺失。

另外，事件驱动引擎的 BacktestResult 也不设置 `gross_returns` 字段。

**Failure scenario**: 用户期待 `result.metrics["alpha"]` 或 `result.metrics["avg_holding_period"]`，得到 KeyError。

**Fix**: 改为 `compute_performance_metrics(result.returns, result.benchmark_returns, result.turnover)`。同时在 engine.run() 中设置 result.benchmark_returns（如果有基准数据）。

---

## 🟠 HIGH 5: `engine.run()` kwarg 转发静默丢弃未知参数

| Field | Value |
|-------|-------|
| **File** | [engine.py:80-85](src/alphaforge/backtest/engine.py#L80-L85) |
| **Method** | `BacktestEngine.run()` — vectorized kwargs extraction |

**Issue**: vectorized 模式的 kwarg 提取使用 `.pop()` 取走已知参数，剩余 kwargs 静默丢弃：

```python
ve_kwargs = {k: kwargs.pop(k) for k in [...] if k in kwargs}
# remaining kwargs are silently dropped
```

如果用户传入 `t_plus1`（少了下划线），它不会被任何 `.pop()` 匹配，也不会报错，而是静默使用默认值 True。对于事件驱动模式，kwargs 整个不转发。

**Failure scenario**: 用户拼写 `"weigh_scheme"` 应为 `"weight_scheme"`，无任何错误提示，回测使用了错误的 equal 权重。用户可能数小时排查不清为什么信号加权不起作用。

**Fix**: 对剩余 kwargs 做验证或至少 warning 记录不认识的参数。

---

## 🟠 HIGH 6: Walk-forward 测试评估没有 try/except 保护

| Field | Value |
|-------|-------|
| **File** | [engine.py:170](src/alphaforge/backtest/engine.py#L170) |
| **Method** | `walk_forward()` |

**Issue**: 训练循环（line 158-160）用 `try/except TypeError` 保护策略构造，如果 `strategy_class(**params)` 失败则 fallback 到 `strategy_class()`。但测试评估（line 170）直接调用 `strategy_class(**params)` 没有保护：

```python
test_result = self.run(strategy_class(**params), test_data, **kwargs)
```

如果策略构造函数对参数有要求，训练可能静默 fallback 到默认参数但测试崩溃。

**Failure scenario**: 策略需要 `lookback: int` 参数。walk-forward 训练的 `TypeError` 被静默捕获，用默认策略跑出评分。测试时同样参数直接崩溃，walk-forward 提前终止，用户拿到损坏的结果。

**Fix**: 同样加 try/except，或者在训练时如果捕获到 TypeError，跳过该参数组合（而不是用默认策略）。

---

## 🟠 HIGH 7: 事件驱动部分成交未重新计算交易成本

| Field | Value |
|-------|-------|
| **File** | [event_driven/engine.py:82-84](src/alphaforge/backtest/event_driven/engine.py#L82-L84) |
| **Method** | `Portfolio.buy()` — partial fill |

**Issue**: 现金不足时 quantity 减少，但 `cost` 是为原始数量计算的，没有被重新计算：

```python
max_shares = int((self.cash - cost) / price)
quantity = max(0, max_shares)
```

现金扣除是 `turnover + cost`，其中 cost 是针对更大的数量。由于最小佣金阈值，系统性地多扣了现金（"现金泄漏"）。

**Failure scenario**: 现金=100, price=10, 请求 10 股，cost=15。`max_shares=int((100-15)/10)=8`。现金减少 `8*10 + 15 = 95`。但 8 股的实际成本应为约 13（佣金比例重新计算），现金多扣了约 2。几百笔交易后积累为显著回报误差。

**Fix**: 部分成交后重新调用 `calc_trade_cost()` 计算实际成本。

---

## 🟡 MEDIUM 8: `_build_trade_diary` 中硬编码 1,000,000 名义本金

| Field | Value |
|-------|-------|
| **File** | [vectorized.py:288](src/alphaforge/backtest/vectorized.py#L288) |
| **Method** | `_build_trade_diary()` |

**Issue**: `shares` 是权重（0.0~1.0），但乘以 `1_000_000` 假设 100 万初始本金：

```python
shares=int(abs(shares) * 1_000_000)
```

对于不同 initial_capital 设置，报告的成本会偏离实际值。

**Fix**: 需要知道实际的组合价值来将权重转为股数。当前设计没有传递这个值 —— 可以用 `position_weight * total_portfolio_value / price` 计算真实股数。

---

## 🟡 MEDIUM 9: `total_cost_rate()` 中的印花税除以 2 不合理

| Field | Value |
|-------|-------|
| **File** | [cost.py:77](src/alphaforge/backtest/cost.py#L77) |
| **Method** | `total_cost_rate()` |

**Issue**: 方法将印花税率除以 2 来估算单边成本：

```python
return self.commission_rate + self.transfer_fee_rate + self.stamp_duty_rate / 2
```

印花税只在卖出时收取（0.05%），买入不收。对于纯单边成交，除以 2 意味着假设 50% 买入/50% 卖出，这取决于策略的换手模式和方向。对于做多策略，卖出时才产生印花税，这个近似会系统性低估成本。

实际上，在向量化回测中交易成本是通过 `positions.diff()` 计算的——diff 可能表示买入或卖出。用 total_cost_rate 乘以 abs(diff) 对买入侧也多扣了印花税。

**Failure scenario**: 日频换手的策略，每日全仓替换。daily_turnover ≈ 2.0（完全换手）。买入成本 = 0.025% + 0.001% = 0.026%；卖出成本 = 0.025% + 0.05% + 0.001% = 0.076%。真实平均单边 = 0.051%。`total_cost_rate()` = 0.025% + 0.001% + 0.025% = 0.051%，恰好一致。但如果策略只建仓（买入为主），真实成本被高估；如果策略只减仓（卖出为主），真实成本被低估。

**Fix**: 在计算 `cost_series` 时根据 turnover 的符号（买入 vs 卖出）分别计算成本。或者至少明确在 docstring 中说明近似假设。

---

## Summary

| Severity | Count | Key Impact |
|----------|-------|------------|
| 🔴 CRITICAL | 3 | 随机归因（不可重现）、total_equity 成本价估值（权重错误）、T+1 归一化空操作（闲置资本） |
| 🟠 HIGH | 4 | bench/turnover 未传 metrics、kwarg 静默丢弃、walk-forward 测试崩溃、部分成交现金泄漏 |
| 🟡 MEDIUM | 2 | 交易日记成本硬编码、total_cost_rate 印花税近似 |

**Criticality assessment**: CRITICAL-2 (total_equity 成本价估值) 是最危险的 —— 它系统性扭曲了所有权重计算和交易决策，且事件驱动模式下整个回测结果都不可靠。建议优先修复 3 个 CRITICAL 和 4 个 HIGH，MEDIUM 可后续迭代。
