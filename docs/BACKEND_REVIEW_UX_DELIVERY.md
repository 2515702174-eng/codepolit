# 后端审查录入整改交付（2026-11-16）

## 本轮变更

- 两类工作台共用服务端 materialsSchema 生成中文表单，支持标量、枚举、列表和嵌套材料；没有引入前端框架或新服务。
- 表单、JSON 高级编辑双向同步；切换专项保留页面内草稿，非法 JSON 保留原文，离页仍不持久保存草稿。
- 必需布尔值默认未核对；缺失和数值/格式错误在提交前按专项及字段定位。客户端辅助校验不替代后端严格校验。
- 默认仅选择结构读取；编辑材料后选中对应专项，可手动取消。导入包带 checks 时恢复选择，否则仅选择包内有材料的专项。
- 项目、接口文档和专项按步骤排列；手机以选择框切换专项；完全没有输入材料时拒绝创建空任务。
- API、数据库及审查规则语义不变，仍仅核对材料；合成示例折叠展示且仅由用户主动填入。

## 验证结果

使用现有 `D:/Danaconda3/envs/Codepilot/python.exe`：

```powershell
python -m pytest tests/test_backend_review.py tests/test_backend_review_static.py tests/test_backend_review_reliability.py tests/test_backend_review_browser.py tests/test_backend_review_reliability_browser.py -q --run-browser --basetemp=test-results/review-refresh-verified
```

结果 93 passed。手机布局再调整后，复跑其中两个浏览器文件：3 passed。存在 1 个既有 Starlette/httpx 弃用警告。受限环境本地 socket 测试阻塞，经沙箱外执行完成；没有修改 Python 环境或依赖。

新增浏览器案例验证：未核对布尔值不能提交；正确填写的非 root 要求与实际 root 运行会产生一条材料冲突；非法 JSON 切换后仍可恢复；手机选择专项后草稿仍在；嵌套工作流通过表单生成真实结构。既有案例验证两分类导入、权限隔离、取消/幂等、报告刷新、历史及材料项目兼容。

1440、768、390px 的实测截图位于 `test-results/guided-review-ui/`，无页面横向溢出。语法检查通过；样式技能 lint 无 FAIL，保留的提示为工作台上下文标签及代码/ID 等宽字体。浏览器风格检查针对已登录合成会话的静态快照，不能替代上述交互测试；保留既有品牌色板。移动导航抽屉是既有浮层，允许其阴影，不将其当作工作台面板问题。

## 本地使用与未验证边界

沿用根 README 的本机启动方式，使用一个 worker。进入 `#/backend-review` 或 `#/backend-reliability`，选择/创建项目，再导入接口文档或添加专项材料。可靠性 B2–B12 可不提供接口文档；接口安全分类仍需接口文档。

测试使用合成账号、材料和 test-results 下的隔离数据库，没有操作现有 data。没有读取环境文件、提交或推送代码，也没有部署远端。Docker 构建、真实硬件资源占用、备份恢复演练和公网服务均未验证，不据此声称生产就绪。项目定位与机会评审见 `2026-11-16-项目评审与本地交付.md`。
