# Codepolit 更新方案导航

本目录为2026-11-16起草、2026-11-17完成最终核对的方案交付，不代表功能已实现。

**最新修订：** 用户视频参考已明确需要真实GPU三维渲染。[真实三维修订](2026-11-17-real-3d-amendment.md)优先于原方案的CSS3D路线；原UI仅作面板布局参考，旧契约/DDL需按修订升级后才能实施。

**桌面外壳已确定：** 采用独立桌面编辑器，推荐Electron+Python子进程，Windows安装器方案见[桌面打包设计](2026-11-17-desktop-packaging.md)。

- [完整更新方案](2026-11-16-update-spec.md)：目标、现有基础、软件/下载、依赖、架构、目录、路由、API、数据库、安全、权限、UI、优化与验收。
- [UI交互设计稿](ui-design.html)：本地HTML演示；可切换二维/三维示意、修改按钮属性、查看三个导入入口；不连接后端。
- [数据库DDL草案](schema.proposed.sql)：10个editor表，仅在内存SQLite验证，不对真实data执行。
- [前端与动作契约草案](contracts.proposed.ts)：单一编辑模型、适配器、命令和预览消息类型。
- [代码骨架与运行约定](code-scaffold.md)：Pydantic/路由骨架、保存事务、React适配调用和待实施运行命令。
- [逐项实施计划](../superpowers/plans/2026-11-16-3d-editor.md)：8个可验收任务；当前未开始执行。
- [本轮验证记录](VALIDATION.md)：明确已验证与未验证项。

主方案建议GrapesJS为候选编辑核心，React为编辑器界面，3D为共用组件数据的派生视图。底座、安全iframe与坐标映射通过P0后，才继续完整集成；没有预先承诺复杂页面无损导入。
