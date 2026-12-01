# Codepolit 3D 可视化编辑器更新方案

> 2026-11-17视频参考修订：真实三维渲染成为核心要求；本文CSS3D优先、厚度仅用于观察等条目由[真实三维修订](2026-11-17-real-3d-amendment.md)替代。旧UI/契约/DDL不作为新版可直接实施的完整定义。

日期：2026-11-16。状态：可评审设计稿；未安装依赖、未修改运行代码、未迁移现有数据库。本文中的限额是首版设计值，不是现有能力或实测性能。

## 1. 目标与已确认范围

保留现有网页审查、后端材料审查、账号和项目工作台，新增 React 可视化编辑器。支持三个入口：上传自有 HTML 和配套资源、导入已启动的本机 HTTP 回环页面、创建空白页面。页面可在二维中编辑，在三维中按组件层级拆解和选择；支持移动、宽高、颜色、背景图片、文字、图片、按钮、超链接、项目内跳转及声明式 API 动作。

首版保存为 Codepolit 内可再次打开的项目，提供安全运行预览和静态 HTML/CSS/资源导出。静态导出不自动携带 Codepolit 会话或 API 代理能力。React 工程源码导出、自动回写原站源码、任意 JavaScript 编写、多人协作、公网发布和生产多租户暂不纳入。

“React 组件化”首先用于编辑器和组件注册/属性描述；导入 HTML 不恢复原站 React 源码。首版 3D 是网页的层级空间视图：位置 X/Y、宽 W、高 H 对应网页布局；Z 和厚度是可保存的观察属性，不自动变成网页高度或 z-index。未来真实三维网页效果另立需求。

## 2. 现状核实与兼容约束

源码核实：`frontend/index.html`、`frontend/js/router.js` 为原生前端与 Hash 路由；`backend/main.py` 为 FastAPI 应用与静态资源入口；`backend/storage.py` 使用 SQLite；`backend/auth.py` 使用账号会话；`backend/projects.py` 已有 owner 归属校验。`backend/dom_snapshot.js` 已采集 DOM 层级和几何信息。`backend/html_import.py` 已具备单 HTML 上传校验和安全命名，`backend/config.py` 的现有上限为 HTML 5 MiB、请求体 6 MiB、并发 1、默认保留 7 天。

重要差异：现有 HTML 导入用于审查，不能直接当作编辑器项目存储。编辑器需独立持久化，不继承临时导入的到期删除机制。现有 CSP 未提供编辑器完整 iframe/预览执行机制，需要按路由设计，不能全站放宽。

环境实测：Windows；Node v24.18.0；npm 11.16.0；`D:\Danaconda3\envs\Codepilot\python.exe` 为 Python 3.13.16；FastAPI 0.157.0、Uvicorn 0.54.0、Playwright 1.64.0、Pydantic 2.14.1、HTTPX 0.28.1、Pillow 12.0.0。PowerShell 中裸 `python` 命中 WindowsApps 占位程序且启动失败，应激活现有 Conda 环境或使用上述解释器。Git、Conda 命令存在；浏览器可执行情况尚未验收。

工作区已有大量未提交改动。本方案仅新增专用文档；实现时先记录基线，保留原改动，不重置、不覆盖、不自动提交推送。现有 `CONSISTENCY.md` 中“不引入其他前端框架”需在正式实施时更新为“仅新增 editor-web 使用 React，原工作台保持原架构”。

## 3. 软件、下载及依赖清单

### 已有并复用

- Windows + PowerShell、Git、Conda Codepilot 环境、Python/FastAPI/Uvicorn/Pydantic/HTTPX/Pillow/Playwright。
- SQLite 使用 Python 自带 sqlite3；不安装数据库服务器。
- 根目录 npm 与 axe-core 保持原用途；编辑器使用自己的 package.json 和 lockfile，不覆盖根锁文件。
- 已安装 Chrome/Edge 或 Playwright Chromium 任选经验证可用的一种；不强制重复下载浏览器。

### 新增必需包（实施时下载，不在本轮执行）

- 前端运行：React 19、react-dom 19、GrapesJS 0.23.9 候选、@grapesjs/react 2.x、zod 4.x。前两者构建界面，GrapesJS 负责组件树/编辑/撤销，Zod 校验项目和桥接消息。
- 构建：Vite 当前稳定且兼容 Node 24 的版本、@vitejs/plugin-react、TypeScript、@types/react、@types/react-dom；由适配验证生成精确 package-lock.json，CI 使用 npm ci。这里不虚构未验证的小版本组合。
- 测试：Vitest、jsdom、@testing-library/react、@testing-library/user-event；端到端复用 Python Playwright，首版不重复安装 Node Playwright 浏览器。
- 后端：html5lib、tinycss2，分别作为 HTML/CSS 解析候选；必须自己实现允许列表和语义校验，解析器不等于净化器。实施时固定版本并更新 requirements.lock.txt。
- 文件上传优先复用现有 `backend/multipart.py` 的流式限额实现；若改用 FastAPI UploadFile，才新增 python-multipart，并补齐请求体限额测试，不能仅依赖 Content-Length。

### 条件依赖与不采用项

- react-moveable：仅当 GrapesJS 原生绝对布局操作不满足需求时添加；不同时运行两套拖动/撤销系统。
- Three.js / React Three Fiber：第二阶段条件依赖。先验证 CSS preserve-3d 对首版规模和交互是否足够；必须通过遮挡、文本和性能测试再决定，不将 CSS 3D 宣称为真实实体建模。
- DOMPurify：只有确实存在客户端动态 HTML 入口时补充；服务端净化仍是必要边界。
- 首版不新增 Docker、WSL、Redis、PostgreSQL、Celery、Nginx、全局 Node 工具或付费 SDK。Docker 可作为未来独立浏览器 worker 的部署选项，不能把浏览器 context 当成 OS 隔离。
- 不复制 dom3d（GPL）、Silex/Webstudio（AGPL）或许可证未核实原型的源码到当前底座；可体验交互并自行设计实现。若未来决定采用其源码，先确定整个产品的许可及分发方案。

开源策略：使用 GrapesJS 开源核心，不把商业 Studio SDK 当作核心的免费功能。官方 React 包装层只构建编辑器外围 UI，不将任意 React 业务组件直接渲染为画布内容。保存上游完整项目数据，而非仅导出的 HTML/CSS。建立 THIRD_PARTY_NOTICES.md，记录确切版本、来源、许可、修改和随包素材许可；图标/模板/字体另查，不用代码许可证代替素材许可证。

## 4. 推荐架构与单一事实来源

```mermaid
flowchart LR
  A[HTML与资源 / 本机HTTP / 空白页] --> B[输入校验与任务队列]
  B --> C[解析净化与资源归档]
  C --> D[GrapesJS项目数据 + Codepolit元数据]
  D --> E[二维编辑与组件树]
  D --> F[派生几何与3D层级视图]
  E --> G[统一命令与撤销]
  F --> G
  G --> D
  D --> H[文档保存与不可变版本]
  D --> I[隔离预览与动作桥接]
  I --> J[受限API连接器]
  H --> K[静态导出 / 审查快照]
```

唯一可编辑事实：`EditorDocument` 中的 GrapesJS ProjectData，以及 Codepolit 扩展元数据（路由、动作、厚度、锁定、视图设置）。每个组件有稳定 `cpId`；复制生成新 ID，删除清理关联引用。几何测量、3D 展示对象、图层列表、SQL 页面/路由投影均可重建，不得各保存一套互相竞争的样式。

所有编辑通过 EditorAdapter 调用 GrapesJS 模型 API。React 只保存选中、相机、面板等 UI 状态；不直接对 DOM 写样式后另存一套 JSON。一次拖动在 pointerup 时形成一条撤销命令；3D 相机移动不污染内容撤销。P0 验证注册命令与 UndoManager 的事务能力，不能靠每次鼠标移动保存完整项目。

导入保真等级：A=支持的原生可编辑节点；B=保留结构/样式但部分属性受限；C=静态图片占位或整体占位；D=阻止并显示原因。报告列出资源缺失、被移除脚本、字体替代、未覆盖的交互状态。Canvas/WebGL、跨源 iframe、Shadow DOM 首版按 C/D 处理，不承诺转成任意可编辑子组件。

布局模式分为 flow 与 absolute-container。流式容器支持排序、Flex/Grid 与宽高；任意拖动前先显示“转为自由布局容器”的范围和影响，由一次显式操作生成基线定位。不静默将全页绝对定位。单位保留 px/%/auto 等；自由布局采用 px。父容器移动带动后代，禁止循环嵌套和将祖先拖入后代。

## 5. 项目根目录与文件职责

唯一实施根目录：`D:\codepolit`。不在另两个工作区副本中同步修改。

```text
D:\codepolit\
  frontend/                     原工作台保留；新增跳转入口
  editor-web/                   新增 React 子应用（实施时创建）
    package.json / package-lock.json / vite.config.ts / tsconfig.json
    src/main.tsx / App.tsx
    src/features/workspace/     新建、导入、项目列表
    src/features/editor/       EditorShell.tsx、EditorAdapter.ts
    src/features/editor/model/ document.ts、commands.ts、validation.ts
    src/features/editor/panels/ Layers、Properties、Assets、Actions
    src/features/scene3d/       SceneView.tsx、geometry.ts、selection.ts
    src/features/preview/       PreviewFrame.tsx、bridge.ts
    src/features/connections/   ConnectionForm.tsx、ActionForm.tsx
    src/services/api.ts         cookie、写保护、错误和版本冲突处理
    src/styles/tokens.css       映射现有品牌变量，不另建图标体系
    dist/                      构建输出（忽略，不手工编辑）
  backend/editor/               新增后端子域
    router.py / schemas.py / repository.py / migrations.py
    imports.py / sanitizer.py / resource_store.py
    targets.py / connector.py / exporter.py / previews.py
    manager.py / review_bridge.py / settings.py
  backend/main.py               先注册新API，再挂载/editor，再保留/静态挂载
  backend/projects.py           新增kind=visual与归档/删除兼容规则
  backend/storage.py            所有连接统一开启foreign_keys与busy_timeout
  data/editor/<workspaceId>/assets/<assetId>.<ext>  私有原始资源
  data/editor/<workspaceId>/exports/<exportId>.zip 私有导出
  tests/editor/                 后端权限、导入、连接器、事务回归
  tests/fixtures/editor/        合成测试页面与资源，不使用个人页面
  docs/3d-editor/                本方案与示例
  docs/superpowers/plans/        实施任务
  THIRD_PARTY_NOTICES.md         正式引入依赖时新增
```

`data/` 不直接挂载 StaticFiles。生产静态路径 `/editor/` 仅发布编辑器 dist；私有资源必须经过 ID 与 owner 校验接口。Vite base 固定 `/editor/`。开发代理将 `/api` 发到 127.0.0.1:8000，监听 127.0.0.1:5173，不启用任意 host/CORS。若 Host/Origin 被代理改写，需要显式保持外部请求 Origin 并在开发模式仅加入准确开发源；不删除现有同源校验。

## 6. 前端路由与接口框架

原工作台增加 `#/visual-editor` 入口，跳转 `/editor/#/workspaces`。新子应用使用 Hash 路由：`#/workspaces`、`#/workspaces/new`、`#/workspaces/{id}/edit?page={pageId}&view=2d|3d`、`#/workspaces/{id}/preview`、`#/workspaces/{id}/connections`、`#/workspaces/{id}/versions`。编辑器路由与用户制作页面的路由互不混用。页面路由首版只接受根相对路径，唯一、无查询/片段、禁止 `..` 和协议，最多 120 字。

所有新 API 位于 `/api/editor`，复用 Cookie、`X-CodePilot: layout-inspector`、Origin/Host 校验；owner 来自会话。陌生对象统一 404。错误格式 `{detail,errorCode,requestId}`，日志不回显 HTML、接口凭据、完整 URL 查询或响应正文。

- GET `/capabilities`：可用导入类型、回环配置、限额、渲染模式。
- GET/POST `/workspaces`：列表/新建；新建支持 `sourceKind=blank`、名称及初始视口，201。内部事务创建 kind=visual 的现有项目和 editor workspace，不伪造部署 URL。
- GET/PATCH `/workspaces/{wid}`：元数据；DELETE 归档/软删除，显式确认后执行，引用资源按保留策略清理。
- GET/PUT `/workspaces/{wid}/document`：完整文档与 ETag；PUT 必须 `If-Match`，缺失 428，冲突 412，保存事务完成才返回新 revision。限制 JSON 10 MiB。
- POST `/workspaces/{wid}/imports/html`：multipart，HTML + 可选资源列表，202。原文件名仅用于资源逻辑路径，不直接拼接磁盘路径。
- POST `/workspaces/{wid}/imports/url`：JSON `{targetId,path,viewport,baseRevision}`，202；只能引用已登记回环目标。所有导入固定创建新页，若 baseRevision 过期则保留产物 awaiting_apply，不覆盖新编辑。
- GET `/workspaces/{wid}/imports/{iid}`；POST 同路径 `/cancel`、`/apply`。apply 需最新 If-Match。任务阶段为 validating/fetching/parsing/assets/building/ready，终态 completed/partial/failed/cancelled；awaiting_apply 为人工合并态。重启后未完成任务标 failed，不静默重放。
- POST `/workspaces/{wid}/assets` 上传；GET/DELETE `/workspaces/{wid}/assets/{aid}`。引用中的资源删除返回 409。远程资源不通过此端点任意抓取。
- GET/POST `/workspaces/{wid}/targets`；PATCH/DELETE `/targets/{tid}`：配置精确 HTTP 回环 origin、允许路径前缀、允许方法、用途 import/api。删除被动作引用的目标返回 409。
- POST `/workspaces/{wid}/actions/{actionId}/execute`：只接受 input、documentRevision、clientExecutionId；URL、方法来自已保存且校验过的动作，不能在执行请求中提交任意目标。
- POST `/workspaces/{wid}/exports`：输入 revision，202；GET `/exports/{eid}` 获取状态；GET `/exports/{eid}/download` 下载静态 ZIP。ZIP 仅生成，不接收任意上传压缩包。
- POST `/workspaces/{wid}/reviews`：固定 revision 创建审查任务，202；返回 scanId。通过内部受限快照加载器进入现有扫描器，不能把内部预览令牌变成扫描器全网放行规则。

导入/导出创建与动作执行携带 Idempotency-Key（1–128 字母数字下划线连字符），同 owner/workspace/key+同 payload 返回已有结果，不同 payload 返回 409；非幂等 API 动作默认不重试。

页面、组件和动作编辑统一通过文档 PUT 持久化，不另设与文档竞争的组件 CRUD。接口输入/返回类型草案见 `contracts.proposed.ts`；实际 FastAPI OpenAPI 是服务端契约事实来源，实施时生成前端类型并校验差异。

## 7. 数据库设计与一致性

沿用 `data/scans.sqlite3`，不连接真实库验证本草案。DDL 见 `schema.proposed.sql`，仅为待迁移设计。新增表统一 editor_ 前缀：

- editor_schema_migrations：独立迁移版本与 checksum。
- editor_workspaces：归属、现有 project_id、名称、软删除和时间；现有项目增加 visual 类型。
- editor_documents：每工作区一份当前完整文档、schema_version、revision、sha256、更新时间。
- editor_revisions：不可变快照，初始版本、人工里程碑、自动保存版本；唯一(workspace_id,revision)。
- editor_assets：资源 UUID、受限 MIME、相对存储 key、size、hash、资源来源；不存服务器绝对路径到公开 API。
- editor_targets：精确回环 origin 与允许方法/路径；首版不存密码、token 或任意请求头。
- editor_import_jobs：输入类型、状态、基础版本、结果页与脱敏警告、幂等键；新编辑不被任务旧结果覆盖。
- editor_exports：固定版本的导出状态、私有文件 key 与保留时间。
- editor_action_runs：动作执行去重、方法、耗时、结果码；不保存请求体和响应正文。
- editor_review_links：审查任务与不可变文档版本关联。

页面、组件、路由和动作放在文档 JSON，不为每个 DOM 元素建一行；数据库适合归属、任务、资源与版本，复杂编辑树保留上游 ProjectData。资源/目标引用由服务层在保存事务中校验，JSON 不受外键自动保护。每次保存 `BEGIN IMMEDIATE`，条件更新 revision，插入 revision 快照，同事务提交；若失败，保持旧版本。服务端重新解析并净化导入和保存输入，不能信任“由编辑器产生”的 JSON。

实现前将所有 sqlite3 连接统一设置 `PRAGMA foreign_keys=ON`、`busy_timeout=5000`；评估后启用 WAL（本机磁盘，禁网络共享库）。上线前用 SQLite backup API 备份并做恢复演练，不复制正在写入的单个 db 文件当作完整备份。迁移只新增表和索引，先查现有孤儿关系再启用依赖。旧项目删除新增保护：存在 editor workspace 时返回409并引导归档，不破坏外键。workspace 软删除后，所有读写和动作均拒绝。

保存策略：空闲 800ms 后排队自动保存、持续输入最多 5s 一次；单工作区只允许一个在途保存；失败保留“未保存”状态，离开时提示。自动 revision 最近 50 个、人工里程碑最近 20 个，且保留被导出/审查引用的版本；达到保留上限先说明策略，不能删除仍被引用的资产。资源 GC 使用保留快照引用闭包，先标记后延迟清理，任务和导出进行中不回收。

版本引用补充：已终结的导入任务与API执行日志保留30天，过期后先删除日志引用，再按版本策略回收；待应用导入产物保留7天，过期标记失败并提示重新导入。导出文件保留7天、元数据保留30天；被现有审查引用的版本长期保留，直至用户显式解除关联。归档/删除动作不得通过后台GC绕过这些引用规则。旧扫描删除端点遇到editor_review_links引用应返回409并说明需先解除关联，不能把外键异常变成500。

## 8. 安全校验与系统权限

### 永久文件约束

永远不读取、搜索、解析或索要 `.env`、`.env.*`，包括 `.env.example`；不扫描密钥。仅可参考 `env.example`。配置从进程环境读取。本方案不创建任何环境文件；将来需要此类文件时，必须先按用户永久规则发出安全提醒，只在聊天给出变量名模板，由用户自行填写保存。

### 输入与资源

- HTML 单文件 5 MiB；HTML+资源 multipart 总量 25 MiB、最多 100 个资源、单资源 10 MiB、图片上限 25MP；完整项目最多20页、5000节点，每页1000个可编辑节点、深度32；超限拒绝或由用户确认转为部分只读，不能悄悄截断。首屏3D最多渲染500个展开节点，按折叠/视口派生。
- 只接受 HTML/HTM、CSS、PNG/JPEG/WebP。首版不收 ZIP、JS、可执行文件、字体和 SVG；SVG 可显示为被阻止的资源，后续单独增加安全转换。路径逻辑映射拒绝绝对路径、UNC、盘符、`..`、NUL、NTFS ADS、设备名、重解析点。不得读取用户 HTML 引用的本机磁盘文件。
- HTML 用解析树删除 script、事件属性、base、meta refresh、object/embed、iframe、表单提交与危险 URL；SVG/MathML 首版剔除。CSS 用 AST 允许列表处理，递归检查 url()/@import，禁止外部网络、expression 和浏览器扩展行为；保持 CSS 变量也需校验其最终资源引用。普通 HTML 标签存在不代表安全。
- 上传原文只在私有存储保留，永远不在工作台同源作为可执行 HTML 返回。编辑、预览和导出均基于净化后的模型；素材 URL 由资源 ID 解析，无任意路径参数。

### iframe、CSP 与预览

- 编辑画布候选使用经净化文档的同源 iframe，sandbox 仅 allow-same-origin、不允许导入脚本运行；P0必须验证 GrapesJS 编辑、富文本和样式测量在此限制下工作。若不兼容，不加 allow-scripts 来绕过；回到安全方案评审，评估独立来源桥接。
- 预览用 sandbox allow-scripts、不含 allow-same-origin 的 opaque origin frame；只执行随应用构建的固定声明式运行时，不执行上传 JS。脚本使用每次渲染随机 CSP nonce，网络 connect-src none，form-action none、base-uri none，禁止弹窗、下载和顶层导航。资源由父级取经 owner 校验的数据再投递，不依赖 opaque frame 的 Cookie。
- 父级通过 event.source、一次性随机握手和 MessageChannel 认证当前预览；事件 origin=null 不能作为认证依据。消息限定 actionId/pageId/输入字段，拒绝任意代码、URL和HTML片段；父级再执行经过服务端校验的动作。
- 按精确编辑器/预览路径设置 CSP；不对全站增加 unsafe-eval 或全局 unsafe-inline script，不开放通配 CORS。开发 HMR 放宽仅限开发进程和准确回环端口；生产输出不依赖 CDN。

### 本机 URL 与 API

- 首版仅 HTTP，host 为 localhost、127.0.0.1、[::1]，端口1–65535中排除 Codepolit 自身8000/编辑器5173及危险保留端口；localhost DNS 每次校验且实际连接绑定已验证回环 IP。其他127/8别名首版不接受；不开放局域网、云元数据和公网代理。
- 登记目标必须精确 origin（scheme+host+port）和路径前缀；路径规范化后按段匹配，禁止编码绕过、用户信息段和协议相对 URL。导入主文档和所有子资源重定向逐跳复核，最多3跳；API 动作首版拒绝全部3xx，避免 POST 重放。
- 本机动态页由隔离浏览器 context 执行，禁止读取本机文件、Cookie继承、浏览器用户配置、Service Worker、WebSocket、弹窗、下载；限制只访问登记目标的 GET/HEAD 资源。依赖外部 API/CDN 的页面可能部分还原，报告阻止原因；不因视觉缺失自动放开网络。
- API 首版支持 GET/POST/PUT/PATCH/DELETE、JSON 输入输出，无登录态继承、任意认证头或凭据保存；只允许 Accept/Content-Type 等固定头。输入插值采用 JSON/路径段编码，不允许 eval/模板表达式执行。需要认证的业务接口列为下一阶段。
- GET 可在明确设置后随预览加载；写方法仅在预览中由用户点击触发，并显示目标、方法和路径，首次执行前有具体确认。编辑模式不调用接口。原扫描器仍保持只读限制。
- 连接超时3s、总超时10s、请求JSON1MiB、响应2MiB、解压后也限额；每用户最多2个API在途、20次/分钟；禁自动重试写请求、禁无限分页、禁任意下载代理。脱敏只保留状态/大小/耗时，不记录接口正文。

### 进程与权限

常规运行使用普通 Windows 用户，不要求管理员，不改防火墙，不监听0.0.0.0，不安装系统服务。允许读源码/依赖和用户主动上传内容，写data与测试输出；绝不把“本机可读”视为用户授权读取任意文件。浏览器是有风险的内容执行进程，使用独立临时profile且关闭时清理，不能声称context实现强隔离；未知来源脚本执行要在未来独立OS隔离worker中支持。

下载仅在正式实施安装依赖时访问官方注册表/浏览器分发源。受限环境若下载、启动浏览器、监听端口或访问目录被拦截，使用工具的明确权限申请；不换工具绕过。新增配置为 CODEPILOT_EDITOR_ENABLED、CODEPILOT_EDITOR_ALLOW_LOOPBACK、CODEPILOT_EDITOR_IMPORT_CONCURRENCY；后两者初始关闭/1，保留既有扫描配置，不自动扩大扫描权限。

## 9. UI 与交互设计

UI遵循现有 tokens.css（源码优先于旧设计说明）：背景#18232d、面板#222e38、文字#f4f2e9、强调#95ded3，中文系统字体、数值/URL等宽；保留 CodePilot Calibration Icons 的24网格/1.75描边，不下载另一套图标。采用 design-taste 的 data-terminal 方向：选中状态使用细强调线、平面工具面板、无光晕/渐变；编辑器退出全局大侧栏，给画布让出空间。标识性元素是“组件树—画布—属性”同一cpId联动和层级展开尺。

主要界面：

1. 新建/导入：同一对话框三个标签“空白页面 / HTML文件 / 本机网址”。文件模式有配套资源列表与缺失提示；网址模式先选本机服务目标，再填路由。最后显示“可编辑/部分保留/被阻止”导入结果，不把完成百分比当还原质量。
2. 编辑器：1440×900下，顶栏48px；左工具轨48px，图层/组件面板232px，右属性面板288px，底栏28px，中间872px画布。顶栏为返回项目、名称、保存状态、撤销/重做、二维/三维、预览和审查。面板可折叠/调宽，画布维持最小480px。
3. 左侧：页面、图层、组件、资源四个标签。图层显示锁定/隐藏/保真级别；组件库包括容器、文字、图片、按钮、链接。导入节点可手动分组/拆组，不按一个div必然等于一个业务组件。
4. 画布：单击选中、双击进入文字/子层级、Shift多选；空格拖动画布，滚轮缩放需Ctrl；编辑与预览模式清晰区分。3D用拖动旋转/平移、展开距离、厚度与归位；首版空间视图只改选中组件的X/Y/W/H，不做旋转相机下含糊的自由XYZ拖动。沿XY平面拖动映射需在P0验证，未通过只提供数值修改，不开放误导手柄。
5. 右侧：布局、外观、内容、交互四组。宽高位置带单位；模型厚度标“仅3D视图”；背景图片选资源；按钮交互选择跳转页面/外链/调用接口；接口面板显示方法、目标、参数和返回字段映射。用户操作界面不暴露schemaVersion等实现信息。
6. 底栏：面包屑路径、所选组件名、缩放、视口尺寸、未保存状态；导入失败和资源缺失有可定位列表。

响应式：≥1280显示完整面板；1024–1279右属性为抽屉；768–1023一次只展开一个侧面板；<768以预览、图层浏览和基础文字修改为主，提示桌面完成空间编辑。键盘提供Tab可达、方向键1px/Shift10px、Ctrl+Z/Ctrl+Shift+Z、Escape取消；文本输入时不拦截Delete和方向键。所有图标有名称与提示，焦点可见，状态不只用颜色表达，支持减少动态效果。

交互状态：空白项目给“添加容器/文字”入口；导入任务显示真实阶段和取消；未保存、保存中、已保存、保存失败各自可见；冲突弹窗提供保留本地副本/重新加载，不自动覆盖；资源删除需检查引用；离开时提示未完成上传或未保存内容。示意布局见 `ui-design.html`，这是方案演示，非已接入后端的编辑器。

## 10. 优化与验收门槛

先做可行性门禁P0：GrapesJS保存恢复、稳定ID、流式转自由布局、撤销事务、无脚本sandbox、现有CSP、3D选中映射必须通过；失败则调整底座/范围，不进入全量重写。

几何统一在一个视口测量并缓存，字体/资源完成加载后刷新；ResizeObserver/MutationObserver事件合并到requestAnimationFrame，禁止每个节点每帧同步读取布局。3D按折叠树和视口渲染，选中子树才展开，必要时降为轮廓；不为每个DOM节点创建React独立全局订阅。导入在受限后台队列运行，首版与扫描共用浏览器预算，避免两套任务同时耗尽资源。

性能目标（待实测）：1440×900、当前开发机、1000节点/单页；指针操作p95帧耗时≤33ms、属性修改反馈≤100ms、单页保存p95≤1s（本机SSD）、暖启动打开≤3s。用测试夹具记录硬件/浏览器与样本，不将目标写成已达成。超预算首先降3D可见节点，编辑数据不丢弃。

验收覆盖：三种入口、资源缺失、父子拖动、组件复制ID、跨页跳转、撤销重做、刷新恢复、保存冲突、导入与编辑竞争、旧版本审查、资源引用GC、跨账号访问、归档后拒绝、XSS/CSS外联、回环目标/重定向/编码绕过、写接口不自动执行、接口超时与重复点击、应用重启、旧工作台回归。测试输出只在test-results/editor，数据库用临时目录，永不触碰真实data。

## 11. 实施顺序与待验证项

阶段P0：底座/安全/坐标可行性；P1：空白页+保存恢复；P2：HTML与配套资源；P3：受限本机URL；P4：3D联动与操作；P5：页面路由与API动作；P6：静态导出、版本审查、优化与交付。每阶段独立可演示，具体任务与文件见实施计划。

待验证而非静默承诺：无脚本GrapesJS iframe兼容性；React包装层与0.23.9精确依赖组合；CSS 3D性能/裁切；现有CSP与开发代理；复杂CSS保真度；浏览器可执行路径。是否支持ZIP输入、已登录页面、认证API、React源码导出和真正三维发布属于未来范围，不阻塞本方案文档完成。

## 12. 来源与核验

软件文档核验日期：2026-11-16；文档查阅不能代替本机集成测试。

- [GrapesJS开源核心](https://github.com/GrapesJS/grapesjs) 与 [许可证](https://raw.githubusercontent.com/GrapesJS/grapesjs/dev/packages/core/LICENSE)：复用策略只覆盖核心，插件与素材另查。
- [GrapesJS React](https://github.com/GrapesJS/react)：2.x支持React18/19，包装层不负责画布React组件渲染。
- [项目保存](https://grapesjs.com/docs/modules/Storage.html)：保留ProjectData作为可恢复编辑数据。
- [HTML/CSS解析限制](https://grapesjs.com/docs/guides/Custom-CSS-parser.html)：导入存在解析差异。
- [Vite安装与运行](https://vite.dev/guide/)：实施时核对兼容性并锁定版本。
- [Moveable](https://github.com/daybrush/moveable)：可选交互能力，不是完整页面模型。
- [iframe sandbox](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe)：同源+脚本组合及不可信内容隔离边界。
- [FastAPI上传](https://fastapi.tiangolo.com/tutorial/request-files/)：采用UploadFile时需要python-multipart。
- [html5lib](https://github.com/html5lib/html5lib-python)、[tinycss2](https://github.com/Kozea/tinycss2)：解析候选，净化策略须另实现并测试。
