# 第一阶段分项优化日志

## 用户首次复跑复核（2026-11-02，仅只读分析，未改产品/复跑）

来源：主清单 `20261102T121647Z-c19911`（repeat=1，52条）；独立验证集 `20261102T122004Z-ebdcb0`（repeat=1，12条）；旧基线 `20261102T071250Z-e14d23`（repeat=3）。本节依据归档summary/comparison与Case04、Case02原始report核对；单测87 passed/11 skipped、基准24 passed和import正常由用户提供，本次未重新执行。用户修复的规则版本与分类数量断言为测试口径漂移修正，不据此声称产品逻辑修复。

### 已验证收益及边界

- 原20案例同口径：严格P=100%、R=85.7%、F1=0.9231；旧基线P=100%、R=78.6%、F1=0.880。召回提升约7.1个百分点，Case02移动端20px溢出修复得到实测支持。
- 扩展26案例：严格TP/FP/FN=16/0/2，P=100%、R=88.9%、F1=0.9412；线索P/R/F1均为100%。新增案例改变分母，不能把88.9%对78.6%的全部差值称作同分布提升。剩余严格FN为Case06两个视口的suspected遮挡，属于尚未确认，严格统计继续保留FN，不称作全部缺陷已确认。
- holdout：严格2/0/2，线索4/0/0；h01两个视口confirmed，证明内部补采在本验证场景有效。h05保持suspected，合法/短暂覆盖反例没有额外误报。开发者编写且人工复核待完成的单次验证，不能证明总体泛化能力。
- 合法样本按legit+valid计20个，确定误报0。仅是本样本未发现误报，不是生产总体误报率保证。invalid_fixture/扫描失败/超时/forbidden均为0，边界4/4通过。
- 共同20案例、40个案例×视口组：任务P50 10379.0→3769.2ms（降低约63.7%），P95 15264.1→7750.7ms（降低约49.2%）；任务样本数60→20。旧新重复次数不同，属于首轮观测收益，尚不宣称稳定收益或某单项的因果贡献。任务P50之差6609.8ms，与逐案例差值中位数是不同统计量。
- 新旧不同密集页面的快照耗时不可当作严格同页A/B结果。深采样、预热和遮挡阶段的新计时有助归因，但历史冷启动缺少独立插桩，不能把总收益拆成未经对照测量的各项百分比。

### 四个调试点的定调

1. unknown：保留采样不足事实，后续按规则依赖/采样作用域收敛，不把所有未命中一律降为unknown，也不把未覆盖内容改判正常。当前覆盖不完整时会将所有not-triggered改unknown，属报告语义过宽。拟分别记录“已采样作用域的规则结论”和“整页覆盖不足”；页面宽度等全局几何可在稳定证据支持下判定，媒体/资源的否定结论仍可能受隐藏区域影响，不能整类豁免。unknown不是缺陷或误报。
2. 计数口径：主清单282/891=31.65%，跳过8条尝试另计；holdout238/330=72.12%，跳过0。原因分布按覆盖记录计数且可多标签，不是unknown规则条数，不能相加作互斥占比。主清单internal-scope=15，holdout=18。新版与旧7.7%的采样范围/语义不同，不直接当作准确率退化倍数。
3. 内部滚动成本：下一项拟基于滚动范围相对容器可见尺寸规划位置，先复用同位置已采样证据；小范围保留远端位置，中等范围端点，大范围增加中点。不得仅用固定40/100px而忽略小容器、双轴/RTL、懒加载和布局变更。保留按需回退、预算和未覆盖声明。若20px场景从3次采集降为1次，该容器补采成本目标降约50%–70%，仅是局部目标；全局收益及召回变化待实现后复跑。本次未实现该优化。
4. duplicate：Case04原始6条命中→展示2条，即每视口1条，三症状content/text/scroll共同归并；关联等级仍为suspected/confirmed/suspected。规则级duplicate=2是审计统计，不能删除以美化指标。根因级duplicate=1需单列：Case02移动端页面/盒模型仍保守分开，另有responsive线索；本轮不能声称所有根因重复已清零。将来合并须新增明确共同原因与修复动作证据。

### 验收状态

首轮功能与性能观测支持优化方向，20px漏检和内部末端采集已在本场景验证；全量repeat=3的一致性、根因标注人工复核以及按平台确认的经典/Overlay滚动条覆盖仍未完成。执行完整complete=true仅代表本次流程完整，不等于整阶段最终验收通过。

本次只新增分析日志，未修改产品、既有评分修正或历史results，未运行测试或rescore。下一轮优先修改unknown作用域表达与内部采样规划，再定向复验受影响案例，正式回归仍保持原始标注与独立校验。

## 第三轮：优先提高检测覆盖与证据质量（2026-11-02，已实现待复跑）

用户要求按优先建议推进；后续“继续跑”按继续实现处理，仍沿用不运行测试/Benchmark的约定。

### A. 内部滚动补采

更改：新增 backend/internal_scroll.js；scroll_observation.js 为可见容器登记稳定引用（支持无ID、嵌套和RTL），保存发现时根位置及祖先滚动位置。scanner.py 保留原3个根位置，追加每容器起点/中点/末端采样，默认每视口最多6个额外位置、6000ms启动采样软预算。恢复发现位置后只滚动目标容器，按实际位置和稳定证据取快照；滚动失败、容器移除、预算耗尽均保留unknown及原因。已在进行中的DOM/截图操作可能使软预算超时，仍受原90秒任务上限约束。

截图、轻量记录和原始命中保留sampleScope/容器位置；API和归档固定文件名规则扩展至额外采样索引，仍要求任务归属与已登记文件。主报告顶部图库只显示根页面顶部，不把根scrollY=0的内部截图冒称额外视口。完整性始终为离散采样，不把起中末三点当作连续全覆盖。

dom_snapshot.js/full 增加祖先在X/Y方向裁切后的真实可见区域；不可见的内部内容不参与文本缺陷和遮挡判定。内容坐标用于根因归并，截图坐标仍保留实际位置。rules.py记录采样作用域，布局未稳定/截图位移时将布局confirmed降为suspected，独立资源失败证据不受该布局降级影响；相关规则版本已更新。

预估收益：额外最多6个内部观察位置，可发现原先藏在容器后的真实缺陷；没有可用独立实测数据，不给全局Recall增幅。性能不承诺提速，普通容器每个有效位置约增加0.8–1.5秒（估算），遇动态等待和密集DOM可能更多。无容器页面也有新增可见区域计算成本。

### B. 遮挡证据补强

新增 backend/occlusion_probe.js：每个有遮挡候选的快照最多核对40个目标，3帧、间隔80ms观察五点命中，记录实际节点身份、指针可达性、disabled/inert与dialog/menu上下文。结果附于原始证据；帧间一致不等于合法性已确认，所有遮挡仍为suspected，未进行点击或键盘操作。目标移除、离开真实可见区、超出候选预算均明确记录。

预估收益：证据更可复核，不能据此直接提高严格TP；本轮不升级遮挡等级。出现遮挡候选的快照预计增加约0.2–0.5秒，净耗时待测。未预估Precision变化。

### C. 独立反例与待冻结验证集

新增 benchmark/cases/build_holdout_cases.py、holdout_cases.json与6个h01–h06页面，涵盖内部末端裁切、无ID嵌套正常滚动、pointer-events:none装饰、正常modal、持续遮挡和短暂覆盖。单独manifest加载，不混入默认26页调优基准，不修改原20案例或标签。根因标签来自页面设计意图，人工复核仍待完成；后续应冻结后运行，不根据输出改标签或阈值。

validate.py继续不导入检测器：独立计算祖先裁切后的覆盖点与可见比例，确认内部缺陷初始确实不可见。新增internalSamplesMin覆盖断言、internalScrollMs与occlusionProbeMs计时，根因/规则口径不变。定位与时间收益不得从新旧不同案例数直接比较。

预估收益：验证集本身的直接准确率提升按0计算；新增6个独立验证场景。它们是尚未运行的开发者编写验证集，不能宣称已经证明泛化能力。

### 本轮验证状态

新增 tests/test_phase3_precision.py 与 tests/test_phase3_browser.py，准备不可见内容不误报、未稳定不确认、三帧一致不升级、真实内部末端检出与正常弹层/指针穿透等回归规格，未执行。仅运行新增夹具生成器及静态语法解析，没有启动应用/浏览器，没有执行pytest、Benchmark或改写历史results。准确率仍无优化版实测值。

## 第二轮约定（2026-11-02，第 5–8 项）

继续只做实现与静态语法核对，不运行测试、不启动浏览器、不改写历史结果。历史实测严格 Precision=100%、Recall=78.6%、F1=0.880；优化后指标仍待复跑。第 1–4 项的 Recall 85.7% 只是其他结果不变时的估算。

### 5. Browser 生命周期复用（已实现，待静态收尾与用户复跑）

新增 browser_manager.py 与 scan_settings.py，统一拥有 Playwright、代理、浏览器与 Context 配额。auto 模式只在显式放行回环且目标为回环时复用；其他 URL 使用独立 Browser 进程。shared 是运维对可信任务的显式选择，isolated 始终独立进程。每个视口仍创建独立 Context/Page，任务结束关闭 Context；浏览器断连后下次获取会恢复，按任务数/年龄在没有活动租约时轮换。服务启动预热可信 Browser，启动耗时单列，不伪装成某次扫描开销。扫描调度继续串行，避免现有规则模块的全局上下文在并发线程中串扰；Context 配额不会自动放大扫描并发。

预估收益：若历史启动估算成立，热任务约省 4–5 秒，首个服务启动与轮换不享受该收益。Context/独立 Browser 都不是容器隔离；不可信 ZIP/npm 隔离执行仍未实现。

### 6. DOM 缓存与三级采集（已实现，待静态收尾与用户复跑）

dom_snapshot_full.js 保留原完整采集供对照；tiered 模式先全量读取轻量几何与身份/层级，再筛选控件、标题、文本叶子、媒体、表格、尺寸溢出和视口越界候选，最后对候选深采样。设计检查开启时扩展到全部可见元素；候选占比≥70%回退全量。缓存样式、边界、选择器和兄弟标签序号，减少重复祖先读取及密集同级节点的二次复杂度。

保留默认3000元素的原有深采样覆盖边界；超限显式 truncated/unknown，原 Case20 的案例和标注不变。轻量结果仍覆盖全部元素并按样本保存 JSON，可经鉴权 API 获取，并由 Benchmark 永久归档。增加候选/深采样数量、比例、lightMs/candidateMs/deepCssMs/totalMs。未调用视觉模型；视觉候选扩展仍为后续工作。

预估收益：密集页面 DOM 快照目标减少30%–60%，不承诺实际召回不变，需用 full/tiered 两次独立运行对照。轻量结果写盘有额外开销。

### 7. 稳定等待（已实现，待静态收尾与用户复跑）

page_stability.js 保留最大预算和多证据门槛，新增 adaptive/legacy 模式、提前结束/预算耗尽原因、网络请求计数与静默时长。script-free 页面最低700ms且多证据稳定才提前结束；检测到脚本/加载事件的页面仍保留至少1500ms观察下限，避免仅缩短等待漏掉已有延迟挂载。DOM/几何、图片、字体、动画和网络都参与，绝不仅靠 Network Idle。原有有限动画收尾和无限动画冻结策略保留。

预估收益：普通无脚本静态页双视口首轮约省1–1.6秒；有脚本页面及动态页不预设收益。对未来任意延迟脚本无法证明永远稳定，仍受原预算/采样范围约束。

### 8. 评分、案例与报告（已实现，待用户复跑）

- 新增 benchmark/root_scoring.py 与 cases/root_labels.json；根因评分只匹配独立症状/目标标注，不拿预测 rootCauseId 当真值。以一对一最大匹配计严格TP，suspected单列，重复不抬高召回。标签尚待人工复核，报告保留该状态；旧记录缺根因数据则 unavailable。
- 原 cases.json 与20个HTML未改。cases/additional_cases.json 追加21a–21d、22、23，共26页；load_manifest自动加载旁路清单。build_additional_cases.py仅生成新增夹具和侧边标注，本轮运行过该生成器，没有运行测试。
- Case21覆盖20px、内部横向滚动、预留槽和平台默认滚动条场景；实测环境存档，不把gap=0谎称为Overlay。真实经典/Overlay类型仍需对应浏览器设置补跑。Case22含2950个装饰节点与一个已标注裁切缺陷；Case23验证内部滚动存在时根页面不动的覆盖不足，不声称已经补采内部隐藏区域。
- run_benchmark.py保留旧CLI，新增browser/snapshot/stability模式和compare-to；保存manifest-used.json、轻量采样JSON、独立根因评分、规则评分、定位匹配、comparison.json/md。比较限定共同案例/视口，新旧环境差异仍须核对。性能对照是当前正确性修复之上关闭性能优化，不冒充旧版本。
- scoring.py新增ruleLevel/rootCauseLevel、证据计数、targetLocalization、performanceGroups。任务级total/queue/persist/wall与启动均按scanId去重；服务预热按serviceInstanceId去重且在任务之外单列。P50/P95沿用nearest-rank；不拼接不同任务或重复累加嵌套阶段。定位比例严格定义为元素预期的规则+选择器匹配，不冒称像素IoU。
- main.py新增鉴权采样JSON读取接口；归档脚本二次检查固定文件名后复制证据。backend与benchmark README增加复跑指南链接，详见phase1-retest-guide.md。

预估收益：评分/案例升级的直接速度和准确率提升按0计算，收益是能识别漏检、误归并及收益归因。第5–7项耗时估算不能直接相加；当前优化版准确率没有实测值。

### 第二轮静态核对与待执行验证

已新增tests/test_phase2_lifecycle.py、tests/test_phase2_browser.py、benchmark/tests/test_root_scoring.py，分别准备租约轮换/Context失败回收/信任范围、真实Context隔离与密集页full-tiered一致性、根因ID不冒充真值与证据等级/重复/一对一匹配反例。既有manifest单测分别保留原20案例14项预期与新增后26案例18项预期的断言，没有修改原始标注。

静态解析：24个Python文件、2个新增JSON语法通过，dom_snapshot.js、dom_snapshot_full.js、page_stability.js、scroll_observation.js经node --check通过。静态解析不是功能测试。本轮没有导入应用、启动浏览器、执行pytest/Benchmark或生成测试run_id；历史results未改动。

最终状态：第5–8项实现已落地，准确率、实际性能、隔离/恢复行为、召回无退化均待用户统一复跑；尚未达到整轮验收通过。更低最低等待仅用于无脚本初始页面；有脚本初始页1500ms、滚动阶段600ms下限保留。

## 执行约定（2026-11-02）

- 本轮仅实施第 1–4 项。Browser 复用、稳定等待策略、DOM 三级采样不在本轮范围。
- 用户统一复跑测试；本轮不执行单元测试、浏览器测试或 Benchmark。
- 下列收益均为历史数据推算，实际效果及回归状态待复跑，不能视为验收通过。
- 不修改原始案例及标注，不删除或重写历史 results。

## 1. 计时和原始命中记录（已实现，待用户复跑）

计划：独立记录浏览器启动/关闭、滚动、Context 关闭、规则归并和收尾；修正队列计时；原始命中在去重与展示截断之前保留。

预估收益：准确率和速度直接提升按 0 计算；为后续收益归因提供依据。

实际更改：`backend/scanner.py` 新增 browserLaunchMs、browserCloseMs、contextCloseMs、mergeMs、summaryMs；queueMs 在真正获得扫描槽后采集。新增 executionMs 和互不重叠的 executionBreakdown，persistMs 与视口内阶段属于嵌套诊断，不可重复求和。正常终态在浏览器清理及最终计时完成后发布。rawRuleHits 在去重/200 条展示上限前深拷贝，含 ruleHitId 和 sampleId；报告 API 返回原始命中，状态轮询不携带该大字段。

验证状态：未运行测试。原始命中保存会增加 JSON 存储及持久化成本，暂不承诺性能提升。

## 2. 页面级横向溢出（已实现，待用户复跑）

预估收益：其他结果不变时，旧基线严格 TP 33→36、FN 9→6、Recall 78.6%→85.7%。

实际更改：`backend/rules.py` 优先使用 clientWidth，旧快照回退 width；不再用 ≤20px 的 innerWidth 差值猜滚动条。经典滚动条通过 clientWidth 排除占位，Overlay 无占位；保留 2px 容差。`backend/dom_snapshot.js` 以主文档 scrollingElement.scrollWidth 记录页面宽度，另存根节点和 body 宽度用于诊断。`benchmark/validate.py` 继续独立读取浏览器几何，不导入引擎判断。页面溢出规则版本升级为 2.1.0。

待复跑边界：经典/Overlay 滚动条、内部滚动、移动端 20px、所有有效宽度调用方。准确率变化仍只是推算。

## 3. 滚动覆盖状态（已实现，待用户复跑）

预估收益：两次无效滚动的移动端扫描可省约 1.2 秒起；本轮内部滚动仅记录未覆盖，不承诺已经补采。

实际更改：新增 `backend/scroll_observation.js`，滚动后等待两帧观察实际位置，记录请求/实际位置、最大范围、是否成功、失败原因及可见内部滚动容器。`backend/scanner.py` 按实际位置跳过重复快照和完整稳定等待，保留每次尝试的覆盖与耗时记录。根页面无可滚动高度与未达到可滚动位置分开记录；无法确定脚本拦截时不冒称已识别原因。内部容器只读观测，隐藏区域标记 not-sampled；覆盖不足时未命中规则为 unknown，不否定已采样区域中的真实命中。

限制：仍只检查主文档最多三个位置；内部容器补采属后续工作。两帧观察和容器枚举有新增成本，净收益待测。

## 4. 保守根因归并（已实现，待用户复跑）

预估收益：旧基线 6 条重复告警目标降至 0；规则级准确率不因归并提升。根因级指标需要独立标注，本轮不伪造该指标。

实际更改：新增 `backend/finding_manager.py`。跨规则合并仅接受引擎提供的明确裁切约束证据：同一元素、视口、区域、受限方向、尺寸、overflow 样式和修复动作全部一致；缺证据或方向不同则不合并。代表项必须是一条实际命中，关联项保留原等级；不同视口始终独立。保留旧工作流 status=open，新增 evidenceStatus，避免把审核证据状态混同为处理状态。

`backend/main.py` 报告返回 findings（归并展示）、ruleFindings（原规则口径）、rawRuleHits（未去重）。`benchmark/run_benchmark.py` 用 ruleFindings 评分并原样归档完整报告，避免展示归并制造准确率提升。原始命中不受 200 条展示上限影响。`frontend/js/pages/report.js` 沿用现有详情样式，增加原生展开查看关联规则、证据等级、测量值和截图。未进行页面重新设计。

覆盖与兼容补充：`benchmark/scoring.py` 不把 sampled=false 的跳过尝试当作真实快照或不稳定样本，unknown 证据仍保留；无此字段的旧归档按旧采样处理。实际位置重复判断同时检查文档尺寸和 DOM 变更版本，避免丢掉原位置出现的新内容。

限制：不凭几何相交提升遮挡等级；不自动合并页面溢出与元素盒模型问题；不推断跨元素共同祖先根因。内部滚动隐藏区域尚未补采。新增 DOM 观察与原始记录持久化存在开销，最终净收益待复跑。

## 本轮交付与静态核对

- 新增 `tests/test_phase1_optimizations.py`：20px 及容差、滚动条占位、100vw 真实溢出、保守归并及反例、suspected 保留、公开计数与大字段隐藏。
- 新增 `tests/test_phase1_browser.py`：预备桌面/移动实际浏览器几何与独立 FixtureValidator 对照、无可滚动高度、内部滚动未覆盖、实际滚动成功。浏览器测试沿用 --run-browser 开关，未执行。
- `tests/test_rules_v2.py` 修正旧经典滚动条夹具：clientWidth=1425 时正常文档 scrollWidth 应为1425；原1440实际描述了15px溢出。原 Benchmark 20 个案例和标注未改。
- `benchmark/tests/test_scoring.py` 补充跳过尝试不冒充快照、任务级启动耗时按 scanId 去重两类回归规格，未执行。
- `benchmark/scoring.py` 新增 scanStages 任务级统计，按 scanId 去重，避免双视口重复计数；缺失值保留 unavailable。现有各阶段历史字段保留。滚动尝试继续留在覆盖记录中，但前端完成采样计数只数真实快照。
- 静态语法检查：Python AST 解析 12 个变更/新增文件通过；Node --check 检查 scroll_observation.js、dom_snapshot.js、report.js 通过。没有导入应用、运行 pytest/Benchmark、启动浏览器或生成新测试结果。
- 本轮状态：1–4 项实现已落地，所有行为、准确率与性能验收待用户复跑。原始规则重复统计仍可保留用于比较，展示归并减少重复不等于该旧统计自动归零。
- 耗时口径：totalMs 从扫描协程开始、含槽等待；executionMs 从获得槽开始；queueMs 从创建至获得槽。最终数据库写入不计入上述计时。executionBreakdown 的未测量部分包含代理/Playwright 初始化、退出及其他执行开销；缺失阶段为 null，不伪填0。
- 最终兼容收尾：规则级跨视口合并按 reliability 分组，防止桌面 confirmed 借给移动 suspected；新增对应回归规格。`tests/test_browser.py` 的稳定性断言只读取实际快照并要求非空，不把跳过尝试当作快照。`benchmark/README.md` 增补新字段和评分口径，首次运行历史指标保持原样。

## 复跑结果（2026-11-02，快速通道 · 单次重复，追加，不改上文）

新增运行，历史 `results/` 未改写。完整数据见 [benchmark/PHASE1-RETEST-RESULTS.md](../benchmark/PHASE1-RETEST-RESULTS.md)。

- 运行：主清单 `20261102T121647Z-c19911`（26 案例×2 视口×1 次 = 52 记录）、holdout `20261102T122004Z-ebdcb0`（6×2×1 = 12 记录）；夹具校验 52/52；`invalid_fixture`/扫描失败/超时均为 0。
- 准确率（主清单）：严格 P **100%**、R **88.9%**、F1 **0.941**；线索层面 P/R/F1 **100%**。限定 40 个共同案例×视口组时，严格召回 **0.7857 → 0.8571**、F1 **0.880 → 0.9231**，与第 2 项"TP 33→36、FN 9→6、R 85.7%"的推算一致 —— 原计划作为 FN 的 `02` 移动端 20px 页面级溢出现已 confirmed 命中，新增 `21a-overflow-20px` 两视口也 confirmed。
- 严格口径下唯一未确认项是 `06` 的 occlusion（规则上限 suspected，2 次/重复），不是漏检；未命中/误报均为 0（合法样本 20 个、误报 0）。
- 性能：共同案例任务耗时 P50 **10379 → 3769 ms（−64%）**、P95 **15264 → 7751 ms**；按案例中位差 −6171 ms（−62%）。`browserLaunchMs` 热任务已为 0，`serviceStartupLaunchMs` 943 ms 单列在扫描之外；`occlusionProbeMs` 172 ms、`deepCssMs` 1.3 ms、`scrollStabilityMs` 667 ms；**`internalScrollMs` 2401 ms（n=5）是当前最大新增成本**。
- 独立验证集：`h01`（只有内部补采才能看到的末端裁切）两视口 confirmed 命中；`h05` 持续遮挡 suspected（按设计不升级）；`h02/h03/h04/h06` 零误报。线索层面 R 100%，严格 R 50%。
- unknown 口径：`benchmark/scoring.py` 已把 `sampled=false` 的跳过尝试移出分母（单列 `skippedCoverageEntries`）、把 `valid` 类别并入合法误报分母，并细分 `insufficient-coverage`/`internal-scope` 原因。因此旧 7.7% 与新 31.7%（holdout 72.1%）**不是同一分母**；新语义下内部滚动态与覆盖不足样本会把 11 条规则标为 unknown，是否收敛见 RESULTS 文档"待调试"第 1 项。
- 同时修掉两处测试漂移：`tests/test_rules_v2.py` 的规则版本字面量改为查 `RULE_VERSION`；`benchmark/tests/test_scoring.py` 的分类断言保留基线 20 例不变、另加追加案例约束。产品单测 87 passed / 11 skipped，基准单测 24 passed。
- 仍未执行：3 次重复的主清单与 holdout、`--browser-mode isolated --snapshot-mode full --stability-mode legacy` 性能对照、`22-dense` 的 full/tiered 对照；重复一致性（Jaccard）与 Browser 租约/轮换行为尚未验证。

## 第四轮：unknown 收敛与小范围内部滚动（2026-11-02，已实现并已复跑）

### A. unknown 拆成"已采样范围内的结论"与"整页覆盖状态"（benchmark 侧）

把所有未命中规则统一降为 unknown 过宽：既让含内部滚动容器的合法页整体显示"无法判断"，也容易被读成"发现问题"。改法只动 `benchmark/scoring.py`，不改检测语义：

- 新增 `WHOLE_DOCUMENT_RULES = (page-horizontal-overflow, reduced-motion)`：稳定且未截断时，即使存在未检查的内部区域，这两条规则的否定结论在**已采样范围**内照常判定，不再降为 unknown（正式链路中改判 84 条）。
- 元素级规则（媒体、资源、文本、裁切、盒模型、表格、遮挡、越界）**不做整类豁免**：它们仍可能藏在未检查区域，继续 `unknownInSampledScope`。
- 新增 `coverageExpression`（`partialCoverage` / `uncheckedScopes` / `judgedInSampledScope` / `unknownInSampledScope` + "部分区域未检查"措辞），报告新增"覆盖表达：部分区域未检查"表。
- `unknownRules` 只统计"已采样范围内仍无法判定"的规则；`sampled=false` 跳过尝试移出分母并单列；`reasons` 明确为**按覆盖记录统计、可重叠、≠unknown 规则条数**。
- `--rescore` 对旧归档（无 `coverageExpression`）重新推导，不写回历史 run。

效果（正式链路）：unknown **21.7%（531/2442）**、文档级改判 84 条、部分覆盖样本 18 条、跳过尝试 24 条；holdout **53.0%（420/792）**。旧基线 7.7% 与新值采样范围/语义不同，**不可直接比较，也不能据此判定准确率退化**。

### B. 内部滚动位置按比例规划（backend）

原实现对每个容器固定排队 `start/middle/end`，20px 范围也采三次。改为按 **range / 容器截面比** 规划（`backend/scanner.py::_internal_positions`）：ratio < 0.15 只补远端；0.15–1.0 复用起点后只补远端；≥1.0 才加中点；容器被发现时已滚离起点才补起点；双轴按较大 ratio 分类；懒加载范围增长 ≥25%+8px 时只追加一次中点（`_range_grew`）。新增 5 项纯函数单测。

实测（A1/A2）：`21b` 的 20px 容器 3→1，`internalScrollMs` 2349/2401 → **800/846 ms（−66%/−65%）**；`23`/`08`/`h01` 3→2（−30%～−36%）；`h02` 6→4（−28%～−32%）；整体 `internalScrollMs` 中位 **2401 → 1582 ms**。`18`/`h01` 的预期命中未退化。

### C. 口径与措辞修正

- 合法误报只陈述"本轮 60 个合法样本（`legit`+`valid`）未发现误报"，不扩展成生产总体误报率；
- 报告同时列**规则级 duplicate（6=2/重复）**与**根因级 duplicate（3=1/重复）**：`02` 页面溢出与盒模型症状保守分开，故不能写"所有重复根因已消除"；`04` 的 6 条原始命中在展示层归并为 2 条 Finding，关联规则等级不变。

### 复跑结论（正式链路，2026-11-02）

主清单 `20261102T140705Z-84ae8a`（156 记录）：严格 **P 100% / R 88.9% / F1 0.941**（原 20 例 85.7%）、线索层面 **100%**、合法样本误报 0/60、边界 12/12、`invalid_fixture`/失败/超时均 0；共同组 Recall **0.7857 → 0.8571**、耗时 P50 **10379 → 3826 ms**。holdout `20261102T141635Z-dc8677`：线索层面 100%、严格 50%（`h05` 按设计 suspected）。完整数据见 [benchmark/PHASE1-RETEST-RESULTS.md](../benchmark/PHASE1-RETEST-RESULTS.md)。
