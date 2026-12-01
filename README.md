# CodePilot

新增「后端与工程审查 → 数据与运行可靠性」独立工作台（`#/backend-reliability`），提供 B1–B12 的 12 项静态材料对照。两类工作台都可快速建项目、导入 OpenAPI / 材料包 JSON；未部署的项目可仅填名称建立材料项目。B2–B12 无需提供 OpenAPI，缺契约的检查会明确未测。详见[可靠性与便捷录入说明](docs/DATA_RELIABILITY_WORKBENCH.md)。当前不上传整套源码、不执行被测系统或生产探测。

新增「后端与工程审查 → 接口与权限安全」工作台：登录后打开 `#/backend-review`，选择自己的项目，提交 OpenAPI 与 A1–A8 专项策略材料，勾选检查后生成逐项报告；支持取消、刷新恢复和独立历史。当前提供 8 项静态材料对照 + 1 项结构读取，不验证目标运行安全、不执行外部请求。操作与材料格式见 [工作台说明](docs/API_SECURITY_WORKBENCH.md)，验证与限制见 [交付记录](docs/BACKEND_REVIEW_CHANGELOG.md)。

本地运行的网页质量审查工具。在已有原生 HTML/CSS/JavaScript 工作台上接入 Python FastAPI 与 Playwright，实现 URL → 多视口采样 → 布局与可访问性规则 → 截图证据 → 真实报告。

## 启动

使用已经创建的 Conda 环境，不需要再建 venv：

```powershell
cd D:\codepolit
conda activate Codepilot
python -m pip install -r requirements.lock.txt
# 若本机已有 Google Chrome，可直接启动；否则安装配套 Chromium：
python -m playwright install chromium
.\start.ps1
```

浏览器打开 http://127.0.0.1:8000 。也可直接运行 `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`。

`start.ps1` 会优先使用当前 Conda 环境，其次使用本机 `D:\Danaconda3\envs\Codepilot\python.exe`。Chromium 不存在时，后端可自动使用本机标准位置的 Chrome；也可设置 `$env:CODEPILOT_BROWSER_CHANNEL='chrome'`。

真实模式不能再双击 HTML 或只启动静态服务；API 与前端需通过同一个后端地址访问。

## 检测与边界

### 无障碍检查（axe-core）

在「AI 同质化审查」中勾选「无障碍检查」，可单独执行，也可与设计规则一起执行。
无障碍 finding 与其他检查结果统一归并、存储并展示在同一问题列表，不用于推断 AI 来源。

首次拉取项目后，在项目根目录执行 `npm ci` 安装锁定的 axe-core；Python 扫描器直接读取
`node_modules/axe-core/axe.min.js`，无需 Node 服务、额外 Python 包、API Key 或 CDN。
已有 Python/Playwright 环境仍按上述启动命令使用。

每个视口在首个采样状态运行一次，最多等待 15 秒；规则范围为 WCAG 2.1 A/AA，
不检测 iframe，也不自动登录或操作控件。违规按规则与元素转换为现有 finding，进入归并、
存储、类型筛选与报告；规则 ID 使用 `axe-` 前缀，证据保留引擎版本、目标路径、HTML 和修复说明。
`incomplete` 只作为人工复核项，检测失败或覆盖不完整不会统计为成功零问题。
报告统一列出各类问题，待人工复核项保留在采样证据与覆盖说明中。自动扫描不能替代键盘、读屏与真实用户验证。

验证：`python -m pytest tests/test_axe_review.py --run-browser -q --basetemp=test-results/axe-check`。
浏览器验证截图位于 `test-results/axe-ui/`。

- 布局溢出：文档宽度超过视口，以及元素内容被 overflow hidden/clip 裁切。
- 元素越界：可见区域中的元素超出横向视口；有意的滚动容器后代会被排除。
- 疑似遮挡：关键元素的三个采样点都被其他元素命中，作为人工复核线索。
- 响应式异常：同一关键元素在宽视口可容纳、窄视口出现越界，作为启发式线索。

每个视口使用独立浏览器上下文，采集顶部、中部和底部的有限滚动位置及截图；滚动采样上限 10,000px，每次最多遍历前 3,000 个 DOM 元素、报告最多 200 个问题。遮挡与响应式规则不判断设计意图，也不覆盖所有布局错误。不同尺寸表示视口测试，不是真机模拟。

不登录、不点击、不提交表单；仅允许 GET/HEAD。iframe、Shadow DOM、交互态和复杂动态页面尚未覆盖。规则评分未经概率校准。模板化审美仅报告多个可观察信号，不判断页面是否由 AI 生成。AI 修复、源码修改和 WXML 检测尚未纳入；后端契约与可靠性材料审查通过独立工作台提供，不执行目标接口。

## URL 与本地执行

默认只允许公网 HTTP/HTTPS 的 80/443 端口。主请求、重定向和子资源通过受控代理连接到经校验的具体 IP，拒绝内网、回环和保留地址；阻止 Service Worker、WebSocket、弹窗和下载。

需要检查自己的本地页面时，显式启动：

```powershell
.\start.ps1 -Port 8000 -AllowLoopback
```

这只额外允许回环地址，不开放 10/172.16/192.168 等内网网段。只在检查受信本地页面时启用。浏览器仍使用系统资源；地址校验不能替代操作系统隔离。本工具使用账号登录与记录所有权隔离，仍必须绑定 127.0.0.1，不能直接开放公网服务。

## 数据与测试

总览默认以柱状图展示最新任务实际勾选的审查细则和问题数量；传统布局与 AI 同质化按任务业务分别统计。“近 7 次审查”展示同一业务最近至多七次完整结果的高、中、低趋势，严重级别并入高。计数来自报告使用的归并后问题记录；已检查无问题显示 0，尚无完整结果显示 —，不以 0 代替缺失数据。曲线连接审查批次，并非连续时间测量。

总览可见时自动检查真实数据更新：有排队或运行中任务时约每 2 秒一次，否则约每 5 秒一次；隐藏页面暂停请求，离开总览停止刷新。新任务默认回到“本次审查”。统计随历史接口返回，无需逐条下载完整报告，也不依赖 Redis。

任务、状态和报告保存在 `data/scans.sqlite3`，截图保存在 `data/<scanId>/`；刷新页面可恢复报告和历史。服务中断后的运行中任务会标为失败。界面“已查看”标记仅保留于当前会话。URL 查询参数和截图可能包含敏感内容，请按自己的保留策略清理本地 data 目录。

```powershell
New-Item -ItemType Directory -Force test-results | Out-Null
python -m pytest tests benchmark/tests -q --basetemp=test-results/unit
python -m pytest tests/test_upload_component.py tests/test_browser.py -q --run-browser --basetemp=test-results/browser
```

真实浏览器测试只访问 `tests/fixtures/` 的本地已知样例，覆盖原有几何规则、新增传统布局规则、正常页面及可滚动容器、截图、历史恢复和取消。测试需要允许启动本地浏览器和本地 socket；受限环境可用 `--basetemp test-results/独立目录名`。

## 模块

`frontend/` 保留现有工作台及 service 层；`backend/main.py` 为接口和本地静态服务，`scanner.py` 编排浏览器任务，`dom_snapshot.js` 采集几何信息，`rules.py` 执行规则，`security.py` 控制出站请求，`storage.py` 管理 SQLite。设计调整记录见 `DESIGN_SYSTEM.md` 和 `DESIGN_PLAN.md`；已确认但尚未处理的问题记录在 `docs/技术债与迭代待办.md`。

原有策划案、学术评估和技能文件继续保留。详细接口见 `backend/README.md` 与 `/openapi.json`。

## 清理与维护

当前工作台继续使用 `frontend/index.html` 加载的原生脚本及样式；`data/` 是私有运行数据，不要删除。
历史运行输出、旧截图预览和临时脚本已清理；测试、Benchmark 样例及评分实现继续保留。新测试输出写入已忽略的 `test-results/`，新 Benchmark 输出也不提交 Git。

主交接记录和清理验证结果见 [审查修正与交接](docs/2026-11-02-审查修正与LLM接入交接.md)。

## 工程一致性约定

目录与配置归属、前后端协作及 Git 交付规则见 [CONSISTENCY.md](CONSISTENCY.md)。
