# AlphaForge 质量保障流程

## 角色分工

项目引入三个独立 AI 角色，职责严格分离：

```
[需求] → [开发工程师] → [代码审查官] → [测试工程师] → [合并准入]
              ▲                  ▲               ▲
              │                  │               │
         负责实现代码       审查代码正确性     验证功能可靠性
                         关注：可读性/性能   关注：边界/异常
                         架构/一致性        数据完整性/回归
```

### 角色定义

| 角色 | 代号 | 职责 | 禁止行为 |
|------|------|------|---------|
| **开发工程师** | Dev | 实现功能、写单元测试 | 不得审查自己的代码 |
| **代码审查官** | Reviewer | 审查代码正确性、可维护性、性能 | 不得修改代码（只提意见） |
| **测试工程师** | Tester | 设计场景测试、边界测试、冒烟测试 | 不得看实现代码（只读接口/Spec） |

---

## 工作流程

### 日常开发循环

```
Dev 提交代码
    │
    ▼
Reviewer 审查
    │
    ├── 通过 ──→ Tester 编写独立测试
    │                   │
    │                   ├── 通过 ──→ 合并
    │                   │
    │                   └── 失败 ──→ 返回 Dev 修复
    │
    └── 不通过 ──→ 返回 Dev 修复
```

### 实际操作

```bash
# Step 1: Dev 实现功能
# (正常开发)

# Step 2: 触发 Code Review
/claude-code-review --scope current-changes

# Step 3: 运行独立测试套件
python -m pytest tests/ -v --strict-markers

# Step 4: 合并前检查清单
# 见下方合并检查清单
```

---

## 代码审查清单 (Reviewer)

### 数据层审查重点

- [ ] `DataSource` 接口方法签名是否与 `base.py` 一致
- [ ] 新数据源是否通过 `normalize_daily()` 归一化输出
- [ ] 是否有硬编码的列名/格式假设
- [ ] 错误处理是否完备（网络超时、API 限流、空数据）
- [ ] 日志是否记录了关键操作和异常
- [ ] 是否更新了 Manifest（增量更新场景）
- [ ] 前视偏差：财务数据是否按 `ann_date` 对齐
- [ ] 退市股票是否保留（存续偏差防御）

### 因子/策略审查重点

- [ ] 因子计算是否避免前视（没有用到未来信息）
- [ ] `compute()` 是否接受 `pd.DataFrame` 返回 `pd.Series`
- [ ] 参数是否有合理默认值
- [ ] 是否注册了 `@register_factor`
- [ ] 策略 `generate_signals()` 是否只依赖入参 `data`

### 通用审查重点

- [ ] 新增依赖是否添加到 `pyproject.toml`
- [ ] 公共函数是否有 numpy-style docstring
- [ ] 类型注解是否完整
- [ ] ruff lint 无新增错误
- [ ] 测试覆盖新增代码路径
- [ ] 无循环依赖
- [ ] 无安全隐患（eval/exec/硬编码密钥）

---

## 独立测试策略 (Tester)

### 测试分层

```
E2E 测试 (Phase 5+)
    │ 全流程：下载→因子→回测→展示
    ▼
集成测试 (Phase 3+)
    │ 跨模块：数据+因子 / 因子+回测
    ▼
接口测试                    ← Tester 主要负责这一层
    │ 只依赖公开接口，不依赖实现
    │ 每新增一个接口方法配套一套测试
    ▼
单元测试                    ← Dev + Tester
    函数级、mock 外部依赖
```

### Tester 工作原则

1. **只看接口签名，不看实现代码**
   - 测试基于 `DataSource` 抽象（而非 `AKShareAdapter`）
   - 测试基于 `FactorBase.compute()` 契约（而非具体因子）

2. **覆盖三类场景**
   - Happy path（正例）
   - Edge cases（边界：空数据、单行、极值）
   - Failure modes（异常：网络中断、数据损坏、空响应）

3. **每接口至少 3 个测试**
   - 1 个正常输入验证
   - 1 个边界条件
   - 1 个错误处理

4. **测试数据隔离**
   - Mock / fixture 使用固定数据集
   - 不依赖外部 API（测试可离线运行）
   - 每个测试独立清理临时文件

---

## 合并准入条件

所有合并到 `main` 的分支必须满足：

```
□ ruff lint 零错误
□ mypy 类型检查通过
□ pytest 100% 通过
□ 新增代码有对应测试
□ Review 确认无架构问题
□ Tester 确认接口测试通过
```

---

## CI 自动化配置

### 本地 pre-commit（最简检查）

```bash
# 配置已就绪
pre-commit install

# 每次 commit 自动运行：
#   ruff → mypy → trailing-whitespace → end-of-file-fixer
```

### GitHub Actions（推荐后期配置）

```yaml
# .github/workflows/quality.yml
name: Quality
on: [push, pull_request]
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install ruff mypy
      - run: ruff check src/
      - run: mypy src/
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install -e ".[dev]"
      - run: pytest tests/ -v --cov=src/
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install ruff
      - run: ruff check src/ --select=E9,F
```
