# 工程一致性约定

本轮新增约定仅描述实际实现：原生 HTML/CSS/JS，FastAPI 与 SQLite；不引入其他前端框架或队列服务。

网页扫描仍由 backend/scanner.py 管理；后端契约审查由 backend/backend_review 独立管理，共用 scans.sqlite3 文件但使用独立 backend_review_* 表。数据库迁移版本独立，不修改旧扫描 JSON。

所有新接口复用登录会话与同源写保护。owner 来自会话，项目和任务逐项归属校验。任务材料不接受本地路径。对外 camelCase，输入模型通过 Pydantic alias 转换为 Python snake_case。

单进程、单 worker；数据库为任务事实来源。终态不允许调度器覆盖，重启不重放未完成任务。已实现规则与长期领域目录分开计数。

禁止读取、搜索和写入 .env 系列文件；只从进程环境读取配置。不提交、推送、部署或覆盖用户已有改动。测试数据库与输出只放 test-results，不触碰 data。
