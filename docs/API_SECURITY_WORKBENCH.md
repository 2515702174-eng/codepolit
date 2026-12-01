# 接口与权限安全工作台

工作台统一入口：侧栏「后端与工程审查 → 接口与权限安全」。当前为静态材料审查，不向目标发送请求、不执行提交的代码，也不接受认证身份值。

## 使用流程

1. 登录并选择自己的 active 项目。尚无项目时先创建项目。
2. 粘贴 OpenAPI 3.0.x / 3.1.x JSON。
3. 从 A1–A8 中选择专项，点击“添加一条材料”，按中文字段填写已核对的要求与配置；不必手写 JSON。手机使用专项下拉选择。切换专项保留当前页草稿，离开页面不保留未提交草稿。
4. 「填入格式示例」只演示格式，须用自己已核对的预期策略/配置摘要替换。示例不会自动填入或提交。
5. 创建任务后查看逐项结果、材料冲突证据、缺材料与覆盖限制。刷新可恢复已保存报告；任务历史可分页找回记录。

结构读取默认纳入 UI 创建的任务，专项不默认全选；添加或编辑材料会选中对应专项，仍可取消。至少选择一项。导入包有 checks 时恢复该选择，没有时仅选中包内有材料的专项。仅缺材料的已选检查会明确显示未测。布尔选项默认留空，提交时定位未核对字段，不将空值当作“否”。高级用户可展开“JSON 编辑”，与表单双向同步；非法 JSON 保留原文。格式示例折叠显示，不自动填入或提交。

输入材料全体最多 5 MiB（以服务端设置为准），每个专项数组最多 500 条。method 为大写标准 HTTP 方法，path 为 OpenAPI 路径模板；不允许查询串、片段、未知字段或服务器文件路径。前端校验用于定位问题，服务端严格校验继续作为最终边界。

## 八项专项检查

- A1 / BE-A1-CALLS-001：frontendCalls，每行 method、path。与直接声明的契约操作逐项对照；存在未展开引用导致缺操作无法确定时返回无法判定。不分析动态拼接、具体资源 ID 或源码。
- A2 / BE-A2-AUTH-001：authPolicies，每行 method、path、protected。protected=true 的操作不能声明匿名认证分支，所引用认证方案名称须在 securitySchemes 声明；识别全局继承、操作覆盖和空对象匿名分支。只核对声明，不验证令牌、会话过期或注销，也不做完整 security scheme 语义校验。
- A3 / BE-A3-ACCESS-001：accessPolicies，每行 method、path、allowedRoles、configuredRoles、ownershipRequired、ownershipEnforced、tenantRequired、tenantEnforced。检查配置摘要是否授予额外角色，以及显式要求的对象/租户边界是否缺失。角色按精确名称对照，不展开继承，不验证运行代码。
- A4 / BE-A4-FIELDS-001：fieldPolicies，每行 method、path、direction（request 或 response）、allowedFields。对照 application/json 的直接 object schema 顶层字段；request 排除 readOnly，response 排除 writeOnly。响应对照直接声明的 2xx schema。引用、组合 schema、additionalProperties/patternProperties 等返回无法判定。只核对声明字段，不能据此认定额外输入会被拒绝，或实际响应不会含其他数据。
- A5 / BE-A5-STORAGE-001：storagePolicies，每行 resource、expectedVisibility、configuredVisibility（public/private）、anonymousWriteAllowed、anonymousWriteConfigured。比较预期可见性与匿名写策略，不连接任何存储平台。
- A6 / BE-A6-INPUT-001：inputPolicies，每行 method、path、maxAllowedBytes、configuredMaxBytes、allowedOrigins、configuredOrigins。大小为正整数，configuredMaxBytes=null 明确表示没有配置大小上限；配置超限或来源超出白名单为材料冲突。allowedOrigins 中的 * 表示允许任何来源；其余逐字符串精确对照，不做 URL 抓取或归一化。不能证明服务端真的限制请求，也不替代 CORS/CSRF 或上传安全审计。
- A7 / BE-A7-CALLBACK-001：callbackPolicies，每行 method、path、signatureRequired、signatureVerified、replayProtectionRequired、replayProtectionEnabled、idempotencyRequired、idempotencyEnabled。对照显式要求与配置摘要；不发送回调、验证签名算法或证明事务幂等。
- A8 / BE-A8-AGENT-001：agentPolicies，每行 agentId、allowedTools、grantedTools、isolationRequired、externalContentIsolated、approvalRequired、approvalEnforced。工具名精确匹配，比较额外授权和所需隔离/确认边界。不使用 AI 的项目应取消勾选该项，不伪造无材料通过。

完整机器可读字段格式与每项示例在 `GET /api/backend-review-rules` 的 materialsSchema 与 materialExample。对外请求以 materials 包裹这些数组；旧客户端省略 materials、checks 时仍只做原结构读取。

## 结果解释

pass 表示所选比较在已提交材料的支持范围内一致；fail 表示存在可定位的材料冲突；inconclusive 表示结构不支持或范围不明确；not_tested 表示缺少材料或预算/前序失败导致未执行；error 表示执行器出错。planned 是本任务的所选检查数，不能与长期规划领域数量混用。

报告的可判定比例为 (passed + failed) / planned。全体未测或无法判定时为 null，界面显示 —。适用检查数排除 not_tested，适用性未知单独列出；结果条数随执行逐项增长。单条规则中的未解析材料索引保留在 limitations，即使同规则其他材料已确定存在冲突，也不隐藏该部分限制。

所有静态发现 scope=submitted_materials_only、severity=info、reliability=needs_review，证据绑定任务及材料行索引，不能等同于生产漏洞。配置布尔值由提交者提供，不是 CodePilot 测量值。运行权限、认证生命周期和实际数据响应需在后续源码或受控运行阶段另行验证。

已提交策略摘要与必要契约结构按现有材料保留期保存，默认 7 天，在启动或读取材料时清理过期项；任务报告继续保留。不要填写 token、密码、Cookie、真实个人数据或私钥。不会读取、请求或写入 .env 系列文件。
