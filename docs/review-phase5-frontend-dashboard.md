# Code Review: Phase 5 — Dashboard 前端

**Reviewer**: Claude Code (Reviewer role)
**Scope**: 15 frontend source files (TSX/TS), 1 build check
**Date**: 2026-06-21
**Status**: 8 个发现（1 CRITICAL, 4 HIGH, 3 MEDIUM）

---

## 🔴 CRITICAL 1: `StrategyDesigner` 忽略 `:id` 路由参数 — 编辑功能完全断裂

| Field | Value |
|-------|-------|
| **File** | [StrategyDesigner.tsx](dashboard/src/pages/strategies/StrategyDesigner.tsx) |
| **Route** | `/strategies/:id` → `StrategyDesigner` (App.tsx:35) |

**Issue**: 组件从未调用 `useParams`、不获取已有策略、不填充表单。`:id` 被静默忽略。保存时永远调用 `createStrategy` (POST)，做的是创建新策略而非更新。

**Failure scenario**: 用户导航到 `/strategies/abc-123` 期望编辑已有策略，看到空白表单，填写后点击保存 → 创建了**新策略**。原策略的数据丢失且无法从 UI 编辑。

**Fix**: 使用 `useParams` 读取 id，如果有 id 则改为从 API 加载已有策略数据并填充表单；区分 POST（新建）和 PUT/PATCH（更新）。

---

## 🟠 HIGH 2: `FactorExplorer` 挂载时双重请求

| Field | Value |
|-------|-------|
| **File** | [FactorExplorer.tsx:42-48](dashboard/src/pages/factors/FactorExplorer.tsx#L42-L48) |

**Issue**: 两个 `useEffect` 在挂载时同时触发：
```tsx
useEffect(() => { fetchFactors(); }, []);              // ① mount → 拉取全部
useEffect(() => { fetchFactors(category); }, [category]); // ② category="" → 拉取全部
```
① 和 ② 发出完全相同的 API 请求。② 的结果覆盖 ①，造成 loading 闪烁。

**Failure scenario**: 每次页面加载产生两个重复网络请求。慢连接下用户看到 loading spinner 闪两次。

**Fix**: 合并为一个 useEffect：`useEffect(() => { fetchFactors(category || undefined); }, [category]);`

---

## 🟠 HIGH 3: `FactorDetail` — id 缺失时永久 loading + "undefined" 标题

| Field | Value |
|-------|-------|
| **File** | [FactorDetail.tsx:25,34-41](dashboard/src/pages/factors/FactorDetail.tsx#L25-L41) |

**Issue**: 当 `id` 为 `undefined` 时（导航到 `/factors/`），`useEffect` 中 `if (!id) return` 退出了，但 `loading` 仍为 `true` 且永远不设为 `false`。渲染结果显示 "因子详情: undefined" + 永久旋转的 Spin。

**Failure scenario**: 用户直接访问 `/factors/`，看到 "因子详情: undefined" 和无限加载遮罩，无法恢复。

**Fix**: `if (!id) return null` 加上前置守卫，或 `setLoading(false)`。

---

## 🟠 HIGH 4: `FactorExplorer` + `FactorDetail` 中 `requires.join()` 因 null/undefined 崩溃

| Field | Value |
|-------|-------|
| **Files** | [FactorExplorer.tsx:66](dashboard/src/pages/factors/FactorExplorer.tsx#L66), [FactorDetail.tsx:63,65](dashboard/src/pages/factors/FactorDetail.tsx#L63) |

**Issue**: `requires.join(", ")` 和 `Object.keys(params)` 可能崩溃，因为 API 响应中的字段可能缺失。

```tsx
// FactorDetail.tsx:63
detail.requires.join(", ")        // TypeError: Cannot read properties of undefined
// FactorDetail.tsx:65
Object.keys(detail.params)        // TypeError
// FactorExplorer.tsx:66
r.join(", ")                      // TypeError
```

**Failure scenario**: 后端返回一个缺失 `requires` 或 `params` 字段的因子记录。整个页面崩溃，白屏。

**Fix**: `(detail.requires ?? []).join(", ")`, `Object.keys(detail.params ?? {})`, 等。

---

## 🟠 HIGH 5: 多组件中 `error` 状态从不渲染—静默失败

| Field | Value |
|-------|-------|
| **Files** | 所有页面组件 |

**Issue**: `factorStore` 和 `backtestStore` 都维护 `error: string | null` 字段并在 catch 中设置，但没有任何组件读取或渲染它。同时 `FactorExplorer.tsx`、`DataManager.tsx`、`Overview.tsx` 等多处的 `.catch(() => {})` 静默吞掉所有错误。

**Failure scenario**: 后端离线时用户看到的全是 0 或空表格，没有任何错误提示，无法区分"无数据"和"加载失败"。

**Fix**: 在 UI 中显示 `error` 状态（例如用 `Alert` 组件），删除空的 catch 块。

---

## 🟡 MEDIUM 6: `DataManager` 中的数据源选择器和日期选择器是死 UI

| Field | Value |
|-------|-------|
| **File** | [DataManager.tsx:82-89](dashboard/src/pages/data/DataManager.tsx#L82-L89) |

**Issue**: `<Select>`（数据源）和 `<DatePicker.RangePicker>` 既没有 `onChange` 处理函数，状态也未保存。下载按钮完全忽略这些输入。

**Failure scenario**: 用户选择 "Tushare Pro" 并设置日期范围后点击下载 → 两者都被后端默认值取代，用户可能数小时后才发现使用了错误的数据源。

**Fix**: 用 `useState` 保存选择的值，并传递到下载请求中。

---

## 🟡 MEDIUM 7: `strategyId`/`backtest_id` 字段名不一致的风险

| Field | Value |
|-------|-------|
| **Files** | [backtestStore.ts:49,60](dashboard/src/stores/backtestStore.ts#L49), [BacktestRunner.tsx](dashboard/src/pages/backtest/BacktestRunner.tsx) |

**Issue**: `createStrategy` 读取 `res.data.id` 但 `runBacktest` 读取 `res.data.backtest_id`。后端确实这样返回（POST `/strategies` → `{"id": ...}`, POST `strategies/{id}/backtest` → `{"backtest_id": ...}`），所以当前是对的。但前端不统一，一旦后端重构字段名，两者会静默返回 `null`。同时 BacktestRunner 直接调用 `client.get("/strategies")` 不经过 store。

**Failure scenario**: 后端将来改为统一用 `strategy_id`。`createStrategy` 静默返回 `null`，不设 error 状态，调用方以为创建成功了但在导航后发现找不到新策略。

**Fix**: 抽象为统一模式；BacktestRunner 改用 store 的 `fetchStrategies`。

---

## 🟡 MEDIUM 8: 未使用的 `@tanstack/react-table` 依赖

| Field | Value |
|-------|-------|
| **File** | [package.json:23](dashboard/package.json#L23) |

**Issue**: `@tanstack/react-table` 在 dependencies 中但 `src/` 中没有任何地方 import。所有表格都使用 Ant Design `<Table>`。

**Failure scenario**: 构建体积中增加了未使用的代码。新人可能误以为该项目的主要表格框架是 TanStack Table。

**Fix**: 从 `package.json` 中移除。

---

## Summary

| Severity | Count | Key Impact |
|----------|-------|------------|
| 🔴 CRITICAL | 1 | StrategyDesigner 编辑功能断裂：id 被忽略，永远创建新策略 |
| 🟠 HIGH | 4 | 双重请求、无限 loading、null 崩溃、错误从不渲染 |
| 🟡 MEDIUM | 3 | 死 UI 控件、字段名不一致、未使用依赖 |
