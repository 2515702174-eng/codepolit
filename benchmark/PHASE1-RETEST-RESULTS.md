# 第一阶段优化 · 复跑结果（2026-11-02）

> 本文件是 [phase1-optimization-log.md](../docs/phase1-optimization-log.md) 与 [phase1-retest-guide.md](../docs/phase1-retest-guide.md)
> 中"待复跑"项的回执。**只追加新运行，不改写任何历史 `results/<run_id>/`**（基线 `20261102T071250Z-e14d23` 原样保留）。
>
> 分两段：**快速通道（单次重复）** 用于先看方向，**正式链路（3 次重复 + 独立验证集 + 对照组）** 为本轮结论依据。

## 一、运行档案

### 快速通道（单次重复，2026-11-02 20:12 起）

| 项目 | 主清单 | 独立验证集 |
| --- | --- | --- |
| run_id | `20261102T121647Z-c19911` | `20261102T122004Z-ebdcb0` |
| 规模 | 26 案例 × 2 视口 × 1 = 52 记录 | 6 × 2 × 1 = 12 记录 |
| 夹具 | `--validate-only` 52/52 通过 | 同上 |
| 严格 P / R / F1 | 100% / 88.9% / 0.941 | 100% / 50% / 0.667 |
| 线索层面 P / R / F1 | 100% / 100% / 1.000 | 100% / 100% / 1.000 |

### 正式链路（3 次重复，2026-11-02 22:07 起）

| 步骤 | run_id | 规模 | 耗时 |
| --- | --- | --- | --- |
| A1 内部滚动定向（主清单 4 例） | `20261102T140553Z-d99f16` | 4 × 2 × 1 = 8 记录 | 41 s |
| A2 内部滚动定向（holdout 2 例） | `20261102T140634Z-c1b9d7` | 2 × 2 × 1 = 4 记录 | 31 s |
| **B1 主清单 3 次重复 + 对比基线** | **`20261102T140705Z-84ae8a`** | **26 × 2 × 3 = 156 记录** | **570 s** |
| **B2 holdout 3 次重复** | **`20261102T141635Z-dc8677`** | **6 × 2 × 3 = 36 记录** | **132 s** |
| C1 性能对照组（isolated/full/legacy） | `20261102T141847Z-fe24c6` | 26 × 2 × 3 = 156 记录 | 1173 s |
| C2 dense full | `20261102T143820Z-e20105` | 1 × 2 × 3 = 6 记录 | 49 s |
| C3 dense tiered | `20261102T143909Z-e8bcfb` | 1 × 2 × 3 = 6 记录 | 31 s |

全部运行：`invalid_fixture=0`、`scan_failed=0`、`timeout=0`、`forbidden 违规 0`、`run.complete=true`。

## 二、准确度（正式链路 B1，156 记录）

| 指标 | 数值 |
| --- | --- |
| 预期缺陷总数 | **54**（18/重复） |
| 严格（仅 confirmed）TP / FP / FN | **48 / 0 / 6** |
| 严格 Precision / Recall / F1 | **100% / 88.9% / 0.941** |
| 线索层面 TP / FP / FN | **54 / 0 / 0** → **100% / 100% / 1.000** |
| 合法样本（`legit`+`valid`）误报 | **0 / 60 个样本** |
| 边界表达通过率 | **100%**（12/12） |
| `level_error` | 0 |
| `unconfirmedMatches`（命中但仅 suspected） | 6（=2/重复，均为 `06` 遮挡） |

逐重复完全一致：`{tp:16, fp:0, fn:2, clue:18, dup:2, legit:20, unknown:21.74%}` × 3。

与基线（共同 40 个案例×视口组，`comparison.md` 口径）：

| | 基线 `20261102T071250Z-e14d23` | 本轮 `20261102T140705Z-84ae8a` |
| --- | --- | --- |
| Recall | 0.7857 | **0.8571** |
| F1 | 0.880 | **0.9231** |
| 任务耗时 P50 | 10379.0 ms | **3826.3 ms** |
| 任务耗时 P95 | 15264.1 ms | **8267.9 ms** |
| n | 60 | 60 |

严格口径下 2 项/重复未确认全部来自 `06-occlusion-full-cover`（规则上限 `suspected`），**不是漏检**；原 20 例的严格召回因此是 **12/14 = 85.7%**，含新增 `21a`/`22` 为 16/18 = 88.9%。

## 三、逐案例命中（B1，repeat 1）

| 案例 | 视口 | 命中规则 | 可靠性 |
| --- | --- | --- | --- |
| 01-overflow-fixed-width | mobile | page-horizontal-overflow（文档级） | confirmed |
| 02-overflow-content-box | desktop | box-model-overflow `#case02-field` | confirmed |
| 02-overflow-content-box | mobile | page-horizontal-overflow（文档级） | confirmed |
| 02-overflow-content-box | mobile | box-model-overflow `#case02-field` | confirmed |
| 03-overflow-nowrap | mobile | page-horizontal-overflow（文档级） | confirmed |
| 04-clipping-button-text | desktop / mobile | text-clipping `#case04-button` | confirmed |
| 05-clipping-multiline | desktop / mobile | text-clipping `#case05-summary` | confirmed |
| 06-occlusion-full-cover | desktop / mobile | occlusion `#case06-action` | **suspected** |
| 14-dynamic-mount-overflow | mobile | page-horizontal-overflow（文档级） | confirmed |
| 18-dynamic-lazy-growth | desktop / mobile | text-clipping `#case18-late-summary` | confirmed |
| 21a-overflow-20px | desktop / mobile | page-horizontal-overflow（文档级） | confirmed |
| 22-dense-candidates | desktop / mobile | text-clipping `#case22-clipped` | confirmed |

## 四、独立验证集（B2，holdout 3 次重复）

| 指标 | 数值 |
| --- | --- |
| 严格 TP / FP / FN | 6 / 0 / 6 → Recall **50%**（6 项未确认全是 `h05` 持续遮挡，按设计不升级） |
| 线索层面 TP / FP / FN | 12 / 0 / 0 → **100%** |
| 合法样本误报 | **0 / 24 个样本** |
| 关键场景 | `h01`（只有内部补采能看到的末端裁切）**每重复两视口 confirmed**；`h02`（无 ID 嵌套内部滚动）无发现；`h03`/`h04`/`h06` 零发现（`h04` 仅允许的 occlusion 线索） |

## 五、覆盖表达与 unknown 收敛

### 结论拆两层

| 层 | 字段 | 含义 |
| --- | --- | --- |
| 已采样范围内的规则结论 | `coverageExpression.judgedInSampledScope` | 稳定且未截断时，**文档级规则**（`page-horizontal-overflow`、`reduced-motion`）即使存在未检查的内部区域也照常判定 |
| 整页覆盖状态 | `coverageExpression.partialCoverage` / `uncheckedScopes` | 报告写"部分区域未检查"，既不当成正常，也不被读成"发现问题" |

元素级否定结论（媒体、资源、文本、裁切、盒模型、表格、遮挡、越界）**不做整类豁免**：它们仍可能藏在未检查区域里，保持 `unknownInSampledScope`。

### 收敛效果（同一批运行，仅统计口径变化）

| 运行 | 收敛前 unknown | 收敛后（已采样范围内） | 文档级规则改判为已判定 | 部分覆盖样本 | 跳过尝试（已移出分母） |
| --- | --- | --- | --- | --- | --- |
| 快速通道主清单 | 31.7%（282/891） | **26.9%（240/891）** | 42 条 | 6 | 8 |
| 正式链路主清单 | — | **21.7%（531/2442）** | 84 条 | 18 | 24 |
| 正式链路 holdout | — | **53.0%（420/792）** | 96 条 | 12 | 0 |

`reasons` 是**按覆盖记录**统计、一条记录可同时命中多个原因（例如同时 `internal-scope` 与 `insufficient-coverage`），因此**不等于 unknown 规则条数**：主清单 `insufficient-coverage 45 / internal-scope 24 / unstable 6 / truncated 6`，holdout `insufficient-coverage 48 / internal-scope 36`。

### 部分区域未检查的样本（B1 repeat 1）

| 案例 | 视口 | 未检查范围 | 出现过确定结论的规则数 | 仍为 unknown 的规则数 |
| --- | --- | --- | --- | --- |
| 02-overflow-content-box | mobile | 页面级覆盖不足（未定位具体容器） | 11 | 8 |
| 08-valid-scroll-table | mobile | 页面级 + `#case08-scroll` | 2 | 9 |
| 21b-internal-overflow | desktop / mobile | 页面级 + `#case21-container` | 2 | 9 |
| 23-internal-scroll-coverage | desktop / mobile | 页面级 + `#case23-scroll` | 2 | 9 |

（两列为并集，可能重叠：某条规则在一个采样点有确定结论、在另一个采样点仍是 unknown。）

### 与旧基线不可直接比较

31.7%/21.7% 与旧基线 7.7% 的**采样范围与语义都不同**（基线没有内部滚动态样本、没有覆盖不足标记、也没有"跳过尝试"），因此**不能据此判定准确率退化**。跨版本比较请用 `--compare-to`（限定共同案例×视口组）。

## 六、小范围内部滚动优化（A1/A2）

`backend/scanner.py` 的位置规划由"固定 start/middle/end"改为按 **range / 容器截面比**：

- ratio < 0.15 → 只补远端（起点证据复用）；
- 0.15 ≤ ratio < 1.0 → 复用起点，只补远端；
- ratio ≥ 1.0 → 中点 + 远端；
- 容器被发现时已滚离起点 → 补起点；双轴按较大 ratio 分类；懒加载使范围增长 ≥25%+8px 时只追加一次中点。

| 案例 / 视口 | 内部采样（旧→新） | `internalScrollMs`（旧→新） | 单案例耗时（旧→新） |
| --- | --- | --- | --- |
| 21b-internal-overflow / desktop | 3 → **1** | 2348.8 → **799.8 ms（−66%）** | 7783.0 → 5107.7 ms |
| 21b-internal-overflow / mobile | 3 → **1** | 2401.3 → **846.4 ms（−65%）** | 同上（任务级） |
| 23-internal-scroll-coverage / 两视口 | 3 → 2 | 2362.3/2403.1 → 1586.8/1675.3 ms（−33%/−30%） | 8111.1 → 6631.0 ms |
| 08-valid-scroll-table / mobile | 3 → 2 | 2693.9 → 1717.7 ms（−36%） | 6050.3 → 5070.4 ms |
| h01-hidden-internal-text / 两视口 | 3 → 2 | 2402.7/2409.6 → 1579.5/1677.1 ms（−34%/−30%） | 8160.7 → 6389.7 ms |
| h02-valid-anonymous-nested-scroll / 两视口 | 6 → 4 | 4684.2/4824.8 → 3392.9/3292.1 ms（−28%/−32%） | 12642.9 → 9893.6 ms |
| 正式链路整体 `internalScrollMs` | — | 中位 **2401 → 1582 ms**（P95 1799 ms，n=15） | — |

**三次缩为一次的容器（`21b` 的 20px 范围）局部成本下降 65%–66%**，达到"降低 50%–70%"的目标；长范围容器 3→2，下降 28%–36%。准确率未退化：`18`/`h01` 的预期在两轮都命中（A1 `TP 2/FP 0/FN 0`，A2 `TP 2/FP 0/FN 0`）。

## 七、性能（B1 阶段中位数）

| 阶段 | 中位 | P95 | 样本 |
| --- | --- | --- | --- |
| 扫描墙钟（提交→终态） | 4886.2 ms | 8583.1 ms | 78 |
| 扫描任务总耗时 | 4622.5 ms | 8267.9 ms | 78 |
| 稳定等待 | 847.2 ms | 1752.4 ms | 156 |
| DOM 快照 | 150.2 ms | 1196.6 ms | 222 |
| 内部滚动补采 | 1582.1 ms | 1799.4 ms | 15 |
| 遮挡三帧核对 | 184.8 ms | 195.5 ms | 12 |
| tiered 深采样 CSS | 1.3 ms | 6.2 ms | 222 |
| 服务预热启动 | 872.4 ms | — | 1（扫描外） |

### 对照组：证明提速来自哪三项，而不是"换了代码"

C1 是**当前代码关闭性能优化**的对照副本（`--browser-mode isolated --snapshot-mode full --stability-mode legacy`），不是旧版本代码：

| 指标 | B1 优化后 | C1 对照 | 变化 |
| --- | --- | --- | --- |
| 严格 TP / FP / FN | 48 / 0 / 6 | **48 / 0 / 6** | 完全一致 |
| 线索层面 TP / FN | 54 / 0 | **54 / 0** | 完全一致 |
| 已采样范围内 unknown | 21.7% | **21.7%** | 完全一致 |
| 边界表达 | 12/12 | **12/12** | 完全一致 |
| 扫描墙钟 P50 | **4886 ms** | 11750 ms | **−58%** |
| 扫描任务总耗时 P50 | **4623 ms** | 11593 ms | **−60%** |
| 稳定等待 P50 | **847 ms** | 1578 ms | −46% |
| DOM 快照 P95 | **1197 ms** | 4423 ms | −73% |
| tiered 深采样 CSS P95 | **6.2 ms** | 1115 ms | −99% |
| 服务预热启动 | 872 ms（复用 Browser） | unavailable（每次独立进程） | — |

结论：**准确率、unknown 表达、边界表达在两组完全相同**，速度差异来自 Browser 复用 + tiered DOM + adaptive 稳定等待三项，而不是检测逻辑改变。

### dense 页 full / tiered 对照（两轮独立归档）

| 指标 | C2 dense full | C3 dense tiered | 变化 |
| --- | --- | --- | --- |
| 严格 TP / FP / FN | 6 / 0 / 0 | 6 / 0 / 0 | 完全一致 |
| 扫描墙钟 P50 | 11716 ms | **6367 ms** | −46% |
| DOM 快照 P50 | 4244 ms | **1556 ms** | −63% |
| tiered 深采样 CSS P50 | 1124 ms | **6.5 ms** | −99% |

同一页面、同一标注、同一批 6 条记录，`tiered` 把密集页成本减半且结论不变。

## 八、duplicate 的两层口径

| 层 | 数值（B1） | 说明 |
| --- | --- | --- |
| 规则级（保留原始口径） | **6**（=2/重复） | `04` 每视口 `content-clipped` + `text-clipping` 同源两条 |
| 根因级 | **3**（=1/重复） | `02` 移动端页面溢出与盒模型症状**保守分开**，因此根因级仍各有 1 条 |

展示层归并有效：归档中是 **6 条原始命中 → 2 条展示 Finding**（每个视口各 1 条），关联三条规则的可靠性等级保持不变。
**但根因级仍存在 1 条/重复**，所以不能写"所有重复根因已消除"。

## 九、合法样本误报口径

本轮 **60 个合法样本（`legit` + `valid`，含 `21b/21c/21d/23`）未发现误报、未出现确定缺陷**。
这是**本基准样本集合内**的观察，不扩展成"生产总体误报率为零"——样本量、题材与交互状态都有限。

## 十、本轮同时修掉的两个测试漂移

| 位置 | 现象 | 处理 |
| --- | --- | --- |
| `tests/test_rules_v2.py:136` | 断言 `ruleVersion == '2.0.0'`，规则已升到 `2.1.0` | 改为对 `RULE_VERSION['element-out-of-bounds']` 断言 |
| `benchmark/tests/test_scoring.py:272` | 分类断言固定 6/6/6/2，追加清单后为 8/6/6/2+valid 4 | 基线 20 例断言保留，另加"追加案例只能是 defect/valid" |

修后：**产品单测 92 passed / 11 skipped**（含 5 项内部位置规划单测）；**基准单测 24 passed**。

## 十一、待调试

1. `06` 遮挡仍只有 `suspected`，严格召回因此封顶 92.9%（原 20 例）。要进严格口径需要点击/键盘可达性等更强证据，不能靠几何相交升级。
2. `internalScrollMs` 仍是最大的单项新增成本（中位 1582 ms，n=15）；`h02` 这类多层嵌套容器（6→4 次）仍偏贵，可考虑"容器链只补最深一层"。
3. 部分覆盖样本的"页面级覆盖不足（未定位具体容器）"来自根样本的 `coverageStatus=insufficient`，建议在引擎侧说明是哪个容器的哪些区域未覆盖，减少报告里的模糊表述。
4. 根因级 duplicate（`02` 页面溢出 vs 盒模型）是否需要合并，取决于产品是否把"页面滚动"和"控件越界"视为同一根因；当前保守分开。

## 十二、复现

```powershell
# 快速通道（约 4 分钟）
python benchmark/run_benchmark.py --validate-only --label preflight-main
python benchmark/run_benchmark.py --repeat 1 --label phase1-quick --compare-to benchmark/results/20261102T071250Z-e14d23
python benchmark/run_benchmark.py --manifest benchmark/cases/holdout_cases.json --repeat 1 --label phase1-holdout-quick

# 正式链路（约 25 分钟，逐步执行或串成一条命令）
python benchmark/run_benchmark.py --repeat 3 --label phase1-optimized --compare-to benchmark/results/20261102T071250Z-e14d23
python benchmark/run_benchmark.py --manifest benchmark/cases/holdout_cases.json --repeat 3 --label phase1-holdout
python benchmark/run_benchmark.py --repeat 3 --browser-mode isolated --snapshot-mode full --stability-mode legacy --label phase1-performance-control
python benchmark/run_benchmark.py --single-case 22-dense-candidates --repeat 3 --snapshot-mode full --label dense-full
python benchmark/run_benchmark.py --single-case 22-dense-candidates --repeat 3 --snapshot-mode tiered --label dense-tiered

# 只重算指标（不启动浏览器）
python benchmark/run_benchmark.py --rescore benchmark/results/<run_id>
```
