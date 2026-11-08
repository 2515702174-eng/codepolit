# CodePilot 网页审查基准测试（首版 v1）

固定、可控、可重复的 **20 个本地网页场景**，用于量化 CodePilot 布局审查引擎的：

1. 检测准确性（TP / FP / FN / Precision / Recall / F1）；
2. 合法布局的误报情况；
3. 动态页面采样稳定性；
4. 检测边界与不确定性表达；
5. 总扫描耗时与可取得的阶段耗时。

所有测试资源由本机 `127.0.0.1` 上的夹具服务提供：不需要域名、服务器或公网，也不依赖 CDN、第三方字体或远程图片。

---

## 1. 目录结构

```
benchmark/
├── cases/
│   ├── cases.json              版本化标注 manifest（manifestVersion 1.0.0）
│   ├── pages/*.html            20 个场景页面，文件名 = 稳定 case_id
│   └── assets/                 本地 PNG 图片 + DejaVu Sans 字体（含 LICENSE_DEJAVU.txt）
├── server.py                   本地夹具服务：仅 127.0.0.1、固定资源延迟、请求日志
├── validate.py                 独立夹具有效性断言（不 import backend.rules / scanner）
├── scoring.py                  一对一匹配、指标计算、稳定性/性能统计、Markdown 报告
├── run_benchmark.py            执行入口：run_id、隔离、清理、归档、退出码
├── results/<run_id>/           永久归档（本脚本永不删除）
└── tmp/<run_id>/               本轮临时数据（下一轮开始前由本脚本清理）
```

## 2. 环境要求

- Python 3.13（`fastapi` / `uvicorn` / `playwright` / `httpx` / `pytest`，见 `requirements.txt`）；
- 浏览器：Playwright 自带 Chromium，或本机 Chrome（`backend/scanner.py` 会自动回退到 `channel='chrome'`）；
- **必须在非受限的普通终端中运行**：Playwright 需要通过命名管道驱动浏览器，执行脚本还要删除本轮临时目录，受限沙箱下会以 `WinError 5` 失败。

本项目实测环境：Python 3.13.16 (conda env `Codepilot`)、Chrome 156（`channel=chrome`）。

## 3. 常用命令

```powershell
# ① 只做样例有效性检查（不提交扫描，最快确认夹具前提是否成立）
python benchmark\run_benchmark.py --validate-only

# ② 快速回归（默认重复 3 次，推荐日常使用）
python benchmark\run_benchmark.py --repeat 3

# ③ 正式评估（重复 10 次）
python benchmark\run_benchmark.py --repeat 10 --label formal-2026-11

# ④ 只跑若干案例 / 单个视口（排查用）
python benchmark\run_benchmark.py --cases 01-overflow-fixed-width,19-boundary-never-stable --repeat 1
python benchmark\run_benchmark.py --viewports mobile-390 --repeat 1

# ⑤ 保留上一轮临时目录（默认会在下一轮开始时清理前一轮）
python benchmark\run_benchmark.py --no-cleanup

# ⑥ 用已归档的 results.json 重新生成 summary / report / 复核清单（不启动浏览器）
python benchmark\run_benchmark.py --rescore benchmark\results\<run_id>

# ⑦ 基准自身的单元测试（评分口径、清理安全、manifest 自洽，无需浏览器）
python -m pytest benchmark\tests -q
```

其他参数：`--strategy current`（首版只有当前策略）、`--case-timeout 150`、`--validation-timeout 30`、`--results`、`--tmp`、`--manifest`、`--label`，以及退出码策略 `--fail-on {mismatch,fixture,silent}`（默认 `mismatch`）。

每轮都会生成唯一 `run_id`（UTC 时间戳 + 随机后缀），结果写入 `benchmark/results/<run_id>/`。

## 4. 隔离与清理边界

**本轮创建、下轮清理（仅测试临时区）**

- `benchmark/tmp/<run_id>/data`：全新扫描数据库（`scans.sqlite3`），每轮从零创建；
- `benchmark/tmp/<run_id>/browser-state`、`scan-output`：临时浏览器与扫描产物的落点；
- `benchmark/tmp/<run_id>/fixture-requests.jsonl`：夹具服务的请求日志（用于资源延迟取证）。

清理规则（Windows 原生安全要求）：

1. 只处理 `benchmark/tmp` 的**直接子目录**；
2. 目录链接（symlink 或 junction）**拒绝删除**，不会跟随；
3. 只有带本轮标记文件 `.benchmark-tmp` 的目录才会被删除——不会用通配符匹配用户目录；
4. 删除前用 `resolve()` 校验绝对路径仍在 `benchmark/tmp` 之下，越界即跳过；
5. 跳过的目标会写入 `events.jsonl` 的 `cleanup_tmp` 事件，可审计。

**永不删除**

- `benchmark/results/**`（历史日志、汇总、报告、截图等证据）；
- 正常应用的 `data/` 目录与任何用户数据；
- Playwright 浏览器安装文件（`%LOCALAPPDATA%\ms-playwright` 等）。

**隔离范围（不要过度宣称）**

- 每轮：全新 SQLite 数据库 + 全新应用进程 + 全新 Playwright 浏览器实例；
- 每次扫描：产品代码为每个视口新建 **全新 browser context**（无共享 cookie / localStorage / 缓存）；
- 夹具校验：每个案例×视口使用 **独立 context**，与扫描互不共享状态；
- 夹具服务对所有响应发送 `Cache-Control: no-store`，避免跨轮缓存影响；
- **不宣称**清除了操作系统级缓存（DNS 缓存、系统字体缓存、GPU 缓存等均未处理）；本基准也不使用持久化浏览器 profile。

## 5. 标注格式（`cases/cases.json`）

每个案例包含 `case_id / title / description / category / mechanism / file`，并按视口分别标注：

| 字段 | 含义 |
| --- | --- |
| `loadCondition` | 评测时的加载/交互条件（是否等待 `data-fixture-ready`、是否需要滚动触发、额外等待） |
| `fixtureChecks` | **独立**样例有效性断言：视口尺寸、目标元素存在、延迟组件已挂载、资源确实延迟返回、预设溢出/裁切确实发生 |
| `expectedFindings` | 预期缺陷：`ruleIds`（可多选任一）、`target`、`allowedReliability`、`rationale` |
| `forbiddenFindings` | 明确不允许出现的判断（可带 `reliability` 过滤，`ruleIds: ["*"]` 表示通配） |
| `allowedClues` | 允许出现但**不计为确认缺陷**的疑似线索及其理由 |
| `expectedCoverage` | 预期覆盖：`stable`/`truncated`/`minSamples`/`maxScrollYAtLeast`/`unknownRulesMin`/`elementsEquals`/`warningsMatch`/`warningsAbsent` |

`target` 三种类型：

- `document`：页面级发现（`selector=html`、`rootCause=document-overflow`），**不与任何元素选择器匹配**；
- `selector`：元素级发现，比较 `finding.selector`（全部目标元素都带稳定 `id` 或 `data-testid`）；
- `any`：只用于 `forbiddenFindings` / `allowedClues` 的通配。

几何容差统一为 **2px**，理由写在 manifest 的 `geometryTolerance.rationale`：与 `backend/rules.py` 的规则容差一致，`getBoundingClientRect` / `scrollWidth` 的亚像素取整抖动在 1–2px 之间。

缺陷数量不单独维护：`summary.json` 里的 `expectationTotal` 由标注自动计算。

## 6. 评分口径（`scoring.py`）

**匹配**：逐缺陷一对一匹配，键为 `ruleId + target + 视口 + reliability`。

- 跨视口合并后的发现优先读 `affectedViewports`（缺失时回退 `viewport.id`）；`evidence.perViewport` 作为该视口的附加证据保存。**不因合并把某视口判成漏检，也不会把别的视口的发现算到本视口头上（也就不会产生跨视口假 FP）。**
- 同一预期缺陷被多条规则命中（例如按钮文字被裁切同时命中 `content-clipped` 与 `text-clipping`）时：命中一次算 TP，其余计入 `duplicate`，并优先采用**可靠性最高**的那一条结论。
- **等级错误**：定位正确但 `reliability` 不在允许范围 → 记为 `level_error`，在严格统计里计入 FN，**不再重复计为 FP**（避免双重惩罚；`levelErrors` 单独报告）。

**指标**

1. 严格（仅 `confirmed` 计 TP）：Precision / Recall / F1；
2. 线索层面（`confirmed + suspected` 都算检出）：Precision / Recall / F1；
3. 合法案例确定缺陷误报率（`legit` **与 `valid`** 两个类别的 confirmed 误报 / 合法样本数）；
4. 边界表达通过率（`boundary` 类别的 `expectedCoverage` 断言全部通过的样本占比）；
5. `unknown` 占比及原因（未稳定 / 截断 / 资源失败 / **覆盖不足 / 内部滚动态**）；
6. `duplicate` 计数、`invalid_fixture` 计数、扫描失败与超时计数；
7. `forbidden_findings` 违规数。

**分母为 0 一律显示 `N/A`**，不伪造成 100%。`unknown` 不算正确检出：存在必须检出的缺陷时记为未检出，并单独标注证据不足原因。

**覆盖记录的分母约定（第一阶段优化后新增）**

- `coverage[].sampled=false` 是**跳过的滚动尝试**（该位置已采过 / 滚动失败），不包含独立的规则评估：它不计入 `unknownRules` 分母，单独记为 `unknownRules.skippedCoverageEntries`；
- **结论拆两层**（2026-11-02 收敛）：
  - *已采样范围内的规则结论*：`coverageExpression.judgedInSampledScope`。稳定的文档级规则（`page-horizontal-overflow`、`reduced-motion`，即 `WHOLE_DOCUMENT_RULES`）在部分区域未检查时**仍按已判定处理**，不再降为 unknown；
  - *整页覆盖状态*：`coverageExpression.partialCoverage` / `uncheckedScopes`，报告写"部分区域未检查"，既不当成正常，也不读成"发现问题"；
  - 媒体、资源、文本、裁切、盒模型、表格、遮挡、越界等**元素级否定结论**仍可能藏在未检查区域里，保持 `unknownInSampledScope`，**不做整类豁免**。
- `unknownRules.reasons` 按**覆盖记录**统计，一条记录可同时命中多个原因（例如同时 `internal-scope` 与 `insufficient-coverage`），因此**不等于 unknown 规则条数**；
- 含内部滚动容器的**合法**页面也会出现较多"无法判断"，这是覆盖表达而不是缺陷数量；跨版本比较前必须先确认口径（早期归档没有这两类样本）。

`invalid_fixture` 的处理：该样本**不参与** TP/FP/FN，单独计数，并让 `summary.run.complete=false`（整轮结果标记为不完整），同时保留校验日志与证据。

## 7. 稳定性与性能口径

- 重复实验按「案例 × 视口 × 策略」分组，输出：预期结果通过率、无 FP 比率、未稳定率、问题集合 Jaccard 均值；
- 问题集合用规范化 `ruleId@目标` 表示（页面级为 `ruleId@document`）；两次均为空集时 Jaccard 记为 1，但**必须与准确性指标一起解读**；
- 性能输出中位数与 P95，采用 **nearest-rank**（排序后取第 `ceil(p*n)` 个样本），并标注样本数；缺失阶段记为 `unavailable` 并从统计中排除，**绝不填 0**；
- 阶段耗时来自 `backend/scanner.py` 的最小化插桩（`scan.timings`）：排队（createdAt→startedAt）、扫描总耗时、每个视口的 context/页面/导航/稳定等待，以及每次采样的 DOM 采样 / 截图 / 规则计算 / 采样合计、持久化累计。插桩只记录时间，不改变检测语义。

首版只评估当前策略，`strategy` 字段贯穿 manifest / 记录 / 汇总，便于后续并列固定等待基线。

## 8. 每轮产物

`benchmark/results/<run_id>/`：

| 文件 | 内容 |
| --- | --- |
| `events.jsonl` | 追加式事件流：时间戳、run_id、case_id、视口、重复序号、阶段、耗时、状态、异常（**不含密码/会话令牌**） |
| `results.json` | 每条记录的预期、实际命中、匹配结果、FP/线索/重复、覆盖断言与耗时 |
| `summary.json` | 分类与总体指标、逐重复指标、稳定性分组、性能统计 |
| `report.md` | 可阅读报告（准确性、线索、误报、边界、完整性、性能、稳定性、逐案例） |
| `review-checklist.md` | 首次人工复核清单：已自动验证的事实 + 待人工确认的设计意图 |
| `failures.json` | 失败/invalid_fixture 案例清单（若有） |
| `validation.json` | `--validate-only` 模式的样例有效性结果 |
| `evidence/<case_id>/r<repeat>/` | 该轮的截图（每个采样位置）、`report.json`（含 findings）、`validation-<viewport>.png` |

## 9. 退出码

| 码 | 含义 |
| --- | --- |
| 0 | 全部预期命中、无 FP、无违规、无 invalid_fixture、无扫描失败 |
| 1 | 检测结果与标注不一致（FN / FP / forbidden 违规） |
| 2 | 存在 `invalid_fixture`（夹具前提不成立，结果不完整） |
| 3 | 存在扫描失败或超时 |
| 4 | 环境不可用（浏览器/服务无法启动、参数错误） |
| 130 | 被中断（已保存已有结果并释放资源） |

## 10. 已知能力边界（首版如实记录）

- 采样上限：最多 **3000** 个元素（tiered 深采样边界不变）、根页面最多 **3** 个滚动位置 + 每个内部容器最多 6 个追加位置（受 6000ms 软预算约束），不分析 iframe、Shadow DOM，不登录、不点击；
- **内部滚动位置按"范围 / 容器截面比"规划**（2026-11-02）：ratio < 0.15 只补远端、0.15–1.0 复用起点只补远端、≥1.0 才加中点；容器被发现时已滚离起点才补起点；双轴按较大 ratio 分类；懒加载使范围增长 ≥25% 时只追加一次中点。20px 级小容器因此从 3 次采样降到 1 次；
- 遮挡、裁切、响应式为**启发式线索**，最高可靠性多为 `suspected`（严格口径下这些命中不计入 TP）；
- 覆盖不足的表达会扩散：`coverageStatus=insufficient` 或内部滚动态样本会让未命中规则变成 `unknown`，含内部滚动容器的合法页面因此也会出现较多"无法判断"；
- 移动端存在横向溢出的页面上 `window.scrollTo` 可能无法生效（会记录"无法滚动到 …"警告），滚动覆盖完整性可能被高估；
- 移动端仿真下，元素向右的**临时**溢出会让 Chrome 永久放宽布局视口（autosize），因此 `17-dynamic-entry-animation` 改用向左滑入，保证"动画期间暂时越界、结束后布局正常"的设定成立；
- 项目内本地字体为 DejaVu Sans（无 CJK 字形），`16-dynamic-font-reflow` 因此使用拉丁文本测量重排；
- 元素密集页面的 DOM 采样成本仍然明显（`22-dense` 单次 1.3–1.5 s；对照优化前的 `20` 曾达 4.5–5.6 s）；
- 同一根因可能被多条规则重复报告（裁切类 3 条），基准用 `allowed_clues` / `duplicate` 显式表达；
- 严重度（severity）只记录、不参与命中判定。

> 2026-11-02 已修复：`page-horizontal-overflow` 改用 `clientWidth` 作为有效视口、不再用 `innerWidth` 差值猜滚动条，移动端 20px 级页面级溢出（`02`、`21a`）现在能 confirmed 命中。

## 11. 首次运行结果

正式运行：`20261102T071250Z-e14d23`（`--repeat 3`，约 13 分钟，120 条记录）。

| 指标 | 结果 |
| --- | --- |
| 严格（仅 confirmed）：TP / FP / FN | 33 / 0 / 9 → P **100%**、R **78.6%**、F1 **0.880** |
| 线索层面（confirmed+suspected）：TP / FP / FN | 39 / 0 / 3 → P **100%**、R **92.9%**、F1 **0.963** |
| 合法案例确定缺陷误报率 | **0.0%**（36 个合法样本，0 误报） |
| 边界表达通过率 | **100%**（12/12） |
| unknown 占比 | **7.7%**（132/1716，全部来自 unstable / truncated） |
| duplicate | 6；`level_error` 0；`forbidden_findings` 违规 0 |
| 重复一致性（Jaccard） | 40 组全部 **1.0** |
| invalid_fixture / 扫描失败 / 超时 | 0 / 0 / 0 |
| 扫描墙钟 | 中位 **10.6 s**、P95 **15.5 s**（单案例两视口） |

唯一漏检：`02-overflow-content-box` 移动端的**页面级** 20px 横向溢出（正好落在 `_effective_width` 的 20px 滚动条启发式边界上），元素级证据仍被正确报为 `box-model-overflow`。

详细分析（失败项根因、标注修正记录、能力边界、复核指引、后续建议）见 **`benchmark/FIRST-RUN-ANALYSIS.md`**；
逐案例结果见 `benchmark/results/20261102T071250Z-e14d23/report.md`，供人工复核的清单见同目录 `review-checklist.md`。

> 第一阶段优化后的复跑结果见 **`benchmark/PHASE1-RETEST-RESULTS.md`**（新运行 `20261102T121647Z-c19911` 主清单 / `20261102T122004Z-ebdcb0` holdout）。本节的 78.6% 属于优化前那次运行的事实，保持原样不改写。

## 12. 第一阶段优化实现（待复跑）

2026-11-02 落地第 1–4 项，开发日志见 [phase1-optimization-log.md](../docs/phase1-optimization-log.md)。本轮未运行测试，上述首次运行数值仍是旧基线。

- 报告的 `findings` 是归并后的用户可见结果；`ruleFindings` 保留规则级口径，Benchmark 优先用它评分；`rawRuleHits` 保留未去重的采样命中，完整报告继续归档到新运行目录。
- `coverage` 中 `sampled=false` 是跳过的滚动尝试，不是新快照；它仍记录请求位置、实际位置和覆盖不足原因。内部滚动隐藏区域本轮没有补采。
- `scanStages` 按 scanId 去重记录启动、关闭、执行及汇总计时；`executionBreakdown` 用于解释互不重叠的阶段，嵌套阶段不能重复求和。
- `status=open` 继续表示处理工作流，`evidenceStatus`/`reliability` 表示证据等级。各关联命中与不同视口的证据等级保持独立。
- 原始 20 个案例及标注不变；新增回归规格位于 `tests/test_phase1_optimizations.py`、`tests/test_phase1_browser.py` 和 `benchmark/tests/test_scoring.py`，等待统一执行。根因级准确率需要独立根因标注，当前不生成该指标。

后续第5–8项已补独立根因标注（待人工复核）、旁路新增案例与分组计时；实现和复跑入口见 [phase1-retest-guide.md](../docs/phase1-retest-guide.md)。尚未执行回归，上述数值仍为旧基线。

## 13. 第一阶段复跑（2026-11-02）

已按 [phase1-retest-guide.md](../docs/phase1-retest-guide.md) 执行快速通道与正式链路，完整数据见 **`PHASE1-RETEST-RESULTS.md`**：

| | 主清单（正式，3 次重复） | holdout（3 次重复） |
| --- | --- | --- |
| run_id | `20261102T140705Z-84ae8a` | `20261102T141635Z-dc8677` |
| 记录 | 26 案例 × 2 视口 × 3 = 156 | 6 × 2 × 3 = 36 |
| 严格 P / R / F1 | **100% / 88.9% / 0.941** | 100% / 50% / 0.667（`h05` 按设计 suspected） |
| 线索层面 P / R / F1 | **100% / 100% / 1.000** | 100% / 100% / 1.000 |
| 合法样本误报 | **0 / 60** | 0 / 24 |
| 边界表达 | 12/12 | — |
| 已采样范围内 unknown | **21.7%**（文档级改判 84 条） | 53.0% |
| 任务耗时 P50 / P95 | **4886 / 8583 ms**（扫描）；对比组 P50 3826 ms | 3692 / 10127 ms |

- 与基线共同案例×视口组对比（`comparison.md`）：严格召回 **0.7857 → 0.8571**、F1 **0.880 → 0.9231**、任务耗时 P50 **10379 → 3826 ms**。
- 已修复的已知漏检：`02` 移动端 20px 页面级溢出、新增 `21a-overflow-20px` 两视口均 confirmed 命中。
- 内部滚动位置改为按比例规划后：20px 容器 3→1 次采样、`internalScrollMs` 中位 **2401 → 1582 ms**（`21b` 局部 −65%）。
- duplicate 保留两层口径：规则级 6（2/重复）、根因级 3（1/重复，`02` 页面溢出与盒模型保守分开）。
- 对照组（当前代码关闭三项性能优化：`isolated/full/legacy`，`20261102T141847Z-fe24c6`）与优化后**准确率、unknown、边界表达完全一致**，扫描墙钟 P50 11750 → 4886 ms（−58%）；dense 页 `full` → `tiered` 快照 4244 → 1556 ms（结论相同）。
