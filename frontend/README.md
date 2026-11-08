# CodePilot 前端工作台

原生 HTML/CSS/JavaScript，零构建，Hash 路由。沿用已有侧栏、页面组件、状态层与服务层；本轮接入真实 FastAPI/Playwright 后端。

## 运行

从仓库根目录运行 start.ps1，或 python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000，然后访问 http://127.0.0.1:8000 。真实模式不能通过双击 index.html 或单独静态服务器完整运行。

## 页面与状态

- 总览：读取真实历史与最近一次报告。
- 新建审查：提交 URL、视口和检查项；真实模式不显示模拟异常。
- 扫描进度：轮询真实任务，可取消或重新连接。
- 审查报告：真实问题、规则筛选、双栏证据、采样截图、覆盖与限制说明。
- 历史记录：来自 SQLite，刷新后保留。
- 设置：运行状态、本地数据说明和 OpenAPI JSON。
- 修复与验证：保留旧页面源码以便后续扩展；真实模式隐藏导航，直接访问时显示后续能力说明。

## 对接

js/config.js 的 DEMO_MODE 默认为 false，API_BASE 为 /api。apiClient 统一处理超时、校验错误与同源请求头。store 从后端刷新历史并获取报告；sessionStorage 仅保留当前报告/待完成任务指针。

mock/mockData.js 保留历史原型资料，真实模式下立即返回，不创建 Mock 数据。真实检测没有静默回退到演示结果的逻辑。

## 设计与验证

保留 tokens.css 的深色与青色品牌方案，以及原有线性 SVG 图标。本轮放大小字号、压缩手机视口选项、调整触控区域、隐藏重复操作与未交付入口。视觉复核见 ../docs/前端视觉复核与调整.txt；设计约束见根目录 DESIGN_SYSTEM.md 和 DESIGN_PLAN.md。

真实端到端测试覆盖 URL 提交、进度、报告、截图、刷新恢复和 375px 手机布局。运行 python -m pytest -q --run-browser，截图位于 test-results/screenshots/。

遮挡和响应式结果为启发式线索；规则评分不是正确概率。自动修复、源码写入、WXML、真机模拟和完整交互审查尚未交付。
