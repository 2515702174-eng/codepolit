# 数据与运行可靠性工作台 · 0.3.0

入口：「后端与工程审查 → 数据与运行可靠性」，路由 `#/backend-reliability`。与接口与权限安全使用同一任务、取消、归属和报告机制，拥有独立的默认检查选择及分类历史。

2026-11-16 录入调整：页面按“选择项目 → 提供接口文档 → 填写专项”排列。专项默认不全选，点击“添加一条材料”后使用中文表单；字段列表每行一项，嵌套接口或状态迁移可逐项添加。布尔值默认未核对，缺失时定位到具体字段；JSON 高级编辑仍可使用。导入有 checks 时恢复选择，否则只选中包内有材料的专项。手机改用专项下拉选择，避免先滚过全部模块。空契约且无任何专项材料时，页面拒绝创建空任务；服务端原有 API 语义不变。

当前每个领域各有一项可执行的静态材料检查，不表示整个领域已经实现运行验证。所有配置摘要来自提交者；不会连接数据库、执行代码/迁移/容器、安装依赖、重放回调、注入故障或测量真实性能。材料冲突为 info / needs_review，结果不能证明真实运行可靠性。

## 更简便的项目与材料录入

Projects 是项目管理记录，不是源码上传接口。原有方式是名称 + 网站 URL；现在支持两种项目：

- website：网站项目，网址必填，沿用原网址校验与同账号唯一性。
- materials：材料项目，只填名称即可创建，公开 URL 为空，不编造已部署地址。允许同账号有多个未关联网址的材料项目。SQLite 使用内部唯一存储键，既有项目表无需删表或改列。

在两类后端工作台的「快速创建项目」中，粘贴网址可自动以域名命名；或只填项目名建立材料项目。点击「创建并选择」仅保存项目元信息，不扫描或访问网站。原 Projects 表单与项目归属继续有效；材料项目编辑/归档时保留 kind。

「导入 OpenAPI / 材料包」可选择一个最多 5 MiB 的 JSON 文件，不必复制整段内容。支持：

1. 直接 OpenAPI JSON。
2. 包含 openapi、materials、可选 reviewGroup、checks、project 的审查材料包。
3. 仅可靠性材料包：reviewGroup 必须为 DATA_RELIABILITY，提供 materials，可省略 openapi。

project 仅接受 name、url 两个可选字符串；有网址或同名材料项目时可匹配已有项目，否则先确认新建。导入只填充页面，不自动建项目、创建任务或执行检查。未提交草稿仅保留于当前页面内存；导入会替换当前分类的材料草稿。分类不匹配、未知字段、非数组材料及重复/不可用检查选择会拒绝，不静默丢弃另一分类材料。

文件名在读取内容前检查，拒绝 .env 和 .env.*（含大小写变化、.env.json）、非 JSON 和过大文件。没有目录、ZIP、源码项目或任意服务器路径输入；不会跟随材料中的本地或远程引用。这里没有实现整套源码上传或 Git 仓库导入。

最小的仅材料包格式示例（仅演示格式，不代表运行验证）：

```json
{
  "reviewGroup": "DATA_RELIABILITY",
  "project": {"name": "我的后端项目"},
  "checks": ["BE-B4-CONSISTENCY-001"],
  "materials": {
    "consistencyPolicies": [{
      "operation": "create_order",
      "requiredGuarantees": ["atomicWrite", "idempotency"],
      "declaredGuarantees": ["atomicWrite", "idempotency"]
    }]
  }
}
```

UI 默认同时计划结构读取，可取消勾选；导入 checks 时会按材料包的选择恢复（至少选择一项）。无契约时结构读取和 B1 必须标为未测，其他专项继续执行；不生成假的空契约来取得通过。API 客户端可以只选择 B2–B12 的具体检查，无需计划结构读取。A 类继续要求提供 OpenAPI。

## B1–B12 的实际检查

每个材料字段为严格 JSON 数组，最多 500 条。完整字段类型、限额和合成格式示例由 `/api/backend-review-rules` 的 materialsSchema / materialExample 提供。所有必需布尔值必须明确填写 true/false，不用缺省 false 推断安全。

- B1 / workflows：workflow、operations（每步 method/path）。检查所有已声明工作流步骤是否引用契约操作；未展开引用引起的不确定性返回 inconclusive。缺 OpenAPI 为 not_tested。不会测量前端交互、持久化或端到端成功。
- B2 / stateMachines：entity、states、initialState、terminalStates、transitions、requiredTransitions。转换用 fromState/toState。检查重复/未定义状态、必需边缺失，以及声明终态从初态是否可达；允许有意循环，不臆测业务禁止的路径，不推断金额/库存等未提供约束。
- B3 / dataModels：model、requiredConstraints、declaredConstraints、migrationRequired、migrationProvided。约束名称按精确字符串对照，并核对迁移材料是否按要求声明。不会检查 SQL、真实数据库约束或迁移可执行性。
- B4 / consistencyPolicies：operation、requiredGuarantees、declaredGuarantees。保障标识仅支持 atomicWrite、idempotency、concurrencyControl、cacheInvalidation。检查要求集合是否被声明覆盖，不执行事务、并发或缓存验证。
- B5 / recoveryPolicies：dependency、timeoutBudgetMs、configuredTimeoutMs、maxAllowedRetries、configuredRetries、writes、idempotent、retryScope。超时为正整数毫秒，null 表示未配置；retryScope 为 never / before_send / any_failure。只在明确允许任意失败重试且有非幂等写时提示重试冲突；发送前重试不被机械判为写重试漏洞。不会注入故障或推断第三方实际行为。
- B6 / asyncJobs：job、maxAllowedAttempts、configuredAttempts、cancellationRequired、cancellationSupported、cleanupRequired、cleanupConfigured、restartPolicy、idempotent。核对次数、取消和清理要求，以及明确 replay 非幂等任务的策略冲突。restartPolicy 支持 fail / resume / replay，不声称验证了 resume 的正确性。
- B7 / resourceBudgets：resource、unit、maxUnits、configuredMaxUnits、maxCostMicros、configuredCostCapMicros。资源单位为 requests / bytes / items / milliseconds，成本使用同币种的百万分之一单位整数。null 上限表示未设置。只比较限额，不计算真实耗时、吞吐或账单。
- B8 / environmentPolicies：service、requiredVariables、declaredVariables、supportedPlatforms、configuredPlatforms。变量列表只接受标识符名称，拒绝 NAME=value；不接受值对象。平台为 linux / windows / macos。不会读取任何环境文件或系统配置值，也不能证明平台实际可运行。
- B9 / supplyChainPolicies：packageManager、lockfileRequired、lockfileProvided、integrityCheckRequired、integrityCheckConfigured。对照锁文件与安装完整性校验声明，不读取或验证真实锁文件，不安装依赖，也不执行漏洞情报扫描。
- B10 / deploymentPolicies：deployment、nonRootRequired、runAsRoot、persistenceRequired、persistenceConfigured、backupRequired、backupConfigured、rollbackRequired、rollbackConfigured。对照要求与配置摘要，不解析 Dockerfile、不运行镜像、不证明备份可恢复或回滚成功。
- B11 / observabilityPolicies：service、requiredEventFields、configuredEventFields、forbiddenLogFields、configuredLogFields、retentionLimitDays、configuredRetentionDays。检查事件字段缺失、声明中禁止字段交集和日志保留期。字段名精确匹配；null 保留期表示未设上限。不读取日志、不扫描凭据、不证明日志正文已脱敏。
- B12 / regressionPolicies：change、affectedAreas、regressionAreas、requiredTestKinds、configuredTestKinds。按显式标识符对照受影响范围及回归/测试类型声明，不能据此判断测试有效或已经执行通过。

## 分类、版本与兼容性

任务新增 reviewGroup，取 API_SECURITY 或 DATA_RELIABILITY；未显式传入时由专项检查推导，旧结构读取请求默认 API_SECURITY。同一任务不混选 A/B 专项，指定分类与检查不一致时 422。结构读取可作为两类共用材料检查。

历史支持 `GET /api/backend-reviews?reviewGroup=DATA_RELIABILITY`，仍按归属、projectId 和游标校验。旧任务缺 reviewGroup 时按 API_SECURITY 展示；旧报告不重算。跨用户项目与任务维持 404。

schemaVersion 1.2、rulesetVersion 0.3.0，fixtureVersion 仍为 null。无破坏性迁移，不删除已有扫描或用户数据。任务、输入、报告和事件的保留/重启/取消语义继续沿用现有框架。

## 图标

两个分类、A/B 二十个模块、模块编辑标题与逐项报告使用 `ui.icon()` 的 Calibration 图标库：24×24 网格、1.75px 描边、圆端点、单色语义图形。工作台导航中的 Projects、网页/设计/图片审查也复用同一来源。预览见 frontend/icon-preview.html。没有加载第三方图标字体或增加栅格图标依赖。
