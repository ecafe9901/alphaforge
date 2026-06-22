# Code Review: Phase 2 — Factor Engineering

**Reviewer**: Claude Code (Reviewer role)
**Scope**: 22 source files, 8 test files, 65 tests
**Date**: 2026-06-20
**Status**: 8 findings (3 CRITICAL, 2 HIGH, 2 MEDIUM, 1 LOW)

---

## CRITICAL 1: Growth factor sign inversion when base is negative

| Field | Value |
|-------|-------|
| **File** | [growth.py:22](src/alphaforge/factors/fundamental/growth.py#L22) |
| **Factor** | `NP_GROWTH_YOY`, `EPS_GROWTH_YOY` |

**Issue**: `pct_change(periods=4)` computes `(value[t] - value[t-4]) / value[t-4]`, but the docstring says the denominator should be `|value[t-4]|`. When the year-ago value is **negative** (common for net_profit), the growth rate sign **inverts**.

**Concrete example**:
| Scenario | value[t-4] | value[t] | Correct | `pct_change` |
|----------|-----------|---------|---------|-------------|
| Loss halved (improvement) | -100 | -50 | **+0.50** | **-0.50** ✗ |
| Loss doubled (worsening) | -100 | -200 | **-1.00** | **+1.00** ✗ |
| Turned profitable | -100 | +50 | **+1.50** | **-1.50** ✗ |

The "loss doubled → positive growth" case is the worst: a company whose losses worsen gets a **positive** factor signal, directly contradicting the factor's intended meaning.

**Fix**: Use `np.where(base == 0, 0, (val - base) / np.abs(base))` instead of `pct_change`.

---

## CRITICAL 2: ADX `_smooth()` cannot recover from NaN input

| Field | Value |
|-------|-------|
| **File** | [trend.py:94-107](src/alphaforge/factors/technical/trend.py#L94-L107) |
| **Factor** | `ADX_14` |

**Issue**: The `_smooth()` function's "NaN recovery" loop is fundamentally broken. When a single NaN appears in the input array at position j, the main smoothing loop produces NaN from j to end. The recovery loop sets position j to 0.0, but positions j+1..end **remain NaN** because:

1. `nan_mask` is captured statically before the recovery loop — it is never recomputed after `smoothed[j]` is set to 0.0
2. Even if it were, position j+1 was computed as `smoothed[j] - smoothed[j]/n + arr[j+1]` where `smoothed[j]` was NaN at that point, so it's permanently NaN

**Failure scenario**: Any single high/low/close NaN (e.g., from a data gap during a stock suspension) causes 80%+ of that symbol's ADX values to be NaN.

**Fix**: Replace the NaN recovery with a forward-fill approach, or filter out rows with NaN inputs before smoothing.

---

## CRITICAL 3: `invalidate()` glob pattern never matches cache files

| Field | Value |
|-------|-------|
| **File** | [loader.py:89-93](src/alphaforge/factors/loader.py#L89-L93) |
| **Module** | `FactorLoader` |

**Issue**: `invalidate(factor_name)` searches for `f"{factor_name}_*.feather"` (e.g. `RSI_14_*.feather`), but cache files are stored as `{cache_key}.feather` (e.g. `a1b2c3d4e5f67890.feather`). The factor name is hashed into the cache key, not included in the filename.

**Failure scenario**: Calling `loader.invalidate("RSI_14")` reports success but deletes **zero files**. Stale cache data persists indefinitely. The user gets old factor values even after data changes.

**Fix**: Either (a) include the factor name in the filename: `f"{factor_name}_{cache_key}.feather"`, or (b) change `invalidate` to clear the entire cache and log a warning.

---

## HIGH 4: NaN forward returns silently corrupt IC / decile / Fama-MacBeth

| Field | Value |
|-------|-------|
| **File** | [evaluator.py:60-67](src/alphaforge/factors/evaluator.py#L60-L67) |
| **Functions** | `ic()`, `decile_analysis()`, `fama_macbeth()` |

**Issue**: `factor.loc[mask].dropna()` filters NaN from factor values, but `forward_return.loc[mask]` is **not filtered**. When `compute_forward_returns()` produces NaN (e.g., last N days where shift(-N) fails, or delisted stocks), `scipy.stats.spearmanr()` with `nan_policy='propagate'` returns NaN for the entire day's IC.

The same pattern exists in `decile_analysis()` (line 120) and `fama_macbeth()` (line 194).

**Failure scenario**: In the last 20 trading days, most stocks have NaN forward returns for `ret_20d`. Every day's IC is NaN. The user sees an empty IC series and doesn't know why.

**Fix**: Filter NaN from both sides: `r_vals = forward_return.loc[mask].dropna()`, then `common = f_vals.index.intersection(r_vals.index)`.

---

## HIGH 5: Neutralize infects entire cross-section with NaN from one stock

| Field | Value |
|-------|-------|
| **File** | [processor.py:134-146](src/alphaforge/factors/processor.py#L134-L146) |
| **Processor** | `Neutralize` |

**Issue**: When any stock in the cross-section has a NaN factor value for a given date, `np.linalg.lstsq()` with NaN in y produces NaN coefficients, which makes **all** residuals NaN for that entire trading day. One stock with NaN wipes out the neutralized factor for thousands of stocks.

**Failure scenario**: A newly-listed stock with only 5 days of data gets NaN for a 20-day SMA factor. The Neutralize processor runs daily cross-sectional regression. That day, 4000+ stocks all receive NaN residuals because `y_t` contains one NaN.

**Fix**: Before regression, filter X and y to rows where factor value is finite:
```python
valid = np.isfinite(y_t)
X_t = X_t[valid]
y_t = y_t[valid]
if len(y_t) < X_t.shape[1] + 2:
    continue
```

---

## MEDIUM 6: `compute_all()` errors hidden at DEBUG log level

| Field | Value |
|-------|-------|
| **File** | [base.py:75-77](src/alphaforge/factors/base.py#L75-L77) |
| **Module** | `FactorRegistry.compute_all` |

**Issue**: Factor computation failures are logged at `logger.debug()` level, invisible to users at the default INFO level. When a factor silently disappears from the output, users have no way to discover why.

Additionally, `base.py` uses `logging.getLogger()` (standard library) while `loader.py` uses `get_logger()` (structlog via `alphaforge.utils.logger`). These are incompatible logging systems — structlog bypasses standard Python log hierarchy.

**Failure scenario**: User runs `FactorRegistry.compute_all(data)` and gets 28 factors instead of 29. The missing factor (e.g., a new proprietary factor) had a TypeError. Without `DEBUG` enabled (and most users won't), the error is invisible.

**Fix**: Log at WARNING level for compute failures (the docstring says "errors are logged"), and unify logging across the factors module.

---

## MEDIUM 7: `inf` from zero-denominator in `pct_change`

| Field | Value |
|-------|-------|
| **File** | [growth.py:22](src/alphaforge/factors/fundamental/growth.py#L22) |
| **Functions** | `_yoy_growth` |

**Issue**: When the year-ago value is exactly 0, `pct_change(periods=4)` produces `float('inf')`. Revenue, net profit, and EPS can be zero (especially for early-stage or distressed companies on the STAR board). Infinite values flow downstream to z-scoring, decile ranking, and regression — all of which produce garbage or crash.

**Failure scenario**: A biotech startup on the STAR market reports zero revenue in Q1 2023 and ¥50M in Q1 2024. `REVENUE_GROWTH_YOY` outputs `inf`. The factor processing pipeline's Standardize processor hits `inf` in its z-score computation and produces NaN for all stocks that day.

**Fix**: Clip or replace inf after `pct_change`:
```python
result = sorted_g[col].pct_change(periods=4).replace([np.inf, -np.inf], np.nan)
```

---

## MEDIUM 8: PS_TTM inconsistent `requires` field

| Field | Value |
|-------|-------|
| **File** | [valuation.py:38-39](src/alphaforge/factors/fundamental/valuation.py#L38-L39) |
| **Factor** | `PS_TTM` |

**Issue**: `PE_TTM` has `requires=["close", "pe_ttm"]` and `PB` has `requires=["close", "pb"]`, but `PS_TTM` has `requires=["ps_ttm"]` only — **missing** `"close"`. Price-to-Sales ratio is price / sales_per_share; `ps_ttm` is typically pre-computed as `close / sales_per_share`, so it should require `close` for consistency, just like PE and PB.

**Failure scenario**: A user who loads data without `ps_ttm` expects the factor to be silently skipped per `compute_all`'s contract, which happens. But if they build a custom pipeline that assumes all valuation factors have the same structure, PS_TTM's different `requires` creates a special case.

**Fix**: Add `"close"` to PS_TTM's `requires`.

---

## LOW 9: `ruff` lint issues (E402, N806, I001, E501)

| File | Issue | Detail |
|------|-------|--------|
| [turnover.py:33](src/alphaforge/factors/alternative/turnover.py#L33) | E402 | Import at bottom of file |
| [evaluator.py:200-206](src/alphaforge/factors/evaluator.py#L200-L206) | N806 | `X`, `X_with_const` lowercase |
| [processor.py:129-141](src/alphaforge/factors/processor.py#L129-L141) | N806 | `X`, `X_t`, `X_t_with_const` lowercase |
| [processor.py:217](src/alphaforge/factors/processor.py#L217) | N806 | `TYPE_MAP` lowercase |
| [trend.py:82,113](src/alphaforge/factors/technical/trend.py#L82) | E501 | Lines > 100 chars |
| 6x `__init__.py` files | I001 | Import ordering |

The N806 violations (uppercase local variable names like `X`, `X_t`, `TYPE_MAP`) follow a conventional pattern in quantitative code (`X` = design matrix), but the project's ruff config enforces PEP 8 naming. The E402 in `turnover.py:33` is the one that could break under auto-fix: `from alphaforge.factors.base import FactorRegistry` appears after the `@register_factor` decorator execution, and auto-sorting could reorder it above that point.

**Recommendation**: Run `ruff check --fix --unsafe-fixes src/alphaforge/factors/` to auto-fix I001 and E501, then fix E402 in `turnover.py` by moving the import up.

---

## Summary

| Severity | Count | Key Impact |
|----------|-------|------------|
| 🔴 CRITICAL | 3 | Wrong factor values (sign inversion), broken NaN recovery, broken cache invalidation |
| 🟠 HIGH | 2 | NaN corruption of entire cross-section, NaN IC series |
| 🟡 MEDIUM | 3 | Silent error hiding, inf propagation, inconsistent API |
| ⚪ LOW | 1 | Lint violations |

**Criticality assessment**: CRITICAL-1 (sign inversion) is the most dangerous — it silently produces wrong-signed factor values with no NaN or error marker, directly corrupting any strategy that uses NP_GROWTH_YOY or EPS_GROWTH_YOY. This finding alone should gate merging.
