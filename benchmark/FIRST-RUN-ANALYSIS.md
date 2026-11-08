# 首版基准测试 · 首次实际运行结果与分析

> 本文档记录 CodePilot 网页审查基准测试（`manifestVersion 1.0.0`，策略 `current`）的**首次实际运行**，
> 包括失败项、标注歧义、能力边界，以及首次人工复核清单的指引。
> 文中所有数字都来自归档在 `benchmark/results/<run_id>/` 的真实运行，没有手工调整。

## 0. 运行档案

| 项目 | 内容 |
| --- | --- |
| 正式运行 | `20261102T071250Z-e14d23`（`--repeat 3 --label formal-initial-v2`） |
| 命令 | `python benchmark\run_benchmark.py --repeat 3` |
| 归档目录 | `benchmark/results/20261102T071250Z-e14d23/` |
| 时间 | 2026-11-02 07:12:50Z → 07:25:57Z（约 13 分 7 秒，含 120 次夹具校验 + 60 次扫描） |
| 案例 / 视口 | 20 个案例 × `desktop-1440` + `mobile-390` × 3 次重复 = **120 条记录** |
| 环境 | Python 3.13.16（conda `Codepilot`）、Chrome 156（`channel=chrome`，Playwright 自带 Chromium 未安装）、Windows |
| 服务 | 应用 `http://127.0.0.1:<随机端口>`、夹具 `http://127.0.0.1:<随机端口>`（回环显式放行，产品默认安全策略未改动） |
| 退出码 | `1`（存在 1 项未命中预期 → 按约定表示“检测结果与标注不一致”） |
| 提前的两次探索运行 | `20261102T065039Z-1ffc06`（首次全量，暴露 1 处标注过度约束，见 §5）、`20261102T070550Z-1a6e6c`（边界案例复验 8/8） |

样例有效性（两侧都为 40/40）：

- 独立 `--validate-only` 校验：**40/40 通过**（20 案例 × 2 视口；此前一轮 39/40 暴露并修正了 `16-dynamic-font-reflow` 的测量文本问题，修正后单案例复查 2/2）；
- 正式运行内嵌的扫描前校验：**120/120 记录夹具有效（invalid_fixture = 0）**，且每个案例×视口的“前提结论”在 3 次重复间完全一致（`review-checklist.md` 的“前提结论一致”列全为“是”）。

## 1. 准确性指标（严格：仅 confirmed 计入 TP）

| 指标 | 数值 |
| --- | --- |
| 预期缺陷总数（按标注自动计算） | 42（每个重复 14 项） |
| TP / FP / FN | **33 / 0 / 9** |
| Precision | **100.0%** |
| Recall | **78.6%** |
| F1 | **0.880** |
| suspected 命中（不计入严格 TP） | 6（`06-occlusion-full-cover` 两个视口 × 3 次，occlusion 规则最高只能 suspected） |
| 等级错误 `level_error` | 0 |
| 重复告警 `duplicate` | 6（`04-clipping-button-text` 两个视口 × 3 次，每条 = 1） |

逐重复结果完全一致（稳定性）：

| 重复 | 严格 TP/FP/FN | 线索 TP/FP/FN | duplicate | 边界通过率 |
| --- | --- | --- | --- | --- |
| 1 | 11 / 0 / 3 | 13 / 0 / 1 | 2 | 100% |
| 2 | 11 / 0 / 3 | 13 / 0 / 1 | 2 | 100% |
| 3 | 11 / 0 / 3 | 13 / 0 / 1 | 2 | 100% |

命中分布（11 项 confirmed 命中 / 每重复）：

| 案例 | 视口 | 命中规则 | 可靠性 |
| --- | --- | --- | --- |
| 01-overflow-fixed-width | mobile-390 | page-horizontal-overflow（文档级） | confirmed |
| 02-overflow-content-box | desktop-1440 / mobile-390 | box-model-overflow `#case02-field` ×2 | confirmed |
| 03-overflow-nowrap | mobile-390 | page-horizontal-overflow（文档级） | confirmed |
| 04-clipping-button-text | desktop-1440 / mobile-390 | text-clipping `#case04-button` ×2 | confirmed |
| 05-clipping-multiline | desktop-1440 / mobile-390 | text-clipping `#case05-summary` ×2 | confirmed |
| 06-occlusion-full-cover | desktop-1440 / mobile-390 | occlusion `#case06-action` ×2 | suspected |
| 14-dynamic-mount-overflow | mobile-390 | page-horizontal-overflow（文档级） | confirmed |
| 18-dynamic-lazy-growth | desktop-1440 / mobile-390 | text-clipping `#case18-late-summary` ×2 | confirmed |

`page-horizontal-overflow` 的跨视口合并被正确读取：`affectedViewports` / `evidence.perViewport` 同时记录，移动端命中不会因为桌面端同样存在合并项而被判成漏检，也不会反过来把移动端的发现算成桌面端误报。

## 2. 线索层面（confirmed + suspected 都算检出）

| 指标 | 数值 |
| --- | --- |
| TP / FP / FN | **39 / 0 / 3** |
| Precision | **100.0%** |
| Recall | **92.9%** |
| F1 | **0.963** |
| 被允许的疑似线索（不计缺陷） | 30 次（`04`/`05`/`18` 的 `scroll-container-clipping` 重叠命中，`12-valid-modal-overlay` 的 2 条 `occlusion` 线索） |

## 3. 合法布局误报

| 指标 | 数值 |
| --- | --- |
| 合法样本（6 个合法案例 × 2 视口 × 3 次） | 36 |
| 出现任意发现的样本 | **0** |
| 出现确定缺陷的样本 | **0** |
| 确定缺陷误报率 | **0.0%** |
| 任意发现误报率 | **0.0%** |

即：合法滚动表格、轮播裁切、关闭抽屉、省略号/line-clamp、正常模态框、健康响应式页面在两个视口、三次重复下都没有产出误报；模态框只产出被显式允许的 `occlusion` 疑似线索。

## 4. 边界表达与不确定性

| 指标 | 数值 |
| --- | --- |
| 边界样本（`19`/`20` × 2 视口 × 3 次） | 12 |
| 边界表达通过率 | **100%（12/12）** |
| unknown 规则状态占比 | **7.7%**（132 / 1716 条规则状态） |
| unknown 原因分布 | `unstable` 6 条采样、`truncated` 6 条采样 |
| 因 unknown 未检出的预期缺陷 | 0（两个边界案例都不要求检出具体缺陷） |
| `forbidden_findings` 违规 | **0** |

`19-boundary-never-stable`：每个采样点 `readiness.stable=false`，出现“页面在等待预算内未稳定，结果需复核”与“规则 … 结果为无法判断”两类警告，全部规则状态转为 `unknown`，且没有任何 `confirmed` 结论（未被违规“确认”成缺陷）。
`20-boundary-dom-truncation`：`truncated=true`，采样节点数停在 2999（上限作用在被检视的 3000 个元素上，记录的是通过可见性过滤后保留的节点数，本页有 1 个 `script` 被跳过），未命中规则全部为 `unknown` 并给出“无法判断”警告 —— 覆盖不足被明确表达，而不是被判成“页面正常”。

## 5. 失败项：1 个真实漏检（已如实保留，未修改标注）

| 案例 | 视口 | 预期 | 实际 | 结论 |
| --- | --- | --- | --- | --- |
| `02-overflow-content-box` | `mobile-390` | `page-horizontal-overflow`（文档级，confirmed） | 未报告 | **FN** |

根因（有测量证据）：

- 独立夹具校验测得移动端 `docWidth=410`、`clientWidth=390`、`innerWidth=410`，真实横向溢出 **20px**；
- `backend/rules.py::_effective_width` 的口径是“`innerWidth - clientWidth <= 20` 时视为桌面滚动条、取较大值”。本案例正好落在 `20 <= 20` 的边界上，有效视口被算成 410，于是 `410 > 410 + 2` 不成立 → 页面级溢出被抑制；
- 同一根因的**元素级**证据仍被正确报告为 `box-model-overflow`（confirmed），所以这条 FN 属于“页面级结论”而非“完全漏检”。

标注为什么保持原样：20px 横向滚动对手机用户是真实可感知的问题，标注描述的是**机制**（content-box + 100% 宽度造成真实溢出），不是检测器的当前输出。因此这里记录为能力边界，而非改标注让其变绿。若要消解该项，正确方向是修正 `_effective_width` 的边界判定（例如仅在桌面视口且差值 ≤ 20px 时采用该启发式，或把该启发式的结果显式降级为 `suspected` 并说明原因），这属于产品改动，不在本次基准建设范围内。

### 5.1 一次已记录的标注修正（不是降级）

首次全量运行 `20261102T065039Z-1ffc06` 中，边界通过率为 6/12，唯一的失败断言是 `20-boundary-dom-truncation` 的 `elementsEquals: 3000`（实际 2999，两个视口 × 3 次）。

- 该断言是我对实现细节的过度约束：采样上限作用在 `all.slice(0, 3000)` 的**检视序列**上，而 `coverage.elements` 记录的是通过可见性过滤后的**保留节点数**，两者天然相差被跳过元素（本页 1 个 `script`）的数量。
- 修正为 `elementsMin: 2990 / elementsMax: 3000`（“节点数已到上限”），并同时保留 `truncated=true`、`unknownRulesMin`、`warningsMatch` 三项核心断言；**没有**放宽任何 `expectedFindings` / `forbiddenFindings` / `allowedClues`，也没有为了让指标变好而调整 `02` 的 FN。
- 修正后复验：`20261102T070550Z-1a6e6c` 边界 8/8；正式运行 `20261102T071250Z-e14d23` 边界 12/12。

## 6. 稳定性

| 指标 | 结果 |
| --- | --- |
| 分组数（案例 × 视口 × 策略） | 40 |
| 预期通过率 | 39/40 组为 100%；`02/mobile-390` 为 0%（即上述 FN） |
| 问题集合 Jaccard（重复间比较） | 所有 40 组均值 **1.0**（3 次重复的问题集合完全一致，含“两次均为空集记为 1”的情形） |
| 未稳定率 | 仅 `19-boundary-never-stable` 两个视口为 100%，其余 38 组为 0% |
| 扫描失败 / 超时 | 0 / 0 |

重复比较方式：同一案例×视口的三次重复，把每次的发现规范化成 `ruleId@目标`（页面级为 `ruleId@document`）集合，两两计算 Jaccard 后取均值；两轮均为空集时按 1 计，但准确性指标同时展示，避免“空一致性”被误读成稳定正确。

## 7. 性能（当前策略，120 次扫描记录）

| 阶段 | 样本 | 中位数 | P95 | 最小 | 最大 |
| --- | --- | --- | --- | --- | --- |
| 扫描墙钟（提交→终态，执行脚本观测） | 120 | 10614.6 ms | 15468.8 ms | 5923.1 ms | 19495.4 ms |
| 扫描任务总耗时（插桩 `timings.totalMs`） | 120 | 10379.0 ms | 15264.1 ms | 5701.8 ms | 19123.4 ms |
| 排队（createdAt→startedAt） | 120 | 9.1 ms | 13.5 ms | 6.3 ms | 15.8 ms |
| 浏览器 context 创建 | 120 | 21.5 ms | 36.0 ms | 12.1 ms | 67.4 ms |
| 页面创建 + 初始化脚本 | 120 | 317.6 ms | 537.4 ms | 262.9 ms | 723.0 ms |
| 导航（domcontentloaded） | 120 | 64.5 ms | 374.7 ms | 34.7 ms | 1656.1 ms |
| 稳定等待（首采样 6000/1500ms 预算） | 120 | 1576.6 ms | 1669.8 ms | 1522.2 ms | 6148.1 ms |
| 单次采样合计 | 156 | 287.2 ms | 833.1 ms | 195.3 ms | 5675.7 ms |
| DOM 采样（快照） | 156 | 157.1 ms | 227.0 ms | 7.7 ms | 5585.8 ms |
| 截图 | 156 | 101.7 ms | 150.4 ms | 46.2 ms | 201.2 ms |
| 规则计算 | 156 | 0.17 ms | 0.48 ms | 0.09 ms | 15.3 ms |
| 持久化累计 | 120 | 135.9 ms | 181.5 ms | 106.5 ms | 220.9 ms |

方法：中位数与 P95 采用 nearest-rank（排序后取第 `ceil(p·n)` 个样本），样本数已标注；缺失阶段记 `unavailable` 并排除，未填 0。

按案例看的中位总耗时（含 2 个视口）：

| 耗时区间 | 案例 | 说明 |
| --- | --- | --- |
| ~6 s | `15`、`16`、`17` | 单屏页面，稳定等待提前满足 |
| 9–11 s | 大部分静态案例 | 主要成本 = 每个视口 1.5s 稳定等待 + 每视口 1–3 次采样 |
| 12.9–15.2 s | `18`（懒加载多次采样）、`19`（永不稳定，6s+3s+3s 预算耗尽）、`03`（移动端 3 个采样点） | 稳定性预算与采样次数是主因 |
| 17.4 s | `20-dom-truncation` | DOM 采样单次最高 5586 ms、规则计算最高 15.3 ms —— 3000 元素页面的 `getComputedStyle` 成本占主导 |

未单独插桩的部分（因此“总耗时”大于各阶段之和）：浏览器进程启动、扫描收尾（合并/汇总/证据归档）、执行脚本侧的提交/轮询/取报告开销（墙钟 − 任务耗时中位约 236 ms）。

## 8. 能力边界（本次运行观察到的）

1. **移动端 20px 级横向溢出会被 `_effective_width` 的滚动条启发式吸收**（§5 的 FN），≤20px 的移动端页面级溢出当前无法确认。
2. **遮挡与裁切类结论最高只到 `suspected`**：`06` 的完整覆盖、`04`/`05`/`18` 的裁切在严格口径下都不算 confirmed，这也是严格 Recall 只有 78.6% 的直接原因之一（另 2 项 FN 为 `04`/`05` 的 suspected 命中、`06` 的 suspected 命中在严格口径下不计）。
3. **同一根因会被多条规则重复报告**：按钮文字被裁切同时命中 `content-clipped`、`text-clipping`、`scroll-container-clipping`；纵向裁切同时命中 `text-clipping` 与 `scroll-container-clipping`。基准用 `allowed_clues` + `duplicate` 显式表达，而不是把它当作 3 个独立缺陷。
4. **移动端存在横向溢出的页面上 `window.scrollTo` 未生效**：`01`/`02`/`03` 的移动端多次记录“无法滚动到 …（当前 0px）”，三个采样点实际都停在页面顶部。产品会给出警告，但不会把该采样降级为“证据不足”，滚动覆盖的完整性仍可能被高估。
5. **移动端仿真下向右的临时溢出会永久放宽布局视口（autosize）**：探针显示 600px 的入场位移会让 `innerWidth`/`documentWidth` 永久停在 962（`clientWidth` 仍为 390）。因此 `17-dynamic-entry-animation` 改为**向左**滑入，才能保持“动画期间暂时越界、结束后布局正常”的设定。这是一条需要写进标注理由的浏览器行为。
6. **采样上限与滚动上限**：最多 3000 元素、最多 3 个滚动位置；`20` 说明超出范围的真实缺陷不会被采样（本基准不要求检出，只要求表达覆盖不足）。
7. **项目内本地字体没有 CJK 字形**：`16-dynamic-font-reflow` 用拉丁文本测量重排（DejaVu 与回退字体的拉丁宽度差实测 10px），中文串在两种字体下宽度相同（都回退到系统中文字体），无法体现重排。
8. **页面级 vs 元素级口径**：`02` 在移动端同时有页面级与元素级证据，产品只给出元素级 `box-model-overflow`；`01`/`03`/`14` 则只给页面级。基准按机制分别标注，不用总数对错。
9. **严重度不参与判定**：所有命中只比较规则 ID、目标、视口与可靠性等级；`severity` 仅记录（例如 `04` 的内容裁切在 132px 按钮上被判为 `high`，与旧测试期望 `medium` 的断言漂移无关，见 §9）。

## 9. 与既有测试的关系（本次非目标，但如实记录）

- `tests/test_ui.py` 曾因 11 处中文字符被截断为非法 UTF-8 而**阻断整库收集**，已按前端真实文案修复（未削弱任何断言），现在 `pytest --collect-only` 收集 71 项；不带 `--run-browser` 时 **63 passed / 8 skipped**。
- `tests/test_browser.py` 有 **2 个既有断言漂移**（与本次改动无关，本次未修改）：
  - `test_clipped_button_is_reported_as_suspected_clue` 期望 `severity == 'medium'`，当前规则网关按 12px（移动端）/24px（桌面端）阈值给出 `high`；
  - `test_real_defects_and_screenshot_persistence` 期望发现类型集合为 `{layout-overflow, occlusion}`，而默认检查集已扩展到 8 项，`broken.html` 现在额外产出 `text-clipping`、`scroll-anomaly`。
  二者都无法通过本次“只修收集阻断、不削弱断言”的范围约束来修，留给规则/测试的负责人决定是改断言还是改规则。
- `backend/scanner.py` 的计时插桩是纯附加字段（`scan.timings`），单测与既有浏览器测试的失败项与插桩前一致。

## 10. 首次人工复核清单

- 清单文件：`benchmark/results/20261102T071250Z-e14d23/review-checklist.md`
- 结构：① 每个案例×视口一行，列出**脚本已自动验证**的前提（通过项数、3 次重复是否结论一致、关键实测值、是否 valid）；② 每个案例的**待人工确认**项（设计意图 + 每条 `allowed_clues` 的判断依据）；③ 复核状态勾选框。
- **人工复核尚未执行**，本清单只覆盖自动前提验证。建议的复核顺序（约 30 分钟）：
  1. 先看 6 个缺陷案例的截图（`evidence/<case_id>/r1/`），确认“确实像用户能感知的问题”；
  2. 再看 6 个合法案例，确认 `09` 轮播裁切、`12` 模态框覆盖确实是设计意图（这两条是误报风险最高的地方）；
  3. 最后看 `19` 的 unstable 证据与 `20` 的 truncated 证据，确认“无法判断”的措辞与产品预期一致；
  4. 对 §5 的 FN 做一次人工判断：20px 移动端横向滚动是否应被认定为缺陷（决定后续是否调整 `_effective_width`）。

## 11. 复现

```powershell
# 全量（约 13 分钟，20 案例 × 2 视口 × 3 次）
python benchmark\run_benchmark.py --repeat 3 --label formal-initial-v2

# 只复核夹具前提（约 1 分钟，40 项）
python benchmark\run_benchmark.py --validate-only

# 用已归档的 results.json 重新生成 summary/report/复核清单（不启动浏览器）
python benchmark\run_benchmark.py --rescore benchmark\results\20261102T071250Z-e14d23

# 基准自身的单元测试（评分口径、清理安全、manifest 自洽，无需浏览器）
python -m pytest benchmark\tests -q
```

## 12. 依据本次运行得出的后续建议（本次未实施）

1. 修 `_effective_width` 的移动端 ≤20px 盲区（§5），或把该情形显式降级为 `suspected` 并说明原因。
2. 移动端横向溢出页面 `scrollTo` 不生效时，把该采样标记为“覆盖不足”，而不是仅给一条警告（§8.4）。
3. 折叠同根因的多规则重复报告（`content-clipped`/`text-clipping`/`scroll-container-clipping`），或给它们统一的 `rootCause` 维度供报告合并（§8.3）。
4. 元素密集页面的 DOM 采样成本（3000 元素最高 5.6s）值得优化（§7）。
5. 若要把严格 Recall 作为目标，需要先扩展规则能给出 `confirmed` 的场景（遮挡/裁切），否则严格口径会稳定停在 ~79%。
