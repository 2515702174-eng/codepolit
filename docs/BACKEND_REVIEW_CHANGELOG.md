# 后端与工程审查交付记录

## 2026-11-11 · 数据与运行可靠性工作台 0.3.0

新增独立 DATA_RELIABILITY 分类、B1–B12 各一条真实静态材料规则、12 种严格材料格式与示例。规则检查工作流引用、状态图、数据约束/迁移、事务保障、超时重试、任务生命周期、配额成本、变量名/平台、供应链声明、部署恢复、审计/日志及变更回归声明。全部为提交材料的对照，未执行被测系统。

新增任务 reviewGroup、按分类过滤的独立历史；保留旧任务/API 与 A1–A8 流程。schemaVersion 1.2 / rulesetVersion 0.3.0，不改表结构，不覆盖旧报告。跨分类检查或显式分类不一致拒绝创建。

便利入口：工作台中粘贴网址创建项目并自动命名，或仅填写名称创建 materials 项目（公开 URL 为空）；JSON 文件可导入 OpenAPI 或当前分类材料包，导入只填充草稿，用户确认后才创建任务。B2–B12 可无 OpenAPI 执行，不制造空契约；结构读取/B1 缺契约明确未测。文件名、类型及大小在内容读取前拦截，不遍历目录或接收任意服务器路径。

新增共享 Calibration 语义图标：分类、20 个模块、编辑标题、逐项报告和主要工作台导航统一 24px/1.75px 线条；更新图标预览与规范。沿用 data-terminal 方向与既有品牌，未使用图标彩色方块或虚构统计。

首轮整合验收 118 passed（含 A/B 新旧浏览器及相关 API、安全、账号、项目、个人中心）；之后补充材料项目和无契约材料审查，最终结果另行追加。测试数据均为合成数据，数据库和截图在忽略的 test-results；未访问实际 data、环境文件或第三方目标。Docker 交付仍未构建验证，未提交、推送或部署。

最终整合验收命令：`python -m pytest tests/test_backend_review.py tests/test_backend_review_static.py tests/test_backend_review_reliability.py tests/test_backend_review_browser.py tests/test_backend_review_reliability_browser.py tests/test_projects.py tests/test_auth.py tests/test_api.py tests/test_security.py tests/test_user_center.py -q --run-browser --basetemp=test-results/reliability-final`，119 passed，1 个既有 Starlette/httpx 弃用警告。覆盖12条正反例与状态机/重试边界、缺材料/契约、仅材料项目的多记录唯一性、归属/幂等/分类历史、旧功能回归。Chrome 还验证仅名称建项目、网址自动命名、JSON 导入、分类/未知材料校验、文件名与大小拒绝前不读内容、13项报告及刷新恢复、A/B历史分开和图标 registry。1440/768/375px 无横向溢出；截图位于 test-results/reliability-ui。未对真实运行环境、部署镜像或数据库迁移进行验证。

后续补验：Projects 中材料项目的编辑、归档、恢复与项目接口 4 passed；框架/可靠性/项目及新增旧版幂等重试兼容用例 63 passed。兼容逻辑只针对已保存为 0.1.0/0.2.0 的任务，在未添加 B 材料时接受旧版本规范化摘要；更改请求仍为 409，不重建旧任务。

UI 导入 checks 后准确恢复结构读取及专项选择，不强行添加未选择的检查；至少选择一项。仅材料包可只计划 B4 等独立检查，既不编造 OpenAPI，也不添加虚假的未测记录。工作台布局检查 1440/768/375px 为 0 FAIL / 0 WARN（保留已说明的实际手机抽屉阴影、品牌文字色和独立导航高度例外）；静态 lint 0 FAIL，保留上下文眉题和 JSON/对齐计数等宽字体 WARN。页面延续上一版设计方向与色板。

交付前最终复跑：沿用上述整合测试集合，`--basetemp=test-results/reliability-delivery`，121 passed，1 个既有弃用警告，耗时约 42 秒。包括升级幂等兼容、单专项材料包准确恢复选择、材料项目 CRUD 及无契约流程。新增 JS 语法检查与已跟踪修改的 whitespace 检查通过。所有版本记录中的较早结果保留供追溯，以本次复跑为最新结果。

使用说明与逐项边界见 [DATA_RELIABILITY_WORKBENCH.md](DATA_RELIABILITY_WORKBENCH.md)。回滚时仅撤回本轮 B 规则、材料格式、分类/UI 与项目类型增量，保留旧表和用户原有修改；不执行全仓库 reset，不删除 data。已存 materials 项目应先导出/保留其元数据，不能用旧版本空 URL 表单强行覆盖。

---

## 2026-11-11 · 接口与权限安全工作台 0.2.0

最新版本优先于下方保留的 0.1.0 历史记录。schemaVersion 1.1 / rulesetVersion 0.2.0；不更改旧报告，不新增表或破坏性迁移。

新增统一 A1–A8 工作台、八个材料编辑模块、检查选择、实时材料就绪提示、按需填入的合成格式示例、独立历史页和多检查报告。继续复用账号、项目、路由与原生样式，材料草稿只存在当前页面内存，不写 localStorage 或日志。离开页面丢弃未提交内容，创建后按既有保留策略保存必要摘要。

新增 8 条静态规则及严格的策略材料输入模型；目录提供材料 JSON Schema。任务从单规则执行扩展为逐条注册运行、逐项持久化；取消/终态守卫仍生效；单项错误不会伪装通过，也不阻止预算内其他检查记录结果。过期材料、预算耗尽、执行失败分别有原因码。发现仅定位提交材料的冲突，默认需人工复核、info，不推断真实运行漏洞。

结构快照新增最低限度的 security 声明、方案名称、直接 schema 字段名/读写标志及强类型策略摘要。继续丢弃服务器地址、认证方案全文、示例值和业务说明正文；不接收身份值、任意文件路径、上传源码或网络执行参数。保存预期/配置策略是本轮实际新增的材料保留范围。

验证：整合测试 `tests/test_backend_review.py tests/test_backend_review_static.py tests/test_backend_review_browser.py tests/test_api.py tests/test_security.py tests/test_user_center.py tests/test_projects.py tests/test_auth.py --run-browser`，68 passed，1 个既有 Starlette/httpx 弃用警告。包括八条规则正反例、缺材料、未知 schema/security、跨账号、幂等和分页、旧账号与项目/API/安全/个人中心兼容；Chrome 中验证草稿切换、报告/刷新/历史、九项执行与一项冲突，1440/768/375px 无横向溢出。最终局部修改的复跑结果追加在下方。

UI 使用 design-taste-frontend 的 data-terminal 方向，seed 1456554793，保留项目配色与字体；以 A1–A8 材料索引和薄线选中状态组织页面，无虚构统计。样例只在用户点击后进入编辑器。静态 lint 0 FAIL；眉题为项目/模块上下文导航，等宽文本用于 JSON 与可对齐计数，保留这些 WARN 有明确用途。页面截图与渲染快照位于 test-results/backend-review-ui。

尚未实现：源码提取/数据流分析、权限代码验证、短期身份与 A/B 资源夹具、会话失效测试、外部 API/存储访问、支付或回调重放、模型/工具执行。A2/A3/A5/A6/A7/A8 中的配置摘要来自提交者，尚未证实与实际代码/部署一致。A4 仅对照直接声明的顶层字段，不证明未声明字段被拒绝。Docker 仍未构建验证；未扩大原网页扫描默认能力。

回滚：只移除新增静态规则、materials 模型与工作台增量，并保留原结构读取 runner；恢复前先停服务并按 SQLite 一致性方式备份。新增 JSON 字段可留存，无需删表、清空 data 或还原用户其他改动。下一批应先实现明确选定源码中的认证/权限声明提取，随后再设计受控运行执行器，不能根据当前配置布尔值声称运行测试通过。

材料契约与具体规则边界见 [API_SECURITY_WORKBENCH.md](API_SECURITY_WORKBENCH.md)。

最终局部验收：42 passed（框架、专项正反例及 Chrome 流程），包括新增的多检查执行异常后继续、预算耗尽后 not_tested、运行中取消保留已完成检查且不再调度后续检查。JS 语法检查和修改文件 whitespace 检查通过。真实浏览器布局检查覆盖 1440/768/375px，0 FAIL / 0 WARN，显式保留三项合理例外：既有手机抽屉是真实浮层，其阴影不属于面板阴影；浅纸色文字为既有品牌色；模块导航与编辑器是独立对象，不要求底边等高。较强面板边界已调淡。静态快照仅包含本地合成账号下的渲染 DOM 与样式，不包含 Cookie 或其他身份材料。

---

2026-11-11 · schemaVersion 1.0 · rulesetVersion 0.1.0 · fixtureVersion null（无运行夹具）

## 实际能力与入口

启动原有单 worker 应用并登录，侧栏进入“后端与工程审查”（`#/backend-review`）。选择自己已创建的 active 项目，粘贴 OpenAPI JSON，可填写业务说明，提交后跳转任务报告；可取消，刷新恢复，独立历史可翻页。业务说明首版仅接收，不执行分析、不保存正文。

真实闭环：限额输入校验 → 结构快照入库 → queued → 单执行器条件领取 → running → completed / partial / failed / timeout / cancelled → 持久化报告与事件。completed 表示计划完成，不表示目标安全。材料过期为 not_tested；执行异常为 error。未执行时比例 null，绝不默认 100%。

唯一 available 检查为 BE-CONTRACT-READ-001：OpenAPI 3.0.x / 3.1.x 的结构读取与支持范围校验、直接 paths 下标准 HTTP 方法清单。最多 5 MiB、64 层和 10,000 个直接操作。所有 $ref 不展开，不加载文件或网络；引用、callbacks、webhooks 的限制进入报告。不是完整 OpenAPI 校验器，不对缺失权限策略作漏洞推断。findings 为空。

20 个长期领域是目录，不是 20 条已实现检查。category 延续原有 12 项，domainId 为 A1–A8/B1–B12；B8 的工程环境主题映射 OPS，以保持 category 所属分组固定。A1 仅材料读取可用，安全仍未验证。其余领域 planned；runtime/source 模式 disabled，提交时拒绝。权限、事务、源码、运行探测均留待后续。

## 文件、迁移与存储

- backend/backend_review：输入契约、配置、目录、适配、runner 注册表、独立存储、调度与路由。
- backend/main.py：只增量安装路由与生命周期，不改网页扫描器规则。
- frontend/js/services/backendReviewService.js 与 pages/backendReview.js：真实 API 闭环，原生页面及既有样式；router/index 增加入口。离开/隐藏停止轮询，旧响应不覆盖新页面。
- tests/test_backend_review.py、test_backend_review_browser.py：合成材料和临时数据库。
- Dockerfile、compose.yaml、.dockerignore、CONSISTENCY.md 及接口说明。

复用 scans.sqlite3，新增 backend_reviews、backend_review_materials、backend_review_idempotency、backend_review_events、backend_review_migrations。幂等迁移版本 1；同账号同 key 同请求返回原任务，不同请求冲突，事务和唯一约束覆盖并发。结构快照仅保留操作模板与引用计数等必要元数据，不保存认证值、示例值和业务说明全文。任务报告与检查结果/findings 作为独立任务 body 原子保存；事件仅记录 requestId/taskId/stage/status/outcome/reasonCode。未产生文件证据。

重启将该模块 queued/running 标记 failed/service_restarted，保留已有结果，不自动重放。普通完成不能覆盖取消或其他终态。旧扫描启动处理保持独立。项目删除后报告仍按任务 owner 保留，已删除项目不能新建任务。

## 实际配置

仅从进程环境读取，前缀 CODEPILOT_BACKEND_REVIEW_：

- MAX_INPUT_BYTES：默认 5242880，可配 1024–5242880。
- MAX_QUEUED_TASKS：默认 8，可配 1–100；单执行器，额外允许 1 个活动位置。
- TASK_TIMEOUT_SECONDS：默认 120，可配 1–120，执行检查点限制。
- RETENTION_DAYS：默认 7，可配 1–30；启动及执行读取材料时清理过期快照，非精确定时擦除，报告长期保留。

非法配置阻止启动；主动请求没有开关，运行/源码模式始终拒绝。未创建任何环境文件。原 CODEPILOT_DATA_DIR 继续决定数据库位置。

## 验证与限制

使用原有 Codepilot Conda Python；系统默认 Python 缺 FastAPI，工作区 .test-deps 二进制不匹配，未修改这些环境。沙箱内 socketpair 初始化阻塞，申请沙箱外执行后测试成功。

第一轮 API/项目/账号回归 15 passed。第二轮加入 Chrome 本地浏览器闭环，共 16 passed：无效 JSON、提交、真实报告、刷新、历史、项目页面回归；375px/1440px 无横向溢出。截图位于 test-results/backend-review-ui。新增并发幂等/分页/安全快照测试及更多回归结果在末尾记录。

最终回归命令：`python -m pytest tests/test_backend_review.py tests/test_api.py tests/test_security.py tests/test_user_center.py -q --basetemp=test-results/backend-review-regression`，35 passed，1 个既有 Starlette/httpx 弃用警告。覆盖并发同 key、跨账号任务/报告/取消/项目隔离、错误/缺材料、重启、终态保护、分页、限额及结构快照不留敏感示例。浏览器命令为 `python -m pytest tests/test_backend_review.py tests/test_backend_review_browser.py tests/test_projects.py tests/test_auth.py -q --run-browser --basetemp=test-results/backend-review-final`（上述 16 passed）。执行时均使用已有 Conda 环境 Python。

Docker 为完整应用定义，显式 COPY，Node 阶段安装 axe，Python 阶段安装配套 Chromium，非 root、单 worker、独立卷、健康检查、本机端口、限资源、只读根与 tmpfs。未运行镜像构建或容器验收，属于“已定义、未验证”；Chromium sandbox 与宿主容器策略兼容性仍需实际验证。不提供移除原网页浏览器依赖的 API-only 镜像，避免破坏旧功能。健康检查为应用存活检查，尚无独立数据库 readiness 探针。

本轮保留工作区原有未提交改动，未切分支、未提交、推送或部署。未访问真实 data、未发起目标请求。尚未完成整个旧浏览器套件及全部规则回归，不声称生产可部署。

## 回滚与下一条规则

回滚需仅移除本轮 backend_review 路由与生命周期、前端入口及新增模块，不还原用户先前修改。先停止单 worker，用 SQLite 一致性备份方式备份数据；保留新增表不会影响旧扫描，不需要删除或迁移私有 data。重启旧应用即可继续旧业务。不得对整个工作区 git reset。

建议下一条：明确权限矩阵与契约 operation 对照规则；须先定义可提交的 public/受保护操作声明、正反例、缺材料时 not_tested、引用无法解析时 inconclusive，并继续禁止由路由名称推断权限漏洞。待材料规则稳定再独立实现受控运行执行器。
