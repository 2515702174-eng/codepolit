# 后端使用与接口

# 后端审查 0.3.0 / 项目便利录入

新增 reviewGroup=DATA_RELIABILITY 和 B1–B12 专项检查，`GET /api/backend-reviews` 支持 reviewGroup 筛选。目录共 21 条 available 静态检查（结构读取 + A 类 8 项 + B 类 12 项）；这是实现的检查数量，不是已完整验证的领域数。任务 schemaVersion 1.2、规则包 0.3.0，旧报告不变。

`POST /api/backend-reviews` 在可靠性分类下允许省略 openapi；B2–B12 独立运行，结构读取/B1 依赖契约时返回 not_tested。API_SECURITY 仍要求 openapi。分类可从所选专项推导，混选 A/B 或显式分类不一致返回 422。`materials` 新增 workflows、stateMachines、dataModels、consistencyPolicies、recoveryPolicies、asyncJobs、resourceBudgets、environmentPolicies、supplyChainPolicies、deploymentPolicies、observabilityPolicies、regressionPolicies。

`POST /api/projects` 增加 kind=website/materials，默认 website 兼容旧客户端；materials 可不传 url，website 仍须有效 URL。无 URL 项目使用内部唯一存储键，公开 url 为空，支持多个材料项目。所有归属与写保护继续有效，不提供源码上传。JSON 导入在客户端先检查文件名/大小，再填充草稿；真正提交仍经过服务端类型、预算和归属校验。

以下为旧版本记录；最新能力和限制以本节及 [工作台说明](../docs/DATA_RELIABILITY_WORKBENCH.md) 为准。

API 与现有前端同源运行，启动方式见项目根 README。Python 3.13 + FastAPI + Playwright 已在 Codepilot 环境中验证。本版本不使用模型或 API 密钥。

## 接口

- GET `/api/health`：运行版本、真实模式和是否启用回环。
- POST `/api/scans`：创建真实浏览器任务，返回 202 与任务对象。
- GET `/api/scans/{id}`：状态、阶段、进度、覆盖和警告。
- POST `/api/scans/{id}/cancel`：取消等待或执行中的任务；终态任务保持终态。
- GET `/api/scans/{id}/report`：`{scan, findings}`。
- GET `/api/scans/{id}/screenshots/{filename}`：已记录的 PNG 截图。
- GET `/api/history`：`{items: [...]}`，最近 100 条记录。
- GET `/openapi.json`：完整字段定义。

创建请求示例：

```json
{"url":"https://example.com/","viewports":["desktop-1440","mobile-390"],"checks":["layout-overflow","element-out-of-bounds","occlusion","responsive-anomaly"]}
```

POST 请求需 `Content-Type: application/json` 与 `X-CodePilot: layout-inspector`。浏览器请求的 Origin 必须与工作台一致。此头用于限制跨站触发，不是身份认证密钥；应用仍须只在本机运行。错误以 `{detail: ...}` 返回；422 为字段或 URL 不受支持，429 为队列满，404 为任务/截图不存在。

## 任务与报告

状态：queued、running、completed、partial、failed、timeout、cancelled。进度来自实际阶段，不表示精确剩余时间；单进程同时执行一个任务，最多八个活跃/排队任务，单任务总执行上限 90 秒。勿启用多个 Uvicorn worker；重启不续跑旧浏览器进程。

发现包含 type、severity、selector、viewport、evidence、suggestion、source、heuristic。evidence 含几何坐标、采样滚动位置及截图 URL。全部检测结果来自实际 DOM 采样，建议为规则文案；规则评分不能当成正确概率。无发现、执行失败、超时、取消各自有独立状态。

每个视口在独立 context 中加载页面，不共享登录态。页面不提供 HTTP HTML 内容、导航超时或截图失败时，该视口失败；其他已完成视口仍保留证据。部分资源被安全策略阻止时可能影响视觉结果，应结合 warnings 复核。

## 配置

- `CODEPILOT_DATA_DIR`：本地存储目录，默认仓库 data。
- `CODEPILOT_ALLOW_LOOPBACK=1`：显式允许检查本机页面，默认关闭。
- `CODEPILOT_BROWSER_CHANNEL=chrome`：使用已安装 Chrome；默认先尝试 Playwright Chromium，再检测 Windows 标准 Chrome 路径。

截图只通过任务 ID 与固定文件名规则读取，不能传入任意服务器路径。SQLite 参数化查询。前端用文本转义显示目标页面证据。当前存储没有自动过期删除，不能用作多用户生产平台。

第5–8项增加 Browser 生命周期、DOM三级采样和多证据稳定等待；默认配置、隔离边界、报告新字段和待执行复跑命令见 [phase1-retest-guide.md](../docs/phase1-retest-guide.md)。独立进程和 Context 均不是容器隔离；本轮未执行测试。
# 后端契约审查 API（0.1.0）

新增独立 namespace，沿用登录 Cookie、同源检查和 `X-CodePilot: layout-inspector` 写保护。

- `GET /api/backend-review-rules`：两大组、12 个 category、20 个 domain；可用性与任务 outcome 分开。
- `POST /api/backend-reviews`：202；必填 `Idempotency-Key`（1–128 位字母/数字/下划线/连字符）。JSON 为 `projectId`、`openapi` 对象、可选 `businessNotes`、`inputMode=contract`、`checks=["BE-CONTRACT-READ-001"]`；拒绝未知字段和未实现选项。
- `GET /api/backend-reviews?projectId=…&cursor=…&limit=20`：当前账号历史，按创建时间降序；nextCursor 用于继续取页。
- `GET /api/backend-reviews/{taskId}` 和 `/report`：真实状态、isFinal、接口清单、检查结果和覆盖限制；处理中也可读取。
- `POST /api/backend-reviews/{taskId}/cancel`：幂等取消；终态保持原结果。

422 为材料/参数不支持，409 为幂等冲突或项目归档，429 为队列满，跨用户对象统一 404。错误返回 detail、errorCode、requestId，响应头包含 X-Request-ID；不回显材料。鉴权失败沿用既有 401/403 语义。

无外部请求、无证据文件接口、无漏洞检测规则。结构读取 pass 只说明支持范围内结构可处理。所有引用不展开，callbacks/webhooks 不解析，未实现完整 OpenAPI 语义校验。仅保存结构快照，不持久化认证配置、示例值、服务地址或业务说明正文。接口路径为用户提交的模板，提交前仍须移除路径中的个人数据。
# 接口与权限安全扩展（0.2.0）

既有 `/api/backend-reviews` 输入新增可选 `materials`，包含 frontendCalls、authPolicies、accessPolicies、fieldPolicies、storagePolicies、inputPolicies、callbackPolicies、agentPolicies 八个数组。`checks` 可选择目录中 1–9 个 available 规则，默认仍为原结构读取规则，保持旧调用兼容。拒绝重复检查、未知字段和不符合类型/限额的策略材料。

`GET /api/backend-review-rules` 提供 requiredMaterials、materialExample、materialsSchema 以及规则的实际边界。所有示例为合成格式示例，不自动提交。任务 schemaVersion 1.1、rulesetVersion 0.2.0；旧报告不重算。

材料缺失为 not_tested，未支持结构为 inconclusive；存在可定位材料冲突为 fail，并生成 severity=info / reliability=needs_review 的结构化发现，不标记为已验证漏洞。逐项保存结果，覆盖分母为任务所选计划数，不因缺材料而显示完整覆盖。详见 [材料说明](../docs/API_SECURITY_WORKBENCH.md)。下方 0.1.0 章节保留为初版说明；能力、输入与存储范围以本节及 0.2.0 文档为准。
