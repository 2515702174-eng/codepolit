# 用户中心实现与验收记录

日期：2026-11-09。原生 HTML/CSS/JS、Hash 路由、SQLite、scrypt 和数据库 Cookie 会话均保留。未提交或部署，未读取环境配置文件，未发送网页或截图到模型。

## 选型

- Tabler（MIT）：参考设置页的侧边子导航、个人资料分组、头像与危险操作分离的交互；未复制代码、图标或 CSS，不新增 Bootstrap。官方源码与依赖：https://github.com/tabler/tabler 、https://github.com/tabler/tabler/blob/dev/package.json 。发布仍活跃：https://github.com/tabler/tabler/releases 。其 Bootstrap/Sass 全量样式与现有 token 不兼容，因此仅参考交互。
- FastAPI Users（MIT）：核对官方 https://github.com/fastapi-users/fastapi-users/blob/master/pyproject.toml 与 LICENSE，依赖 pwdlib、JWT、multipart 等，已进入维护模式：https://github.com/fastapi-users/fastapi-users/discussions/1543 。现有 scrypt 格式、用户名身份与数据库会话需要定制适配，替换收益不足，本轮不依赖、不移植。
- 无新增运行时依赖，无第三方源码移植，因此无新增第三方版权正文或 NOTICE 义务；已有许可证保留不动。测试使用原 requirements 的依赖，隔离安装到被忽略的 .test-deps。

## 真实功能与关键文件

- backend/auth.py：增量可重复迁移 users.email/nickname/bio、sessions.id/created/last_active；保留旧 hash 与 Cookie，邮箱唯一索引；新邮箱及旧用户名登录。
- backend/user_center.py：会话确定账户；资料、重新验证密码后变更邮箱、密码轮换及撤销其他会话、会话管理、头像、用量、AI 目录和偏好、受控连接测试、通知已读、全量数据列表与批量删除。
- backend/storage.py：usage_ledger 与 notifications 表。每个任务 ID 仅计一次，状态更新不新增用量；删除报告不删账本。迁移回填所有现存扫描，不使用最近 100 条窗口。迁移前删除的记录无法恢复。月份以 UTC 计；失败包括 timeout，partial 独立展示，取消、进行中独立展示。
- 头像以服务端解码重编码后的 PNG BLOB 保存，无用户可控文件名或路径；最大 2 MiB / 1600 万像素，输出最大 256×256；仅账户自己的头像接口可读取。
- frontend/js/pages/userCenter.js、frontend/js/pages/account.js、frontend/index.html、frontend/css/pages.css：统一入口和七个可直接访问的子页，例如 #/account?section=ai。局部样式复用深色、青色和按钮 token；手机端换行子导航；保存中、未保存、失败、空状态可见。数据删除采用页面内确认；导出复用原 JSON 报告。
- backend/main.py：扩展邮箱身份与挂载账户接口；现有扫描、规则、Finding、Benchmark 未替换。

## AI 边界及外部依赖

首版仅 OpenAI 固定 HTTPS 主机；不接受自定义 URL 或用户密钥，不存 BYOK。凭据只从部署进程环境读取，API 仅返回是否配置。目录只提供部署端明确设置的模型，文本/视觉/工具能力均为未知。连接测试与保存分离，仅明确点击时发送固定 Reply OK 文本，上限 16 输出 token、总计 10 秒、每账户每分钟三次，禁重定向及代理继承；测试只 mock HTTP，不实际调用服务。

连接成功不代表能力验证，也不代表扫描/修复集成。模型用途与参数目前仅作为账户偏好持久化，尚未消费到扫描流程。无 token 费用统计、无额度制度。邮箱未验证且未接邮件服务。订阅仅“即将开放”，无价格、支付或伪造套餐。系统异常通知来自真实 failed/timeout 任务，不生成虚构验证任务。

由用户自行在部署进程配置（不创建或编辑任何 .env 文件）：

- CODEPILOT_AI_API_KEY：部署端服务凭据。
- CODEPILOT_AI_MODEL：允许选择的部署模型 ID。

## 验收

初始 python/py 不可运行；后找到 Python314，缺少依赖，安装到项目隔离目录后执行。

- 完整默认回归：154 passed、20 skipped、17 failed（补充两项 AI/头像测试及旧库迁移测试前）。
- 17 项均在原 test_design_review.py。使用 git show HEAD 提取 backend/*.py 到 test-results/baseline-source，在该隔离目录复跑，仍为同样 17 failed / 6 passed，确认是原基线问题。未为消除失败改检测规则。
- 账户、认证、API、原扫描生命周期专项：15 passed（补充旧库测试前）；有一项上游 Starlette TestClient 弃用警告。
- 真实 Chrome：七个子页 × 1440/768/375px，无水平溢出；资料保存刷新持久化、订阅提示与无 JS 错误验证通过（1 passed）。修复手机头像 file input 最小宽度造成的溢出。截图位于 test-results/user-center/，共 21 张。
- Python compileall、JS node --check、git diff --check 通过。

测试均使用独立临时数据库。未运行全部原浏览器扫描集；默认回归中跳过项不能视为已通过。

最终补充：用户中心专项 5 passed，包含手工构造原始 users/sessions 表、保留旧 scrypt 与旧 Cookie、重复迁移，以及 AI 超时/失败/限流 mock、头像与批量删除。跨模块专项此前 15 passed。最终截图已人工查看桌面 AI 与手机资料、AI 页。
