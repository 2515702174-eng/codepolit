# 第5–8项复跑指南（尚未执行）

## 后续优先改动（已实现，待复跑）

内部容器默认每视口最多追加6个起点/中点/末端位置，CODEPILOT_INTERNAL_SCROLL_SAMPLES=6（0–24，0关闭补采）；CODEPILOT_INTERNAL_SCROLL_BUDGET_MS=6000（1000–15000）是启动额外采样的软预算，进行中的采集/截图可能超出，整任务仍受90秒限制。记录sampleScope、实际容器滚动位置、失败及未覆盖原因。预算不足和离散间隙不视作正常或全覆盖。full/tiered两模式都按祖先裁切后的可见区域判定。

遮挡候选新增三帧只读核对，记录指针命中和弹层上下文，保持suspected；未实现点击/键盘探测或视觉模型确认。报告顶部图库排除内部截图，关联规则证据中仍可打开对应截图。

新增单独的6页验证集，不混入默认26页基准；以下命令仅供用户复跑，本轮未执行：

```powershell
python benchmark/run_benchmark.py --manifest benchmark/cases/holdout_cases.json --repeat 3 --label phase1-holdout
```

验证前请复核页面意图和标签并冻结验证集。h05的持续遮挡预期只到suspected，因此严格Recall仍将其计为未确认，不能为了满分升级。h01要求内部采样且检出末端裁切；h02检查无ID嵌套容器；h03/h04/h06为合法或短暂覆盖反例。原20页标签、默认附加案例及历史结果不变。

默认：可信回环 Browser 复用（auto）、tiered DOM、adaptive 稳定等待。外部 URL 在 auto 下使用独立进程。Context 与独立进程都不等于容器沙箱；ZIP/npm 隔离执行尚未实现。

原 cases.json 的20案例未改；additional_cases.json 追加 Case21 的4个子场景、Case22密集页、Case23内部滚动，共26个页面。load_manifest 默认合并旁路清单，每次归档保存 manifest-used.json。root_labels.json 的根因标注独立于检测输出，尚待人工复核。Case02 页面与盒模型症状属于一个已知原因，展示未合并时如实计为根因重复。

以下命令供用户复跑，开发阶段没有执行：

```powershell
python benchmark/run_benchmark.py --repeat 3 --label phase1-optimized --compare-to benchmark/results/20261102T071250Z-e14d23

# 当前代码关闭性能优化后的对照副本，不是旧版本代码
python benchmark/run_benchmark.py --repeat 3 --browser-mode isolated --snapshot-mode full --stability-mode legacy --label phase1-performance-control

# 密集页单项对照，两轮独立归档
python benchmark/run_benchmark.py --single-case 22-dense-candidates --repeat 3 --snapshot-mode full --label dense-full
python benchmark/run_benchmark.py --single-case 22-dense-candidates --repeat 3 --snapshot-mode tiered --label dense-tiered
```

历史 results 不删不改；comparison.json/md 只写入本轮新 run_id，并限定共同案例/视口。重复次数、环境、配置差异需人工核对，不据此声称因果收益。

报告新增规则级/根因级 P/R/F1、证据与覆盖计数。targetLocalization 是元素预期中规则及选择器准确匹配比例（独立于证据等级），不是截图像素 IoU。performanceGroups 按冷/热、视口、密集/普通分组；任务耗时按 scanId 去重。服务预热耗时在扫描外单列。任务、视口、采样阶段不能拼接或重复累加。

Case21 归档 scrollbarGap、scrollbarGutter、verticalRange。gap=0 不足以证明 Overlay；HTML 无法强制所有平台具备两种滚动条环境，缺失类型须在对应浏览器设置下补跑，不宣称通过。

新测试规格：tests/test_phase2_lifecycle.py、tests/test_phase2_browser.py、benchmark/tests/test_root_scoring.py。本轮未运行。

## 配置与默认值

- CODEPILOT_BROWSER_MODE=auto，可选 shared（显式信任所有目标）、isolated。
- CODEPILOT_MAX_CONTEXTS=2，范围1–8；不自动提升目前串行扫描并发。
- CODEPILOT_BROWSER_RESTART_TASKS=100，范围1–10000。
- CODEPILOT_BROWSER_RESTART_SECONDS=1800，范围10–86400。
- CODEPILOT_SNAPSHOT_MODE=tiered，可选full。
- CODEPILOT_MAX_DEEP_NODES=3000，范围3000–30000；tiered超限表达unknown，full对照仍采用原3000边界。
- CODEPILOT_STABILITY_MODE=adaptive，可选legacy。
- CODEPILOT_STABILITY_MIN_MS=700，范围500–3000；有脚本初始页至少1500ms，滚动阶段保留600ms最低观察。
- CODEPILOT_STABILITY_QUIET_MS=500，范围300–1500。

配置非法时明确报错。共享 Browser 服务启动预热、断连后下次租约恢复，空闲时按年龄/任务数轮换。每个视口独立 Context/Page。轻量采样JSON经鉴权 /api/scans/{id}/samples/{filename} 提供，并随Benchmark归档。稳定等待同时观察DOM/几何、图片、字体、动画和请求，不仅靠网络静默。

## 复跑状态（2026-11-02，追加，不改上文）

已执行**快速通道（单次重复）**，详细结果见 [benchmark/PHASE1-RETEST-RESULTS.md](../benchmark/PHASE1-RETEST-RESULTS.md)：

- 已跑：夹具校验 `--validate-only` 52/52；主清单 `--repeat 1 --compare-to`（`20261102T121647Z-c19911`）；holdout `--repeat 1`（`20261102T122004Z-ebdcb0`）。
- 结果：严格 P 100% / R 85.7%（原 20 例）·88.9%（含新增 21a/22）/ F1 0.941；线索层面 P/R/F1 = 100%；合法样本误报 0；任务耗时 P50 10379 → 3769 ms。
- 未跑：上文的 3 次重复主清单、3 次重复 holdout、`--browser-mode isolated --snapshot-mode full --stability-mode legacy` 性能对照、`22-dense` 的 full/tiered 对照。重复一致性（Jaccard）与隔离/轮换行为仍未验证。
- 复跑同时修掉两处测试漂移（`tests/test_rules_v2.py` 的规则版本字面量、`benchmark/tests/test_scoring.py` 的分类断言），产品单测 87 passed / 11 skipped，基准单测 24 passed。
- 注意事项：`benchmark/scoring.py` 的 unknown 口径已变更（跳过尝试不计入分母、`valid` 计入合法误报分母），旧基线的 7.7% unknown 与新运行的 31.7% 不可直接比较，理由见 RESULTS 文档第五节。

## 正式链路复跑（2026-11-02，追加）

上文列出的三组命令已全部执行（主清单 3 次重复 + `--compare-to`、holdout 3 次重复、性能对照组、`22-dense` 的 full/tiered 对照）。实测与结论见 [benchmark/PHASE1-RETEST-RESULTS.md](../benchmark/PHASE1-RETEST-RESULTS.md)，要点：

- 主清单 `20261102T140705Z-84ae8a`（156 记录）：严格 P **100%** / R **88.9%** / F1 **0.941**；线索层面 **100%**；合法样本（`legit`+`valid`）**0 误报 / 60 样本**；边界 **12/12**；`invalid_fixture`/失败/超时均 0；三次重复指标完全一致。
- holdout `20261102T141635Z-dc8677`（36 记录）：线索层面 **100%**，严格 50%（未确认项全为 `h05` 持续遮挡，按设计不升级）。
- 与基线共同案例组：Recall **0.7857 → 0.8571**、F1 **0.880 → 0.9231**、任务耗时 P50 **10379 → 3826 ms**。
- 本轮追加两项实现：**unknown 分层收敛**（文档级规则在部分覆盖下仍判定、元素级否定保持 unknown、报告表达"部分区域未检查"）与**内部滚动位置按比例规划**（20px 容器 3→1 次采样，`internalScrollMs` −65%）。
- 仍未验证：Browser 租约/轮换的故障恢复（`CODEPILOT_MAX_CONTEXTS`/重启阈值）、共享 Browser 在多任务并发下的隔离（当前扫描仍串行）、ZIP/npm 隔离执行。
