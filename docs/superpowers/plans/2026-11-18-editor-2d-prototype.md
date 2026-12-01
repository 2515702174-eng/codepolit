# 2D 组件拖动原型 Implementation Plan

> 本轮按用户“先实现2D化”授权，由当前会话直接实施；不自动提交。
**Goal:** 长按拖动、蓝色选择框、红色重叠/越界框及父子关系更新。
**Architecture:** 原生 JS 独立原型，共享组件数据 + 无 DOM 几何模型 + DOM 渲染器。嵌入现有 Hash 路由；不替代既有 React/GrapesJS/真实 GPU 三维长期规划。
**Tech Stack:** HTML/CSS/JavaScript、Node 内置测试、现有 Python Playwright。
**Spec:** 本次用户交互需求及 docs/3d-editor/README.md；以下原型规则是本轮实现范围。

## Global Constraints
- 不读取、搜索或写入 .env 系列文件；不接触真实 data；保留既有未提交改动。
- 本轮使用内置合成页面，不实现 URL 导入、后端存储或任意代码执行。
- 长按阈值350ms，提前移动超过8px取消；完全进入容器才换父级。
- 松手仍跨越原父级边界则回滚；普通重叠可保留并提示。
- 原父容器与后代不计普通碰撞；父子变更保持世界坐标不跳动。
- 位置相对父级，画布1000×680，数值调整宽高至少24px。
- JSON仅导出，尚未提供导入或自动保存，刷新丢失编辑。

## Review Focus
- 捕获丢失、Esc、触摸取消应恢复拖动前状态。
- 滚动过程中坐标映射应正确。
- 容器与后代禁止形成循环。
- 层级更新后撤销/重做应同时恢复坐标与关系。
- 窄视口只让画布内滚动，不撑宽整个页面。

## Tasks
- [x] 创建 frontend/js/editor2d/model.js；提供 initial/get/rect/ancestors/feedback/reparent，测试 tests/editor2d-model.test.cjs。
- [x] 创建 frontend/js/editor2d/editor.js、frontend/css/editor-2d.css、frontend/editor-2d.html；接入 frontend/index.html 和 frontend/js/router.js。
- [x] 运行 node --test tests/editor2d-model.test.cjs，验证边界、碰撞、世界坐标与循环检测。
- [x] 运行 D:/Danaconda3/envs/Codepilot/python.exe tests/verify_editor2d_browser.py，验证真实鼠标交互并截图。
- [x] 审阅代码、修复问题，并记录验证与使用限制。

不新增依赖，不自动提交/推送。正式编辑工程仍按原设计独立落地。


