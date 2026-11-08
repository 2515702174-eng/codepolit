# CodePilot 工程一致性约定

本文记录仓库目录、配置归属、前后端接口与交付约定。修改相关实现时同步维护本文和对应说明；视觉规范以 DESIGN_SYSTEM.md 为准，设计方案以 DESIGN_PLAN.md 为准，接口实现以 backend/main.py 与运行时 /openapi.json 为核对依据。

## 当前技术栈

主应用为 Python FastAPI + Playwright 后端，以及零构建的原生 HTML/CSS/JavaScript 前端。根 package.json 仅声明 axe-core，供扫描器读取；目前主应用没有 React/Vite 构建流程，也没有 Dockerfile 或 Compose 定义。未来引入时需同时更新启动、依赖及构建说明。

## 目录与配置归属

```text
CodePilot/
├── backend/                 FastAPI、浏览器采样、审查规则、鉴权与存储
│   ├── config.py            路径、视口、检查项和上传/导入限制
│   └── scan_settings.py     环境变量驱动的浏览器与扫描调优、范围校验
├── frontend/                原生工作台、样式、资源与脚本
│   └── js/config.js         前端运行模式、API 相对地址与展示配置
├── tests/                   自动化测试；fixtures/ 为应提交的测试样例
├── benchmark/               基准实现、评分代码与 cases/ 固定样例
│   ├── tests/               基准评分测试
│   └── results/             本地生成结果，忽略
├── docs/                    工程交接、整改记录与专题说明
├── skills/                  项目保留的技能参考资料
├── design/                  设计资料目录（按实际文件维护）
├── constellation-web/       独立嵌套 Git 仓库；主仓库记录 gitlink
├── review-evidence/         复核证据；当前已有被 Git 跟踪的文件
├── data/                    私有运行数据库、上传与截图，忽略
├── test-results/            测试报告及截图，忽略
├── requirements.txt         Python 依赖范围
├── requirements.lock.txt    锁定的 Python 安装依赖
├── package.json             axe-core 依赖声明
├── package-lock.json        Node 依赖锁定文件
├── pytest.ini               默认测试目录及浏览器标记
├── start.ps1 / start.cmd    本地启动入口
├── .gitignore               本地环境、缓存、报告与私有数据忽略规则
└── CONSISTENCY.md           本工程一致性约定
```

目前没有根目录 config/；配置分布在上述三个实际文件中，不为文档描述而新增空目录。若日后集中迁移到 config/，应同步调整导入路径、启动入口、测试及本文。

后端路径和扫描调优通过 CODEPILOT_* 环境变量覆盖；以 config.py、scan_settings.py 及启动脚本实际读取的变量和默认值为准。前端 config.js 会发送给浏览器，只能保存可公开配置，不能放密码或 API Key。忽略 .env 不代表应用自动加载它，当前启动方式仍应按 README 设置环境变量。

## 前后端与配置变更约定

- API 请求统一经过 frontend/js/services/；默认使用同源 /api，避免在页面脚本中散落本机端口。
- 调整视口、检查项标识、任务状态、报告字段或错误行为时，核对后端实现、前端配置/调用方、测试与接口文档；保留兼容项时注明原因。
- 调整扫描限制时保留环境变量范围校验；真实数据与演示数据的切换以 frontend/js/config.js 为准。
- 视觉与交互调整核对 DESIGN_SYSTEM.md；工程交接记录放 docs/，不以历史记录替代当前实现核对。

## Git 与本地数据

提交源码、测试及基准样例、资源、依赖锁定文件和必要配置。不要整目录忽略 tests/、benchmark/cases/、backend/、frontend/ 或未来的 config/。

.gitignore 排除 data/、本地浏览器状态、测试/基准运行产物、环境文件、日志和缓存；保留 .env.example、.env.sample、.env.template 模板入口，模板内只能放占位值。Docker 定义应提交，本地 override 文件默认忽略。项目当前没有 Docker 部署流程。

.gitignore 不会停止跟踪已入库文件。发现真实凭据后应先停止分享并处理凭据轮换，再由维护者决定索引和历史处理方式；不要把实际密钥写入问题单或文档。review-evidence/ 与已有 ZIP 文件没有被一概忽略，分享前需人工确认其中没有私人页面、账号或截图数据。

constellation-web/ 当前以 160000 模式记录为 gitlink，根目录未发现 .gitmodules；它的源码不会随主仓库普通文件一起完整提交。发布前由维护者决定是否配置为正式子模块或采用其他管理方式，本次不修改其内容与 Git 结构。

## 验证与维护

依赖与启动步骤见 README.md。按改动范围运行单元测试；涉及采样、页面与上传交互时再运行对应浏览器测试。完整命令沿用 README 中指定的测试产物目录，例如：

```powershell
python -m pytest tests benchmark/tests -q --basetemp=test-results/unit
python -m pytest tests/test_upload_component.py tests/test_browser.py -q --run-browser --basetemp=test-results/browser
```

修改忽略规则后使用 git check-ignore --no-index 核对本地环境应被忽略、源码/配置/样例应被保留，并使用 git ls-files -ci --exclude-standard 检查已跟踪但符合忽略规则的文件。本次仅修改文档和忽略规则，不改变应用运行行为。
