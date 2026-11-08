# 后端使用与接口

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
