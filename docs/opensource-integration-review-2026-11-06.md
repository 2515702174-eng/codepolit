# CodePilot 开源复用与集成可行性审查

审查日期：2026-11-06。对象：D:\codepolit 当前工作区源码，而非已提交版本。仅新增本报告，没有修改业务代码或安装依赖。下文标为“建议”的文件、字段和接口尚未实现；性能预算是验收起点，不是实测结果。

## 1. 结论与适配性对照表

保留 FastAPI + Playwright 扫描器、自研布局规则和现有 Benchmark，以独立 provider 扩展能力。推荐先建立统一 Finding 适配与证据存储，再依次集成 axe-core、Pixelmatch、Stylelint、Lighthouse，最后按真实需求决定是否引入 Qwen-Agent。

| 项目 | 与当前能力关系 | 调用与浏览器复用 | 新增依赖与模块 | 性能与维护成本 | SaaS 适配 | 建议 |
|---|---|---|---|---|---|---|
| axe-core | 补齐语义、ARIA、名称、对比度等自动化无障碍检查；现有 reduced-motion 运行时比较继续保留；click-target 实际映射到 occlusion，不能当作完整触控目标审查 | 本地固定版本 axe.min.js 注入现有 Page 后调用 axe.run；无需另启浏览器；Python Playwright 不能直接导入 Node 的 @axe-core/playwright | 构建期 npm axe-core；运行期可仅携带 JS 文件；axe_provider.py | DOM 密集任务会占浏览器主线程；不要每个滚动采样都全页运行 | 可用，但需超时、节点/结果上限与任务隔离 | 最优先直接集成引擎，避免重写成熟 a11y 规则 |
| Stylelint | 现有规则检查渲染结果，它检查 CSS 源码；互补，不能用静态 CSS 错误推断真实布局故障 | Node lint({code,config,fix:false}) 或 CLI JSON；无 BrowserContext API；复用已抓取 CSS 字符串 | Node worker、stylelint；按需固定配置/语法插件；css_source_collector.py、stylelint_provider.py | 无新增浏览器；解析成本随 CSS 字节数增长；依赖树和配置升级需维护 | 适合受控 worker；禁止加载租户 JS 配置与插件 | 有限源码模式直接集成；纯 URL 模式先标明覆盖不足 |
| Lighthouse | 补性能、SEO、best-practices；a11y 与 axe 明显重叠，统一由 axe 负责该域 | CLI/Node；支持 CDP 或 Puppeteer Page，不能直接接 Python BrowserContext；当前 launch 无可交接 CDP 端口 | Lighthouse、Node、Chrome 启动/连接桥、独立 worker、lighthouse_provider.py | 新浏览器/导航与 trace 成本高，明显延长扫描；独立排队 | 必须单独限流并强制出站隔离 | 直接复用官方引擎，但做可选深度任务，不嵌入布局采样循环 |
| Qwen-Agent | 当前没有成熟后端工具编排；rules.py 已留 review 扩展点；前端 fixService 有 mock 与预期 API，不等于后端自动修复已实现 | Python Agent/BaseTool；只暴露受控 CodePilot 工具；无需其自行启动浏览器 | 可选 qwen-agent 依赖组、review_provider.py、tool_gateway.py；不要安装全部 extras | 主要增加模型等待、token 成本、多轮重试与依赖复杂度 | 需每租户凭据/预算、工具授权、提示注入防护；禁用任意代码执行 | 暂缓完整框架；先参考工具边界，确有多步编排再直接集成最小组件 |
| Pixelmatch | 当前有截图采集，没有经确认的视觉基线与差异回归链；补充验证能力，不能确认根因或自动修复 | JS RGBA API；Node 读取现有 PNG；不依赖 BrowserContext，不新增浏览器 | pixelmatch + PNG 解码器（如 pngjs）、visual_baselines.py、pixelmatch_provider.py | 比较成本随像素数增长；4 个 RGBA 缓冲约 16×宽×高字节，另计解码与进程内存 | 适合离线 worker；基线、截图均按租户授权并限制解码像素 | 第二优先直接集成；新增截图复扫才产生浏览器成本 |

## 2. 源码审查证据

### 依赖与入口

- requirements.txt：FastAPI、Uvicorn、Playwright、HTTPX、pytest、Pillow；目前没有这五项集成依赖。requirements.lock.txt 固定 Python 包版本，但不是带哈希的可验证依赖清单。
- backend/main.py:38 的 ScanInput 使用 Pydantic，checks 来自 config.CHECKS 白名单；输入不允许额外字段。新增 provider 不能只添加适配器而不更新请求校验。
- backend/config.py 定义 5 个视口、旧四项兼容入口、八项默认 geometry 入口与 design 可选项；默认八项不是八条独立规则。click-target 在 rules.py:716 映射 occlusion，不能宣传为完整焦点/目标大小检查。
- 未在本次搜索的项目目录中发现 AGENTS.md。git status 显示源码等大量文件未跟踪，当前不能依赖提交历史确定审查基线；未来集成前应保存快照与依赖清单。

### 扫描链路

backend/scanner.py 的 ScanManager 管理任务、队列、持久化与取消；全局执行 Semaphore(1)，任务字典上限 8。BrowserManager 的 context 槽位默认 2，不代表当前同时执行两个扫描。

链路为：API 校验与所有权 → 入队 → BrowserManager.lease → context/page 与网络守卫 → DOMContentLoaded → 页面稳定性等待 → 按视口、主文档及内部滚动容器采样 → DOM 快照与遮挡探针 → 截图与布局漂移复核 → rules.evaluate → rawRuleHits → Findings 聚合 → SQLite/报告。还包含响应式比较和排版、文案审查。已有 navigation/stability/snapshot/screenshot/rules/merge/summary 等耗时记录，新增 provider 应独立计时。

backend/network_observation.py 仅跟踪请求 pending/quiet 状态；scanner 的 response 监听主要记录 HTTP 失败。尚无完整 CSS 响应体、文件行列与 sourcemap 采集链。不能声称 Stylelint 可立即获得完整源码。HTML 单文件导入可优先提供内联 style，但外部 CSS、跨域、动态样式、CSS-in-JS 需分别标注覆盖。

### BrowserManager 与安全

backend/browser_manager.py:40 的 _launch 开启 chromium_sandbox、GuardedProxy 和网络限制；auto 默认只在显式允许 loopback 且目标为本地时复用共享浏览器。公网任务通常独立进程；HTML 上传强制独立。共享实例有代际、任务数/存活时间轮换与 lease 计数，context 有独立槽位与释放逻辑。

这些是良好的应用级守卫，但源码明确说明不是 OS 安全边界，容器隔离仍未实现。Lighthouse 新开的 Chrome 必须经过同等代理、DNS/重定向及子资源限制；不得只检查起始 URL。仅有 Playwright route 守卫不会自动保护 Lighthouse。禁止公开 CDP 调试端口，任何连接只存在于任务专属网络内。

现有 auth/ownerId 与 main.py get_scan 提供用户级访问控制；Repository 使用 SQLite JSON body，扫描队列为进程内任务。适合本地/小规模服务，不应直接称为完备的多租户 SaaS。正式 SaaS 还需租户配额、公平调度、持久任务队列、worker 崩溃恢复、证据保留策略和进程/容器资源限制。

### 规则格式与 Finding Manager

backend/rules.py:221 的 _finding 通过 RULES/RULE_VERSION 生成普通 dict，没有独立的统一 Finding Pydantic/JSON Schema。字段包括 ruleId/rule_id、ruleVersion、module、category、type、scanId、selector、url、viewport、evidence、suggestion、severity、reliability、confidence、rootCause、fingerprint、status、source、review 等。evidence 含截图、rect、scrollY、sampleScope 与 measured 信息。

rules.evaluate 区分 confirmed/suspected/not-triggered/unknown；后两者通过 coverage 状态矩阵表达，不应生成问题或被解释为合规通过。

backend/finding_manager.py 的 build_findings 保留 raw hits，只保守合并明确相同约束；clipping 组键包含 viewport/selector/causeEvidence，其余键包含 viewport/ruleId/selector/rootCause。当前缺少 engine、frame 和文件位置维度；CSS 同规则不同文件行可能误合并，iframe 中相同 selector 也有碰撞风险。relatedRuleHits 仅拷贝部分字段，新增来源字段还必须传入关联命中证据。

scanner.py:876 将 managedFindings 展示上限设为 200，rawRuleHits 不应丢弃。新引擎结果多，需按来源筛选/分页，避免 a11y/CSS 大量结果挤掉布局发现。active_findings 优先采用 managedFindings；public_scan 又把部分聚合信息直接公开，不能把敏感 raw payload 塞进未受控的公共字段。

## 3. 推荐模块边界与统一契约

建议新增 provider 层，接口约定为 run(input, budget) → {hits, coverage, artifacts, timings, errors}。输入按能力分型为 LivePage、CssSources、ImagePair、TargetURL、ReviewContext；不要给每个 provider 注入完整 ScanManager、数据库或任意文件访问能力。

所有检测命中都先转 CodePilot raw hit，再经 Finding Manager。建议抽出 finding_schema.py（兼容旧 dict 序列化），新增：

- provenance：engine、engineVersion、adapterVersion、originalRuleId、ruleUrl、configHash、runId、rawArtifactRef、rawArtifactHash。
- location：kind=dom/file/page/image；DOM 可有 framePath/targetPath；文件有 sourceId/line/column/endLine/endColumn；截图有 baselineId/diffRef。无法定位 DOM 时 selector=null，不伪造 html 元素或 rect。
- evidence：保留原有字段，新增引擎结构化测量与原始证据引用。CSS 等与视口无关的结果使用明确的全局作用域，不复制成五条视口结果；相应更新消费方。
- 唯一性：来源命名空间 ruleId（axe:…、stylelint:…、lighthouse:…、visual:pixel-diff），fingerprint 含 engine/originalRuleId/目标/必要作用域；不要把引擎版本塞进稳定跨扫描 fingerprint，版本另存。Finding Manager 组键增加来源和 location 身份，跨引擎默认只关联而不合并。

severity 反映影响，reliability 反映证据质量，不能把 Stylelint error 或 axe serious 不加区分映射为 confirmed/high。axe violations 可记录为规则判定成立；页面不稳定/局部不可测时降级并保留覆盖理由；incomplete 为 suspected/待人工复核。passes/inapplicable 记 coverage/原始产物。Lighthouse numeric metrics 和总分记工程指标，只有实际失败 audit 才生成 Finding；manual、error、notApplicable 各自保留，不能一概判失败。

Pixelmatch 的差异存在可以确定，但“这是产品缺陷”默认 suspected；像素减少不等于修复成功。LLM review 只能追加 verdict/model/promptVersion/usage，不修改原始规则判定和 Benchmark 输入；新提出的疑似问题也要经过统一适配并保留模型来源，不能直接升为确定缺陷。

原始 JSON、差异 PNG、配置摘要与版本信息写入任务产物目录，由带所有权校验和清单约束的接口读取。完整原始证据置于受控存储；展示/模型外发使用脱敏副本，保留访问审计与租户级过期策略。不要记录 cookie、Authorization、模型密钥或 HTML 导入临时 token。

## 4. 各引擎运行方案与轻量替代

### axe-core

使用本地固定版本脚本，避免运行时 CDN；在布局证据采集完成且当前 Page 尚未关闭时恢复约定滚动/媒体状态并运行一次，避免在每个滚动样本做全页扫描。第一版每个请求视口最多一次；iframe/shadow target 保留原始路径，不能简单拼成 CSS selector。对跨域 frame 或未测区域报告 coverage gap。DOM 后续发生变化需要新的状态样本，不能假设一次覆盖所有交互状态。

保留 reduced-motion 的实际前后动画观察，axe 不能据此替代它。Lighthouse 的 accessibility 域默认不启用，避免与 axe 重复执行和计数。

轻量替代：限定 axe 的规则/标签范围及扫描状态；若只做现有 motion 测量可零新增依赖，但不能宣称替代完整 a11y。不要为 ARIA、名称、对比度重新自研一套规则。

### Pixelmatch

比较既有截图与用户确认的基线；基线绑定 tenant/project/route/state/viewport/DPR/browser/font/locale/mask 配置。当前 scanner 的 baseline 列表是跨视口布局比较的运行期样本，不是可复用的视觉金标。

固定浏览器、字体、设备参数、时区、测试数据和动画策略；等待字体/页面稳定。尺寸不一致返回不可比原因，不能悄悄缩放；mask 区域不计有效像素分母。保存差异像素数、比例、阈值、掩码与三张图。无基线是未执行，不是零差异。第一版只做离线图像对；后续修复复扫仍由现有 Playwright 执行。

轻量替代：已存在 Pillow 的 ImageChops 做粗筛；它与 Pixelmatch 的抗锯齿/感知比较语义不同，不应混用阈值。若未来迁移 JS 测试框架可考虑 Playwright Test 截图断言，但本项目 Python 扫描器不应因此被替换。

### Stylelint

第一版仅 CSS 字符串/HTML style 块，固定只读配置与规则集合，fix=false；行列映射回原文件/HTML 偏移。优先语法、非法属性和值等 correctness 规则；命名、顺序等团队风格默认不计产品缺陷。SCSS、CSS-in-JS 和 style 属性要有明确解析器与覆盖标记。

后续可从现有 page response 捕获 stylesheet body，按 URL+内容哈希去重；加单文件及总字节限额，不依赖跨域 CSSOM 可读性。不得自行无保护地下载 @import/sourcemap 或加载网页提供的配置路径。用 stdin JSON 调用固定 worker，无 shell 拼接；Node 不读取租户项目的 stylelint.config.js。

轻量替代：若仅需 CSS 语法校验，可采用受限解析器（如 tinycss2）另行验证其许可证；这不是 Stylelint 完整语义规则的替代，不建议据此重写成熟规则。

### Lighthouse

独立可选工程质量任务，默认 performance/best-practices/seo；与现有扫描共享 task/parentScanId 和统一报告，不能接管布局扫描器。推荐专用 worker 启动独立 Chrome，经 GuardedProxy 或等效网络策略，结束后销毁进程与 profile。当前上下文没有现成的认证态交接接口；首版限定公开 URL，登录态支持需另做安全设计。

复用现有 Chrome 技术上可走 CDP/Puppeteer 桥，但会引入导航、缓存、存储、节流、设备参数与租户混用风险，不建议首版修改 BrowserManager 公开共享调试端口。固定 Lighthouse/Chrome/设备/节流配置；多轮性能用中位数和分布比较，不能把单次分数当确定回归。

轻量替代：利用现有 PerformanceObserver 增加导航/资源时序和布局位移观察（已有 layout-shift 采集）；只能报告定义清楚的实验室指标。没有交互与真实用户数据不能声称完整 CWV/INP 或替代 Lighthouse 总审查。

### Qwen-Agent

第一版若只是解释问题与生成建议，现有 HTTPX 调模型工具调用 API 已足够；先建设 provider 接口和受控工具网关，不急于引入框架。需要多轮计划/工具流才启用最小 qwen-agent，禁用 code_interpreter、python_executor、GUI、RAG 及任意 MCP 自动发现。

工具仅允许读取本租户已授权任务、请求配额内复扫、提交候选建议；每次工具调用由服务端重新校验 task 所有权和参数，不能信任模型传来的 tenantId。网页、CSS、报告文字都作为不可信数据；限制调用次数、token、总时限，凭据不进提示词，修复执行另走审核流程。不要把数据库连接、文件系统或 BrowserContext 原样暴露给模型。

## 5. 推荐顺序与拟修改文件

0. 修复/确认现有测试基线，保存当前源码快照；确立 Finding Schema、来源标识、证据存储和 provider 超时/降级协议。
1. axe-core：收益最大、无需额外浏览器，先小集合真实页面验证。
2. Pixelmatch：先离线图像对和基线生命周期，再接现有扫描截图。
3. Stylelint：先源码模式再扩大 URL CSS 捕获，不承诺完整仓库审计。
4. Lighthouse：独立低并发队列，按需深度扫描。
5. Qwen-Agent：先模型建议接口，确有多轮需求再接框架。

| 文件/模块 | 拟修改内容 |
|---|---|
| backend/finding_schema.py（新增） | 统一构造、校验、来源、location 和兼容序列化；不依赖 rules._current 全局可变上下文 |
| backend/providers/{base,axe_provider,stylelint_provider,pixelmatch_provider,lighthouse_provider,review_provider}.py（新增） | 能力适配、预算、覆盖/错误/计时与结果转换；分阶段创建 |
| backend/scanner.py | provider 生命周期钩子、逐视口调用点、raw hit 入库、取消清理；保留 evaluate 与布局链路 |
| backend/finding_manager.py | 来源/location 组键、relatedRuleHits 的来源与证据引用；保留 clipping 合并条件 |
| backend/config.py、scan_settings.py、main.py | 显式开关、白名单、预算、API 校验、任务/产物所有权；新开关默认关闭 |
| backend/storage.py、visual_baselines.py（新增） | 原始产物索引、受控读取、视觉基线确认/版本/租户权限；JSON 大体积证据外置 |
| backend/css_source_collector.py、tool_gateway.py（新增） | CSS 来源/偏移；模型工具授权。分别按阶段引入 |
| backend/browser_manager.py | axe/Pixelmatch/Stylelint 首版无需变更；Lighthouse 优先用独立生命周期，不扩展共享 CDP |
| tools/auditors/package.json、package-lock.json、worker.mjs（新增） | Node 引擎、固定版本、JSON 协议与 worker 错误码；axe 可仅在构建期使用 |
| requirements*.txt | 可选 Qwen 依赖独立锁定；首期 axe 不需新增 Python 库 |
| frontend/js/services/reportService.js、相关报告 UI、backend/chart_summary.py | 来源筛选、文件/页面/图像目标、额外分类、证据状态与截断提示；需核对现有展示分支 |
| tests/test_provider_*.py（新增） | 转换/证据完整性/碰撞/超时/取消/租户权限/不可比状态；真实 axe 浏览器测试 |
| benchmark/run_benchmark.py、scoring.py、root_scoring.py、cases/ | 显式评分类别与引擎配置快照，新能力独立标注和指标 |

不删除、不改写现有几何规则以迎合外部引擎。来源不同但症状相似的项目先建立 related 关系；只有证据证明同一约束时才考虑未来合并。

## 6. 依赖、许可证与商业化

| 项目 | 主许可证 | 商用和分发注意事项 |
|---|---|---|
| axe-core | MPL-2.0 | 允许商业使用。文件级 copyleft，分发原版/修改版库或将其送入客户浏览器时保留许可证并满足相应源码提供义务；不等于要求整个 FastAPI 后端开源。服务端内部执行与外部分发需区分；不要混淆 Deque 商业产品和商标授权 |
| Stylelint | MIT | 允许商业使用和修改；分发时保留版权/许可声明；另审配置包和插件 |
| Lighthouse | Apache-2.0 | 允许商用，保留许可证及适用 NOTICE/修改说明，含专利条款；Chrome 二进制、字体等独立核查 |
| Qwen-Agent | Apache-2.0 | 框架许可不覆盖模型权重、API 服务条款、数据外发授权及额外工具；逐个模型和传递依赖核查 |
| Pixelmatch | ISC | 允许商用并保留版权/许可声明；PNG 解码器单独计入清单 |

依据官方主许可证与 Mozilla FAQ，以上无“商用必须付费”的主项目许可条件；这不是对所有插件、二进制或模型的 blanket 授权。发布时针对实际锁定版本归档 LICENSE/NOTICE/SBOM、完整传递依赖和漏洞扫描结果。本轮未安装五个项目，未进行锁定依赖解析或漏洞数据库扫描，不能声称无 CVE。

当前官方主分支元数据显示 Lighthouse 要求 Node >=22.19；Stylelint 主分支也在升级，不应把主分支版本当成已验证发行组合。选择双方支持的 Node LTS，固定实际发行版本后验证。Qwen-Agent 最小安装仍带 dashscope/openai/pydantic/requests/tiktoken 等依赖；其 GUI extra 固定旧版 Pydantic，可能与现有锁定版本冲突，故不启用 GUI 或 all extras。独立虚拟环境/worker 可控制传递依赖影响。

## 7. 最小可运行集成方案（下一阶段实施规格）

本轮只交付方案，以下不代表已实现 PoC。

最小闭环只纳入 axe，不同时安装五个引擎：

1. 在构建目录锁定 axe-core 发行包，复制带许可证的 axe.min.js，并保存包版本与文件哈希；运行期不联网下载脚本。
2. 增加可选 accessibility-axe 开关与纯函数结果适配器，默认关闭；保持现有 checks 默认值与全部规则不变。
3. 对每个已请求视口，在原有布局采样结束后、Page 关闭前固定页面状态，加载脚本并 await axe.run。无需第二个 browser 或 context。设独立预算，超时后停止该 provider（必要时销毁该页面/context），主布局结果照常保留。
4. 保存完整 AxeResults JSON；逐 violation node 生成标准 hit，保留 target/html/failureSummary/checks/impact/tags/helpUrl 与来源引用；incomplete 单独转换待复核结果，passes 等写 coverage。
5. 与原有 rawRuleHits 一起进入增强后的 Finding Manager；报告可按 source 筛选。无障碍来源不改变几何指标与原始命中。
6. 验收：启用时 ARIA/name 对照页出现预期结果；关闭时旧报告/Benchmark 行为保持；iframe 路径不碰撞；超时和脚本注入失败显示 unknown；没有额外浏览器启动；原始 JSON 可由所有者读取，其他用户读取失败；全部已有回归基线恢复后再放行。

建议初始资源预算：axe 每视口软预算 3 秒；CSS 单文件 1 MiB/任务 5 MiB；视觉比较沿用不超过现有 25M 像素总量级并核算解码内存；Lighthouse 独立并发 1、任务预算 60 秒；模型复核最多 3 次工具调用。数值仅作可配置验收起点，需要用真实页面调优。超限一律记录 incomplete/unknown，不返回“未发现”。

## 8. Benchmark 兼容性与验证结果

benchmark/run_benchmark.py 通过真实产品 API 创建扫描，独立浏览器校验 fixture；会存档报告与证据。scoring.py 的匹配要求 ruleId/target/viewport/reliability 一致，一对一期望匹配，额外命中可能成为 duplicate/FP，unknown 不算检测成功。root_scoring.py 用独立根因标签匹配 relatedRuleHits，不信任预测 rootCauseId，这是必须保留的正确边界。

关键兼容点：run_benchmark.py:656 读取 ruleFindings 做规则评分，:670 使用 report.findings 做根因评分。因此仅保持旧 ruleFindings 不变仍不足以避免新来源污染根因 FP。建议旧布局 suite 明确只纳入当前 CodePilot 布局规则/来源，规则与根因评分统一使用相同范围；混合 suite 则分别报告布局/a11y/CSS/视觉/工程质量，不将未标注外部命中静默当作通过或误报。

旧标注、规则 ID、reliability 和合法轮播/滚动表格/省略号/合法弹层等反例必须保持；外部来源不修改旧标签。新增 axe 阳性/阴性、CSS 文件行列、像素同图/差图/尺寸不符/动态 mask、Lighthouse 稳定环境、LLM mock 工具权限用例。模型不进入确定性 TP/FP；固定输出 mock 验证编排。为每次 run 保存引擎/浏览器/配置哈希，按同机器同负载比较开关前后 p50/p95、RSS、启动次数、超时率和每引擎耗时，不复用历史单次分数作性能承诺。

实际执行记录：

- `python -m pytest -q tests benchmark/tests -m "not browser"`：18 个收集错误；当前解释器 D:\Danaconda3 缺少 FastAPI/Playwright，marker 排除不会阻止模块顶层导入。
- 显式执行 test_rules_v2、test_rule_precision、test_aesthetic_rules、test_design_review、test_phase3_precision 与 benchmark/tests/test_root_scoring：37 passed、17 failed。
- 17 个失败均在 test_design_review.py；已发现明显契约不一致：测试 sample 提供 typography/copyBlocks，analyzer 的 _merge_samples 读取 blocks，导致输入空集合并返回 unknown。需先确认生产采集契约，再修测试或实现；本轮没有修改。
- 未运行真实浏览器、完整 Benchmark 或新项目集成 PoC，也未测耗时。当前结论是源码与官方接口支持的集成可行性，不是生产上线认证。

## 9. 官方依据（查询于 2026-11-06）

- axe-core 接口及 MPL：[仓库](https://github.com/dequelabs/axe-core)、[API](https://github.com/dequelabs/axe-core/blob/develop/doc/API.md)。
- MPL 商业使用与分发边界：[Mozilla FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/)。
- Stylelint code/config/results 接口：[Node API](https://stylelint.io/user-guide/node-api/)、[MIT](https://github.com/stylelint/stylelint/blob/main/LICENSE)、[运行时元数据](https://github.com/stylelint/stylelint/blob/main/package.json)。
- Lighthouse Node/CLI：[仓库](https://github.com/GoogleChrome/lighthouse)、[浏览器交接](https://github.com/GoogleChrome/lighthouse/blob/main/docs/puppeteer.md)、[Apache-2.0](https://github.com/GoogleChrome/lighthouse/blob/main/LICENSE)、[Node 要求](https://github.com/GoogleChrome/lighthouse/blob/main/package.json)。
- Qwen-Agent 最小组件：[仓库](https://github.com/QwenLM/Qwen-Agent)、[依赖与 extras](https://github.com/QwenLM/Qwen-Agent/blob/main/setup.py)、[Apache-2.0](https://github.com/QwenLM/Qwen-Agent/blob/main/LICENSE)。
- Pixelmatch RGBA API、尺寸约束与 ISC：[官方仓库](https://github.com/mapbox/pixelmatch)。

源码主分支与网站会变化；实施时应把以上链接补为所选 tag/commit 永久链接。
