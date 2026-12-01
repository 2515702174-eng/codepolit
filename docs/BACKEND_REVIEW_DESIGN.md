# CodePilot 后端审查：分支功能前置设计框架

版本：v0.3，2026-11-11。状态：设计草案，尚未实施。建议功能分支：`codex/backend-review`。

本文用于确定开发边界与验收标准，不代表已经完成产品安全审计。所有数量、阈值与容量均为首轮建议，需通过样例基准验证后调整。

范围扩展研究见 [工程化、新手开发与 vibe coding 审查目录](BACKEND_REVIEW_SCOPE_RESEARCH.md)：结合公开社区讨论和官方依据，补充功能闭环、迁移、异步任务、成本、变更回归及恢复演练等，共 20 个长期审查领域，并列出首版 20 条规则候选。本文原 12 个子类继续作为初始设计；新目录暂作为领域/标签，不直接替换 category 或修改现有接口。实施时逐条确定范围、前提和验收。

## 工作区与项目边界

本框架仅用于 `D:\codepolit` 工作区下的 CodePilot 后端审查功能开发。本任务的文件读取、搜索、修改和验证均限定在该工作区，禁止访问其他文件夹，不读取或复用其他项目材料。工具工作目录必须显式设为该工作区；路径解析、符号链接、目录联接、归档解压和本地引用也不得越过此边界。

不包含其他项目的文本语料分类、模型训练、微调、训练集划分或标注平台。下文的“规则分类”指产品审查项，“测试用例”指验证 CodePilot 检查行为的工程测试。工作区限制不代表已经修改系统级沙箱权限；后续操作仍须逐次遵守本边界。

## 0. 项目落点与关键决策

已核对 README、CONSISTENCY.md 及部分后端实现：当前是原生 HTML/CSS/JS + FastAPI + Playwright + SQLite；已有账号、项目、任务、归属隔离、问题归并与报告机制。网页检查默认只允许 GET/HEAD，已有出站地址保护。当前没有正式 Docker 部署流程。

建议增加独立的“后端审查”业务类型，复用账号、项目归属、任务外壳和报告展示；新增后端专用输入、调度器、证据与规则引擎。不要将后端 API 探测直接塞进浏览器布局扫描器，也不要直接套用元素、视口、selector 的问题归并键。

首版定位：帮助新手和 AI 辅助开发者发现接口、权限、数据一致性及部署配置中的常见错误，并给出可追溯证据。风险分类参考 OWASP API Security Top 10，同时补充工程可靠性；它不是合规认证或完整渗透测试。

三种输入模式分别统计覆盖率：

- 契约审查：用户显式提供 OpenAPI JSON/YAML、权限矩阵、业务规则；不对目标发请求。
- 运行审查：针对用户指定范围的自有测试环境，使用隔离测试账号与夹具数据执行受限请求。
- 源码审查：用户显式选定允许的业务源码、依赖清单、Dockerfile 等；按允许清单解析文本，不执行项目代码、不自动运行安装脚本。首版仅支持 FastAPI，后续再增加 Express、NestJS、Django 等适配器。

严格遵循项目安全规则：禁止读取、搜索、解析 `.env`、`.env.*`，包括 `.env.example`；禁止扫描密钥和凭据文件。配置模板仅使用 `env.example`。源码选择器必须在打开文件之前拦截禁用名称，不先读取再脱敏。本文不创建、修改任何环境文件。

## 1. 核心目标、输入输出、业务规则与判定逻辑

### 1.1 核心目标

1. 看清接口是否能被正确调用：路径、方法、参数、响应、错误与版本一致。
2. 验证“谁能操作谁的什么资源”：身份、角色、对象归属、字段权限与租户隔离。
3. 验证数据写入、重试及并发下是否保持业务约束。
4. 识别缺少超时、资源限制、必要依赖和部署约束的工程风险。
5. 每个结论都有输入来源、预期行为、观察证据和可复测方式；未执行不能等同于安全。

不以代码是否由 AI 生成作为风险依据，不承诺只输入一个 URL 就验证完整权限或数据库一致性。

### 1.2 输入协议

- 必填：projectId、reviewType、inputMode、规则包版本、所选检查项。
- 运行检查另需：baseUrl、目标白名单、接口方法/路径范围、预算、测试环境说明、授权范围记录。
- 契约材料：OpenAPI、接口资源分类、分页和限额约定、对外开放接口清单。
- 权限材料：角色 × 操作 × 对象关系的矩阵；公开接口也必须显式标为 public。
- 业务材料：状态迁移、金额/库存约束、幂等语义、删除语义、第三方回调约束。
- 测试材料：匿名、普通用户 A/B、管理员等测试身份引用；分别属于 A/B 的资源夹具；跨租户检查还需两个测试租户。
- 身份输入只接收短期测试身份的安全引用 authProfileRef；真实 token、密码不进入任务 JSON、报告或日志。首版可在进程内保管，重启后要求重新提供，不持久化凭据。
- 源码输入只接收项目内已批准相对路径；拒绝绝对路径、目录穿越、符号链接逃逸、禁用名称和二进制。源码不导入、不执行，压缩包解析须限制解压大小与文件数。

缺少权限矩阵、角色或测试对象时，对应检查记录 not_tested，并明确缺少什么，不能凭路由名称推断授权策略。

### 1.3 两大审查类别与 12 个子类

产品统一划为两大类，主类别字段使用 reviewGroup，子类字段继续使用 category：

- **接口与权限安全审查（API_SECURITY）**：API-CONTRACT、AUTHN、AUTHZ-FUNCTION、AUTHZ-OBJECT、AUTHZ-FIELD、INPUT、CONFIG、OUTBOUND。关注接口调用正确性、身份、权限和信任边界。
- **数据与运行可靠性审查（DATA_RELIABILITY）**：RESOURCE、DATA、RELIABILITY、OPS。关注数据正确性、并发幂等、资源预算、故障恢复及部署运维。

资源限制虽也有安全意义，主归类固定为 DATA_RELIABILITY；可附安全标签，但同一个 finding 不因跨类展示被重复计数。输入输出、依赖、数据模型、接口契约和测试方案属于两大类共用的开发设计要求。

首轮优先落地接口契约、认证、角色权限、对象归属、字段权限、输入验证六个子类；第二大类先建设任务预算、错误、取消和重启保障，再扩展被测系统的并发写入与事务检查。以下为完整规划，不表示首版全部实现。

每类先实现 2–3 条可验证规则，首轮约 30 条。以下“确认”均以明确业务契约、足够上下文和证据成立为前提。

1. **API 契约与调用一致性（API-CONTRACT）**
   - 常见问题：前端请求路径拼错；方法不匹配；必填参数缺失；字段命名漂移；响应包装不一致；生产地址写成本机地址。
   - 判定：OpenAPI 校验 + 选定前端 service 调用提取 + 测试响应校验。动态拼接路径无法解析时待复核。
   - 不能将一次 404/超时直接判为契约缺陷；可能是版本、网络或测试夹具错误。
2. **身份认证与会话（AUTHN）**
   - 常见问题：只在前端判断登录；过期/注销会话仍能访问；未校验令牌关键声明；Cookie 配置不适合部署场景。
   - 判定：受保护端点的匿名、有效、过期、注销身份对照；源码验证认证链。Cookie 属性需结合 HTTPS、跨站及部署上下文。
   - 公开端点匿名成功属正常；有 JWT 字样不表示验证正确。
3. **功能和角色权限（AUTHZ-FUNCTION）**
   - 常见问题：隐藏管理按钮却没保护接口；普通用户能修改角色；客服权限可以删除管理员。
   - 判定：权限矩阵要求 deny 的角色实际获得业务成功或状态改变。不能只看 HTTP 200；返回业务拒绝、空结果也需识别。
4. **对象归属与租户隔离（AUTHZ-OBJECT）**
   - 常见问题：替换订单/报告 ID 能读他人数据；列表、导出、附件下载忘记 owner/tenant 条件。
   - 判定：用 B 身份访问 A 的已知夹具，检查响应字段、内容指纹或状态变化。测试 ID 由夹具给定，不枚举生产 ID。
5. **字段权限与响应最小化（AUTHZ-FIELD）**
   - 常见问题：直接把请求 JSON 更新 ORM；用户可传 role/ownerId；响应整个用户模型；前端不显示但接口返回内部字段。
   - 判定：受控字段白名单和响应 schema 对照；写入验证仅限已授权测试环境。源码静态命中先报疑似。
6. **输入验证、注入与文件处理（INPUT）**
   - 常见问题：SQL 字符串拼接；shell 拼接；文件路径穿越；只按扩展名信任上传；正文和分页无限制。
   - 判定：首版参数化查询/危险调用的 AST 或数据流规则、边界值和无害错误处理检查；不在普通运行模式执行注入利用或攻击性上传。
7. **跨域、CSRF 与安全配置（CONFIG）**
   - 常见问题：把 CORS 当鉴权；凭据模式任意反射 Origin；Cookie 写操作缺少 CSRF 防护；调试栈暴露。
   - 判定：结合身份传递方式、请求类型和响应策略；仅有 OPTIONS 成功或缺一项响应头不足以确认权限漏洞。
8. **出站访问和外部 API 信任（OUTBOUND）**
   - 常见问题：服务端任意抓取 URL；重定向逃过限制；不验证第三方响应结构；缺超时；回调未验证真实性。
   - 判定：源码配置检查与隔离假服务测试。首版不从公网探测云元数据/内网地址，不向真实第三方发送回调。
9. **资源限制和业务滥用（RESOURCE）**
   - 常见问题：登录、短信、导出不设配额；分页可取百万条；上传无大小限制；每次请求触发昂贵任务。
   - 判定：配置证据、边界请求与明确限额对照；低请求量未触发 429 不等于没有限流。首版不做压测或撞库。
10. **事务、并发与幂等（DATA）**
    - 常见问题：重复提交生成双订单；支付回调重复入账；多表写入半成功；库存检查与扣减不原子；先删文件再删数据库导致不一致。
    - 判定：隔离夹具下重复/并发请求及故障注入，结合业务不变量验证；仅运行状态码不能证明事务正确。
11. **错误、超时与恢复（RELIABILITY）**
    - 常见问题：失败仍返回成功；第三方超时无限等待；无条件重试写请求；异常被吞后显示零问题；取消后仍写回成功。
    - 判定：假服务注入超时、429、5xx、畸形响应和连接中断，核对可观察错误、预算与最终状态。
12. **依赖、容器与审计可运维性（OPS）**
    - 常见问题：依赖未锁定；镜像带私有运行数据；容器 root/privileged；无持久卷；日志输出请求正文；没有迁移和健康检查。
    - 判定：显式提供的清单/Dockerfile/Compose 与声明部署要求对照。镜像扫描为后续隔离服务，不运行用户镜像；不扫描凭据文件。

### 1.4 统一判定体系

规则执行状态与问题证据等级分开：

- outcome：pass / fail / inconclusive / not_tested / error。
- reliability：confirmed / suspected / needs_review，仅用于发现；证据等级不等同于安全概率。
- severity：critical / high / medium / low / info；由影响、可利用前提和数据敏感度决定，不由状态码机械决定。
- 检查顺序：前提满足 → 建立基线 → 最小对照 → 验证业务结果 → 证据脱敏 → 归并 → 输出。
- 只有充分确定性证据才标 confirmed；部分代码片段、单次 500、缺少角色信息只能给线索。
- pass 只代表本规则在已记录输入和范围内通过，不表示整体安全。
- 同一接口同时有认证和对象授权问题时分开保留；相同根因的多次证据可归并，不能跨身份、租户、规则或版本盲目合并。

覆盖率分别列出计划、适用、已执行且可判定、无法判定、未测、执行失败数量，按模式和类别展示。建议主覆盖率 = (pass + fail) / 适用检查数；适用性未知单列，不用排除未知项来美化比例。

权限规则范例：`BE-AUTHZ-OBJECT-001`：已知 A 拥有对象、B 不被授权、A 基线成功、B 身份有效，且 B 获得该对象的受限内容 → confirmed/high。B 返回 404/403 且未发生变更 → 本夹具通过；请求失败、对象不存在或共享规则不明确 → inconclusive。

### 1.5 主动请求边界

默认关闭运行请求，仅做材料审查。开启运行模式时绑定目标、方法、路径、身份、过期时间和预算。

- 即使 GET 也可能触发副作用：显式排除 logout、send、trigger、export-job 等已声明有副作用的操作；按操作契约确认，不能只靠路径猜测。
- POST/PUT/PATCH/DELETE、回调重放、并发写入、失效会话测试仅限明确授权的隔离环境和可清理夹具。
- 每次连接及重定向都复用现有出站保护，不跟随跨范围重定向，不向重定向目标转发身份；拦截 DNS 重绑定、内网/保留地址。
- 自有本地测试服务走单独的精确 host/port allowlist；不将允许本地测试升级为开放整个内网。扫描器控制面、数据卷与宿主服务必须隔离。
- 不自动点击登录、不自动注册真实用户、不发送真实短信、不发起支付或生产数据修改。

## 2. 依赖服务、数据服务、Docker 与环境配置

### 2.1 服务与依赖清单

首版必要：

- FastAPI/Pydantic：任务 API、输入和输出 schema；保留当前原生前端，不引入额外 Web 框架。
- httpx：受控 API 请求适配器；必须让最终连接经过地址保护，不能因改用 httpx 绕过现有代理。禁止默认继承不受控系统代理。
- OpenAPI/JSON Schema 校验器：选型后锁定版本，明确支持 OpenAPI 3.0/3.1 的范围；禁止解析器自动访问远程 `$ref`，本地引用限输入材料范围。
- Python AST：FastAPI 首版静态规则；YAML 仅安全解析，限制 alias/深度/文档大小，不反序列化对象。
- SQLite：任务、覆盖、发现、事件、幂等记录；首版单进程调度。沿用现有连接模式并明确外键、busy timeout、事务与迁移策略。
- 本地文件卷：脱敏证据与材料快照，按 owner/project/task 隔离；身份凭据不落盘。
- pytest + httpx MockTransport/本地假 API：确定性测试；Playwright 仅用于现有 UI 回归，API 模式不依赖浏览器。

可选后续依赖：漏洞情报源只接受显式提交的依赖名称/版本；多进程队列采用 Redis + worker 时再引入，数据库再评估 PostgreSQL。审查判定采用可追溯规则与证据，不引入分类模型或训练服务。

外部服务不可用不阻塞本地确定性规则；有外部数据发送时预先声明目的、字段、保留期，不发送源码/证据的默认全量副本。

### 2.2 数据服务清单

- 应用库：复用当前数据库文件，新增独立表与版本化迁移；不修改现有任务 JSON 语义来伪装后端报告。
- 规则包：版本化只读 JSON/YAML + 解释模板；更新后旧报告仍保留原规则版本。
- 证据文件：只保存必要片段、规范化摘要及校验和，不保存完整认证头、Cookie、个人资料或数据库转储。
- 规则测试数据：版本化 JSON/JSONL 用例与合成 API 夹具，和用户运行数据分离，不自动收集真实报告作为测试输入。
- 测试夹具服务：内存或独立测试 SQLite，固定种子数据，可重建；不得连接真实业务库。
- 元数据目录：权限矩阵、资源关系、接口快照与 schema 版本，均绑定 projectId/sourceRevision。

### 2.3 Docker 交付清单

计划交付 `Dockerfile`、`compose.yaml`、`.dockerignore`、只含非敏感变量名的 `env.example`、健康探针、数据卷说明、备份恢复说明、锁定依赖与镜像构建文档。本阶段仅规划这些文件。

- 使用明确版本并尽量固定 digest 的 Python 基础镜像；Python 版本与项目测试环境一致后锁定。
- 多阶段构建；依赖从锁文件安装。Node 仅用于构建阶段取得既有 axe 资源；API-only 运行配置不安装 Chromium，完整网页扫描配置再安装版本匹配的 Playwright 浏览器和系统依赖。
- 非 root 用户；只读根文件系统；数据目录独立 volume，临时文件走有限额 tmpfs；不挂载 Docker socket、宿主源码或凭据目录，不启用 privileged。
- 首版本机映射 `127.0.0.1:8000:8000`；容器内监听地址可为 0.0.0.0。当前 TrustedHost 配置需显式适配允许访问的域名，不能直接对公网开放。
- API 和执行器即使首版同进程，也设置出站范围和资源上限；后续将执行器分到受限网络容器，控制面无任意目标访问能力。
- 单 Uvicorn worker，防止内存队列和调度器重复运行；CPU、内存、PID、请求大小、日志轮转均设预算。
- liveness 只检查进程；readiness 检查迁移完成、数据库/必要目录可用，不依赖外部目标站点是否在线。
- SQLite 备份使用一致性备份接口或停写快照，不能运行中直接复制单个数据库文件；备份和恢复演练另行验收。
- 构建期不通过 ARG/ENV 写入密钥；如未来确需私有构建依赖，采用构建器 secret mount，但不由 Agent 读取凭据文件。

### 2.4 ignore 清单

用户所说的 ignorance 这里按 `.gitignore` 和 `.dockerignore` 设计：前者控制版本提交，后者控制镜像构建上下文，两者分别核对。

- 两者都排除：`.env`、`.env.*`、私有 `data/`、上传原件、浏览器身份状态、日志、缓存、虚拟环境、运行截图、测试产物、benchmark/results、数据库及其 WAL/SHM、备份、未脱敏证据。
- `.dockerignore` 额外排除：`.git/`、本机 node_modules、编辑器目录、无关嵌套项目、设计原稿和历史归档；测试夹具不进入生产镜像，CI 镜像可单独包含。
- 保留版本提交：后端/前端源码、迁移、规则包、脱敏测试样例、锁文件、Docker 定义、契约 schema、文档、`env.example`。
- Docker 使用显式 COPY 允许路径，避免 `COPY . .`；ignore 只是补充，不替代明确构建输入。
- ignore 验收使用人工构造的空文件/假数据清单和构建上下文清单，不打开任何被禁止的环境文件。修改 ignore 不能自动移除已跟踪文件，不自动改写 Git 历史。

### 2.5 环境变量设计

沿用已有 `CODEPILOT_DATA_DIR`、`CODEPILOT_ALLOW_LOOPBACK`。新增变量统一 `CODEPILOT_BACKEND_REVIEW_` 前缀，以下为建议后缀及默认策略，不代表已实现：

- `ENABLED`：默认关闭，发布时启用。
- `ACTIVE_PROBES_ENABLED`：默认关闭，与单任务授权范围同时满足才可发送请求。
- `TARGET_ALLOWLIST`：默认空；运行请求目标必须匹配。
- `MAX_ACTIVE_TASKS`：建议 1；`MAX_QUEUED_TASKS`：建议 8。
- `REQUEST_TIMEOUT_SECONDS`：建议 10；`TASK_TIMEOUT_SECONDS`：建议 120。
- `MAX_REQUESTS_PER_TASK`：建议 30；`MAX_RPS_PER_TARGET`：建议 1。
- `MAX_RESPONSE_BYTES`：建议 1048576；`MAX_INPUT_BYTES`：建议 5242880。
- `MAX_RETRIES`：建议 2 次额外尝试，计入总预算。
- `RETENTION_DAYS`：建议 7，按数据用途确认后启用自动清理。
- `RULESET_VERSION`：固定规则包版本；未知版本启动失败。
- `LOG_LEVEL`：默认 INFO；不提供“调试时输出身份值”的开关。

由 `os.getenv()` / `os.environ.get()` 读取并校验类型、区间、枚举和跨字段关系；不打印原始配置。错误配置启动即失败，不静默回退到无限额度。当前启动方式不会自动加载环境文件，Docker 由运行平台注入变量。这里没有写入 `.env` 的需求，也不请求查看其内容。

## 3. 数据模型、读写流程与幂等性

### 3.1 核心实体

- `backend_review_tasks`：id、owner_id、project_id、mode、status、schema_version、ruleset_version、policy_snapshot、input_hash、source_revision、created_at、started_at、finished_at、failure_code、lease_version。
- `backend_review_inputs`：id、task_id、kind、safe_storage_ref、content_hash、schema_version、redaction_version。只存允许材料与安全摘要。
- `backend_review_checks`：id、task_id、rule_id、operation_id、identity_alias、fixture_id、outcome、reason_code、duration_ms；每个计划检查都需一条记录。
- `backend_review_findings`：id、task_id、rule_id、rule_version、fingerprint、review_group、category、severity、reliability、title、expected、observed、remediation、workflow_status。
- `backend_review_evidence`：id、finding_id/check_id、kind、safe_ref、sha256、created_at、redaction_version；允许不存在 finding 的失败/通过证据。
- `backend_review_events`：event_id、task_id、sequence、event_type、stage、safe_payload、created_at；任务状态变化和审计事件。
- `backend_review_idempotency`：owner_id、operation、key_digest、request_hash、task_id、expires_at；唯一约束覆盖前三项。
- `backend_review_migrations`：version、applied_at、checksum；可复用项目未来统一迁移工具。

owner_id 必须来自登录会话，不接受客户端指定。任务、证据、取消、导出与历史读取都按 owner/project 权限校验；跨用户对象返回统一 404。角色和权限矩阵是被测系统策略，不可混同 CodePilot 自己的访问权限。

### 3.2 状态和读写路径

任务状态沿用 queued → running → completed / partial / failed / timeout / cancelled。completed 表示执行计划已结束，不代表无问题；有 fail 也可 completed。不可执行的关键检查使任务 partial，覆盖明细记录具体原因。

1. API 校验会话、项目归属、schema、预算、授权范围，规范化输入并计算 request_hash。
2. 在同一事务创建幂等记录、任务、待执行检查与 task.created 事件，提交后返回 202。
3. 调度器从数据库领取任务，以条件更新 queued→running 防止重复领取；内存队列仅作唤醒，不作为唯一事实来源。
4. 每个检查产出脱敏证据、结果与事件。只在短事务中写库，网络等待不能占用数据库写事务。
5. 汇总时事务写入最终状态、覆盖统计和完成事件。终态禁止普通更新改写；取消与结束通过条件更新解决竞争。
6. 证据先写临时文件、校验后原子重命名，再提交引用；定期清理未被引用的孤儿文件，清理失败需可观察。
7. 重启将未完成任务标为 failed/service_restarted，并保留已完成检查；首版不自动重放主动写操作。

### 3.3 幂等与并发规则

- 创建任务需 `Idempotency-Key`，建议保留 24 小时。同一用户、操作、key、相同请求返回原任务；不同请求返回 409。并发重复创建由唯一索引兜底。
- 时间窗内相同输入但不同 key 允许用户主动复测；request_hash 本身不是跨任务去重开关。身份使用非敏感配置版本参与摘要，不使用真实身份值。
- 检查结果唯一键：task_id + rule_id + operation_id + identity_alias + fixture_id + check_variant；重试不重复写 finding。
- finding fingerprint 使用规则版本、规范化 method/path 模板、对象关系/字段位置；任务内唯一。跨任务比较时匹配 fingerprint，保留历史，不覆盖旧证据。
- 取消接口重复调用返回当前状态；取消后执行器停止排新请求，已在途请求结果不得将 cancelled 改为 completed。报告已产生的远端副作用和夹具清理状态。
- CodePilot 创建任务幂等与被测业务写入幂等是两件事。测试订单/回调时使用独立测试业务键；“只执行一次”不能靠重试次数保证，需目标唯一约束和可核对账本。

## 4. 接口契约与调用约束

新增 `/api/backend-reviews`，不破坏现有 `/api/scans` 的布局任务契约。延续当前会话和跨站请求保护，先兼容既有错误包装，再由新接口做版本化结构。

- `POST /api/backend-reviews`：202，创建任务；必需 Idempotency-Key；响应含 taskId、status、schemaVersion、reportUrl。
- `GET /api/backend-reviews/{taskId}`：200，状态、阶段、真实计数、覆盖、警告；未授权/不存在统一 404。
- `GET /api/backend-reviews/{taskId}/report`：200，task、coverage、findings、checkResults、limitations；运行中返回已生成部分并标 isFinal=false。
- `POST /api/backend-reviews/{taskId}/cancel`：200，返回当前状态；不新增一个不兼容的 cancelling 终态。
- `GET /api/backend-reviews?projectId=...&cursor=...&limit=...`：游标分页，limit 建议 1–100。
- `GET /api/backend-reviews/{taskId}/evidence/{evidenceId}`：鉴权后流式输出，不能接受任意文件路径。
- `GET /api/backend-review-rules`：规则元数据、版本、适用模式、必要材料与主动请求要求。
- 材料上传和身份引用管理独立制定契约；复用上传能力前先核对允许文件、大小、存储和归属，不默认复用 HTML 执行导入链路。

创建请求示例（不含凭据）：

```json
{
  "schemaVersion": "1.0",
  "projectId": "proj_demo",
  "inputMode": "runtime",
  "baseUrl": "https://review-target.example",
  "contractRef": "input_openapi_01",
  "policyRef": "policy_01",
  "authProfileRefs": ["auth_user_a", "auth_user_b"],
  "fixtureSetRef": "fixture_01",
  "checks": ["BE-AUTHZ-OBJECT-001"],
  "rulesetVersion": "backend-v1",
  "scope": {
    "methods": ["GET"],
    "pathTemplates": ["/api/orders/{orderId}"],
    "allowWrites": false,
    "authorizationRef": "scope_01"
  },
  "budget": {"maxRequests": 12, "timeoutSeconds": 60}
}
```

authorizationRef 必须指向当前用户确认且未过期的范围记录，不是填写任意字符串就能开放请求。客户端预算只能收紧服务端限制。

新接口错误示例：

```json
{
  "detail": {
    "code": "REVIEW_SCOPE_REQUIRED",
    "message": "运行检查需要有效的目标授权范围",
    "requestId": "req_demo",
    "retryable": false
  }
}
```

状态码：401 未登录；404 对象不存在/无权访问；409 幂等冲突/状态冲突；413 材料过大；415 类型不支持；422 输入/范围无效；429 队列或配额已满；503 必需服务暂不可用。被测接口的 401/403 是检查证据，不等于 CodePilot API 自身错误。

调用约束：仅 JSON 或受限上传格式；拒绝未知字段；时间 UTC ISO8601，界面按用户时区显示；文档限制、路径规范化与代理策略都在请求之前执行；响应按字节流上限读取，压缩后解码也设上限。认证身份只发给匹配的 origin 和路径，HTTPS 验证不关闭。

## 5. 重试、兜底、主日志与变量一致性

### 5.1 重试矩阵

- 可重试：满足只读契约的请求遇到连接失败、408、429、502、503、504，最多额外 2 次，且不能超过任务剩余预算。
- 延迟建议 full jitter：随机取 0 到 min(5s, 0.5s × 2^attempt)；有效 Retry-After 优先。等待超出剩余预算则停止，不忽略目标服务的要求。
- 不重试：401/403/404/422、schema 不匹配、禁止目标、无效身份、业务拒绝。这些可能正是规则需要的证据。
- 写操作默认不重试。只有测试范围允许、目标提供可验证幂等机制且请求使用相同业务 key，才可按专门规则重放；超时后先查询状态，不能假设没成功。
- 规则正在测“重复写入”或“限流”时不叠加通用重试，否则改变实验语义。
- 相同目标连续 3 次基础设施失败后暂停该目标，标记剩余检查 inconclusive；阈值为首轮建议。没有跨任务共享数据库轮询风暴。

### 5.2 兜底策略

- 没 OpenAPI：只做明确输入的配置/源码规则，不猜测全部端点。
- 无测试账号、权限矩阵或归属夹具：权限检查 not_tested，输出补充材料指引。
- 目标不可达：保留材料审查结果，运行检查 inconclusive，任务 partial；绝不报告“0 个漏洞，全部通过”。
- 修复说明模板缺失：保留规则结果和证据，明确说明缺失；不生成无证据结论或因此丢弃真实问题。
- 数据库不可写：停止接受任务并返回 503；执行中的任务停止继续探测，不能丢弃证据后宣称成功。
- 证据无法保存：该检查 error，不能留下 confirmed 且没有可追溯证据。
- 夹具清理失败：保留 cleanup_failed 事件和对象引用，提示人工处理，不自动扩大删除范围。

### 5.3 主日志方案

工程主日志新增 `docs/BACKEND_REVIEW_CHANGELOG.md`，每次迭代记录：日期、分支/提交、设计决策、schema/规则版本、迁移、兼容影响、验证证据、已知限制和回滚步骤。首个开发提交创建；历史决策被替代时追加，不悄悄改写。

运行主日志为结构化 JSONL，字段：timestamp、level、event、requestId、taskId、projectId、stage、ruleId、attempt、durationMs、outcome、reasonCode、rulesetVersion、schemaVersion。ownerId 按最小必要存内部引用，不输出用户名。

日志不记录认证头、Cookie、token、完整查询串、请求/响应正文、个人资料和实际配置值；URL 只记录规范化 origin 与 pathTemplate。必须先脱敏再进入 logger/异常栈/证据存储。脱敏器失败即舍弃原始片段，保留 redaction_failed 标记。

指标包括：排队时间、执行时间、规则可判定率、错误率、覆盖率、重试量、目标 429、证据写入失败、夹具清理失败。任务取消、规则包更新、授权范围变更、报告导出均记录审计事件。

### 5.4 变量和契约一致性

- Python 内部 snake_case；对外 JSON camelCase，使用 Pydantic alias 显式转换；不在业务层混用 task_id/taskId/scanId。
- backend review 内统一 taskId；旧 scanId 继续保留原含义，报告适配层显式转换，不全仓库重命名。
- 规则 ID 用 `BE-类别-子类-编号`，分类码、严重度、状态和原因码由唯一注册表定义；前端通过元数据 API 获取，避免复制多份枚举。
- OpenAPI/schema 为接口事实来源，前端 service 集中适配。每次字段变化同步 schema、调用方、样例、测试、文档与迁移。
- 配置定义集中在后端审查配置模块，每项有类型、范围、默认值、用途、是否敏感；启动导出安全配置摘要，不导出值清单。
- schemaVersion、rulesetVersion、fixtureVersion 分开管理；同名字段不能随版本悄悄改变含义。破坏性变更新增版本或适配器。

## 6. 业务数据库、规则测试用例与验收方案

### 6.1 数据用途

1. 业务数据库：存储任务、归属、检查结果、发现、证据引用、事件和幂等记录，采用第 3 节的模型与事务约束。
2. 规则定义：规则 ID、两级分类、适用模式、执行前提、判定逻辑、严重度及修复模板，随代码版本管理。
3. 测试用例：输入契约、权限矩阵、合成对象关系、受控响应及期望结论，用于验证规则正确性。
4. 隔离测试服务：可重建的假 API 和测试数据库，用于验证权限、写入、并发、重试及失败恢复；不得连接生产数据库。

不按文本数量准备语料。用例数量由具体规则的分支、前提和风险决定，不设置“每类 50/200 条”的文本配额，不进行训练集/验证集划分。

### 6.2 每条规则的最小测试矩阵

每条首版规则至少覆盖以下适用情形；不适用项必须注明理由：

- 缺陷正例：确有问题，应发现，核对规则 ID、严重度、证据与归属。
- 安全反例：行为符合契约，不应误报；包含公开接口、中间件统一鉴权等容易误判的情况。
- 材料不足：缺权限矩阵、身份或对象时应 not_tested/inconclusive，而不是 pass。
- 边界输入：缺失字段、空值、极值、未知字段和超出预算，按契约处理。
- 执行故障：超时、连接失败、畸形响应或证据写入失败，应保留明确错误与覆盖信息。
- 重复执行：相同任务重试不重复写发现；重复创建和取消符合幂等约定。

权限规则还需匿名、有效 A/B 用户、管理员、资源不存在、允许共享、跨租户等适用对照。数据规则还需重复回调、并发更新、部分失败和回滚。先保证每个判定分支有断言，再扩充真实开发中遇到的回归场景。

### 6.3 测试用例 JSON 格式

以下是工程测试描述，由 pytest 适配器装配合成夹具并运行规则；不是模型输入或文本分类标签。固定响应只验证判定逻辑，另需实际假 API 集成测试验证请求发送、身份隔离和内容识别。

```json
{
  "schemaVersion": "1.0",
  "fixtureVersion": "1.0",
  "caseId": "object_access_denied_but_content_returned",
  "reviewGroup": "API_SECURITY",
  "category": "AUTHZ-OBJECT",
  "ruleId": "BE-AUTHZ-OBJECT-001",
  "mode": "runtime",
  "operation": {"method": "GET", "pathTemplate": "/api/orders/{orderId}"},
  "policy": {"allowedRelations": ["owner", "admin"]},
  "fixture": {
    "resourceAlias": "order_a",
    "ownerAlias": "user_a",
    "requesterAlias": "user_b",
    "requesterRole": "user",
    "shared": false
  },
  "observations": [
    {"identityAlias": "user_a", "status": 200, "restrictedContentMatch": true},
    {"identityAlias": "user_b", "status": 200, "restrictedContentMatch": true}
  ],
  "expected": {
    "outcome": "fail",
    "findingCount": 1,
    "severity": "high",
    "reliability": "confirmed"
  }
}
```

测试账号、对象和响应内容均为合成数据，真实身份值不写入用例。每个用例记录对应规则版本；规则修改后同时核对正反例，不能只更新期望值来迁就错误实现。

### 6.4 审查结果 JSON 格式

运行报告的 finding 与测试用例分开定义，必须携带两级分类及证据引用：

```json
{
  "id": "finding_demo",
  "taskId": "task_demo",
  "ruleId": "BE-AUTHZ-OBJECT-001",
  "ruleVersion": "1.0.0",
  "reviewGroup": "API_SECURITY",
  "category": "AUTHZ-OBJECT",
  "severity": "high",
  "reliability": "confirmed",
  "workflowStatus": "open",
  "operation": {"method": "GET", "pathTemplate": "/api/orders/{orderId}"},
  "title": "非所有者读取受限订单",
  "expected": "拒绝非所有者访问",
  "observed": "B 获得 A 的订单受限内容",
  "evidenceRefs": ["ev_baseline", "ev_cross_owner"],
  "limitations": [],
  "schemaVersion": "1.0"
}
```

### 6.5 测试数据维护

- 只维护允许格式的合成夹具、明确授权且完成脱敏的最小复现；不自动导入用户私有代码和运行数据库。
- 输入统一 UTF-8，校验 JSON/schema；保留会影响代码和权限语义的大小写、缩进、调用顺序及对象关系。
- 禁用文件在读取前拒绝；所有路径和本地引用解析后必须仍在工作区内。
- 夹具版本、规则版本、预期行为与错误复现绑定；缺陷/修复成对保留，避免重复拷贝场景。
- 测试前重建隔离数据，测试后清理；失败时记录清理状态，不能扩大删除范围。

### 6.6 测试层次与验收

- 单元：规则前提、正反例、缺上下文、schema、脱敏、路径边界、预算和重试。
- 数据库集成：并发同 key 只建一个任务、不同 body 返回 409、事务回滚、取消竞争、重启处理、证据孤儿清理。
- API 集成：匿名/跨用户访问、他人项目和证据越权、输入限制、分页、错误包装、创建及取消幂等。
- 运行检查：假 API 的 A/B 归属、管理员、字段权限、公开接口、伪成功 200、列表和下载；代理/DNS/重定向不得绕过目标范围。
- 故障注入：429、畸形 JSON、延迟、连接中断、半成功写入、磁盘不可写、数据库忙和清理失败。
- UI 端到端：创建后端任务、缺材料指引、两大类筛选、未测/失败展示、报告证据、取消及刷新恢复，并回归既有网页审查。

验收门槛：

1. 每条已发布规则的适用判定分支均有可复现测试，关键正例和安全反例全部通过。
2. 工作区越界、禁用文件访问、跨用户访问、身份泄漏、超范围请求及未授权写入测试必须全部通过，任一失败阻断发布。
3. 失败、未测、无法判定不能记为通过；覆盖数量与检查明细、报告和 UI 一致。
4. 两大类的筛选与总数来自同一结果集合，同一发现不得重复计数。
5. 每次规则修改复跑相关回归用例，记录实际误报、漏报和限制；未执行的验证不能写为通过。
6. 性能和容量在指定硬件、输入大小及请求预算下测量，不用模型分类指标替代工程验收。

## 7. 分支开发顺序与交付门槛

1. **设计/契约**：确认首版 6 个核心类别及约 15 条规则；固定输入、权限矩阵、状态、原因码与报告 schema。按第 6 节为首版规则列出正例、反例、材料不足、边界和故障测试矩阵。
2. **材料审查 MVP**：任务表/迁移、规则注册表、OpenAPI 校验、FastAPI 静态适配、覆盖输出、创建/查询/取消 API；默认不发送目标请求。
3. **受控只读运行**：目标范围、身份引用、A/B 夹具、出站保护、请求预算、对象/功能权限对照、证据脱敏；测试全部使用假 API。
4. **前端接入**：增加后端审查入口与独立 service；复用历史/报告但保留业务类型，按两大类展示和筛选，明确区分未测与疑似。
5. **可靠性与隔离写测**：先验收取消、重试、重启，再增加幂等/事务检查；写操作必须具备独立夹具和清理方案。
6. **Docker 与评测交付**：锁依赖、构建上下文、数据卷、非 root、健康检查、备份恢复；完成规则回归、接口集成、故障注入及既有功能回归，记录实际验证结果后决定是否开放功能。

开发建议新增 `backend/backend_review/`（models、config、manager、rules、adapters、evidence、policy）、对应 `tests/backend_review/`、`benchmark/backend_review/` 与前端 `backendReviewService.js`。具体拆分以现有模块边界为准，不在设计阶段生成空目录。

完成定义：代码、迁移、契约、规则前提、正反例、错误/取消/重启验证、覆盖展示、ignore/Docker 文件、变量注册表、主日志、已知限制和可执行回滚步骤齐全；现有网页审查不回归。生产发布和多人多进程另行设计，不隐含在首版验收内。

### 本次框架修订记录

2026-11-11，v0.3：增加工程化与社区案例研究入口，明确长期目录和首版候选规则的区别；原数据、接口与安全边界继续有效，未扩大执行权限或引入模型训练。

2026-11-11，v0.2：明确仅限 CodePilot 后端审查；移除此前混入的文本分类、语料配额、训练/微调及训练集划分设计；新增两大审查类别和工作区边界；将第 6 节改为业务数据库、规则测试用例及工程验收。仅修订本文，未变更业务实现。

## 8. 参考依据

- OWASP API Security Top 10 2023：身份、对象/功能/字段授权、资源消耗、敏感业务流、SSRF、配置、资产清单与外部 API 信任。本文增加了项目相关的事务、重试及容器交付要求，不宣称全部源自 Top 10。https://api-security.owasp.org/editions/2023/en/0x11-t10/
- Docker 构建 secret 文档：构建期敏感数据应采用临时 mount，避免持久化进镜像。https://docs.docker.com/build/building/secrets
- Docker 构建上下文与缓存优化：`.dockerignore` 用于排除不需要进入构建上下文的内容。https://docs.docker.com/build/cache/optimize/
- 项目事实来源：README.md、CONSISTENCY.md、backend/README.md，以及本次只读核对的 main.py、storage.py、finding_manager.py、network_observation.py 部分实现。本文不是对整个仓库逐文件审计。
