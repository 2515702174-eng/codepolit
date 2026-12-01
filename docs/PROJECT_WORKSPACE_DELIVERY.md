# Project Workspace 交付记录

2026-11-09。基于现有原生 HTML/CSS/JS、Hash 路由、FastAPI、SQLite 增量开发。未提交、未部署、未读取或修改任何 .env 文件，未引入付费服务或新运行时依赖。

## 模型、迁移与权限

新增 projects(id, owner, url, body)，SQLite UNIQUE(owner,url)。body 保存 name、description、icon（本地字符标记）、technology、tags、viewports、status、createdAt、updatedAt。创建与更新由服务端生成时间和 ID。名称 1–80 字，描述最多 1000 字，标签最多 12 个且单个最多 30 字；网址复用现有 URL 安全规范化，不带账号密码、不接受协议注入及默认禁止的内网地址。同一账户规范化后的完整网址不得重复，归档项目也参与重复检测。

scans JSON 增加可空 projectId，并建立 JSON 表达式索引。原有扫描保留为未归属，不猜测历史归属，不清表、不重建 users/sessions/scans。CREATE TABLE/INDEX IF NOT EXISTS 可重复执行。扫描创建先按当前 Cookie 用户验证项目所有权及 active 状态；扫描首次保存即含 projectId，后续更新沿用原对象。删除项目在事务内解除所有扫描关联，保留报告、截图、使用量；Repository.save 会清除已删除项目的过期关联，避免运行中扫描重新写回无效关联。项目归档保留既有运行任务，只阻止新任务。所有项目资源按会话 owner 查询，跨账户返回 404，不信任客户端 userId。

问题池直接引用 active_findings 的真实记录。每次扫描的问题分别计数，以 scanId + Finding ID 标识，不跨扫描合并；未检出不推断 resolved。既有 Finding 的显式状态用于统计，resolved/fixed 计入已解决，dismissed 不计未解决。Critical 按真实 severity 计数。质量趋势只使用 completed/partial 的真实结果，并标注部分扫描覆盖不全；少于两次结果显示数据不足，不虚构曲线。技术栈仅显示用户填写内容，不伪装自动识别。未构造健康分数。

## 接口

- GET /api/projects?q=&status=&sort=created|lastScan：列表、搜索筛选、真实全量概览。
- POST /api/projects：创建，不自动扫描。
- GET /api/projects/{id}：项目资料。
- PATCH /api/projects/{id}：保存完整设置表单，包括 active/archived 状态。
- DELETE /api/projects/{id}：删除项目并解除关联，保留扫描历史。
- GET /api/projects/{id}/overview：统计、质量趋势、最近扫描及问题。
- GET /api/projects/{id}/scans?page=&pageSize=&status=&sort=asc|desc：分页扫描，单页最多 100。
- GET /api/projects/{id}/issues?page=&pageSize=&severity=&type=&status=&sort=asc|desc：分页问题与可用类型/状态。
- POST /api/scans：复用原创建入口，新增可选 projectId。未新增另一套扫描引擎。

## 前端及文件

新增 backend/projects.py（输入模型、ProjectRepository、聚合和 API）；修改 backend/storage.py（项目迁移与删除后的扫描关联保护）、backend/main.py（项目接口和扫描权限）、backend/scanner.py（首次持久化项目 ID）。

新增 frontend/js/services/projectService.js 与 frontend/js/pages/projects.js；修改 frontend/js/router.js、frontend/index.html、frontend/css/pages.css、frontend/js/pages/newScan.js、frontend/js/services/scanService.js。复用统一 apiClient、扫描状态标签、报告加载与原 New Scan。现有账户、History、Report 页面未重写。

路由：#/projects、#/project/new、#/project?id=…&tab=overview|scans|issues|settings|visual|fixes。主导航增加 Projects。列表支持搜索、状态与排序；创建和编辑失败保留输入，保存时禁用提交；删除使用页面内二次确认。Scans/Issues 支持筛选、排序与分页；报告按钮加载原报告及原状态。New Scan 自动填充项目 URL/视口，重扫还带上原扫描 URL/视口/检查项，提交前仍由用户确认。项目扫描首版仅 URL 来源，HTML 上传原入口继续可用但不自动归属项目。

页面使用现有深色/青色 token、公共按钮与线性图标。统计使用分隔式数字布局、项目用信息行，避免全站 CSS 覆盖。移动端导航复用原侧栏折叠，项目操作换行、记录改纵向列表。所有新增样式局限于 pw-/projects-workspace。

## 未开放范围

Visual 的跨扫描视觉比较、Fixes 的自动修复与验证、跨扫描 fingerprint 聚合与问题状态工作流尚未开放；可查看各次原报告证据和问题历史。没有伪造修复或验证记录。项目图标为可选字符标记，不引入任意远程图片下载。旧扫描自动归类与手工迁入不在本次接口中。无可靠健康度算法，因此不展示健康分数。

## 测试与运行

新增 tests/test_projects.py、tests/test_projects_browser.py。后端专项 3 passed，覆盖 CRUD、重复 URL、非法 URL、权限隔离、105 条完整聚合/分页、旧扫描兼容、删除后保留历史、扫描关联与无权限不调用引擎。完整默认回归 160 passed / 21 skipped / 17 failed；17 项仍是此前已用 HEAD 隔离复现的 test_design_review.py 原基线失败，未修改检测规则消除它们。上游 TestClient 有一条弃用警告。

启动沿用 start.ps1，可指定已安装完整依赖的 Python：

```powershell
.\start.ps1 -Python '你的Python绝对路径' -Port 8000
```

本次隔离依赖测试环境也可用：

```powershell
$env:PYTHONPATH='D:/codepolit/.test-deps'
.\start.ps1 -Python 'C:/Users/林乐晴/AppData/Local/Programs/Python/Python314/python.exe' -Port 8000
```

打开 http://127.0.0.1:8000 ，登录 → Projects → New Project → 填写网址 → New Scan。测试本机网页时显式添加 -AllowLoopback。此模块无新增环境变量。

浏览器报告：test-results/projects-browser.xml；回归报告：test-results/projects-regression.xml；截图：test-results/projects/。

最终浏览器结果：1 passed（32.30s），完整覆盖注册、空状态、项目创建、自动填充、真实本地网页扫描完成且归属正确、四档宽度五个页面无横向溢出、原报告跳转、编辑保存、搜索、归档筛选、删除取消/确认和删除后报告仍可读取。已人工查看桌面 Overview 与手机列表截图。路由异步加载增加 hash 校验，避免快速离开页面后旧响应修改新页面。Python 编译、JavaScript 语法和 git diff 空白检查通过。
