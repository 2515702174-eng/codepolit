# CodePilot Calibration Icons

## 视觉语法

- 统一使用 `24×24` viewBox、`1.75px` 描边、圆端点和圆连接。
- 开放的四角用于表达视口、取景、边界和审查范围。
- 短刻度、十字轴和局部强调线用于表达测量结果或当前动作。
- 图标默认单色；`.icon-accent` 只标记被测对象、当前动作或结果，不做随机双色装饰。
- 正文按钮显示 16px，导航显示 20px，视口与检查项显示 22px，品牌显示 24px。
- 禁止混入 emoji、实心图标、不同描边粗细或无语义的装饰线。

## 分类

后端分类和二十领域扩展：contract（契约）、identity（认证）、ownership（归属）、fields（字段）、database（存储/模型）、inputBoundary（输入边界）、callback（回调）、agent（工具边界）、workflow（闭环）、stateMachine（状态图）、consistency（一致性）、recovery（恢复）、job（异步）、budget（预算）、environment（环境）、supplyChain（依赖）、deployment（发布恢复）、observability（观测）、regression（回归）。Projects 使用 folder；两类后端工作台分别使用 shield / database。

这些图标与现有 Calibration 组件共享同一生成函数。后端目录中的 iconName 只是固定图标键，前端不接受材料提供 SVG；模块导航、标题和报告都从 ui.icon() 取图。仍保留文字标签，图形对读屏隐藏，不单靠图标表达分类或状态。

- 品牌与导航：`logo`、`chart`、`scan`、`doc`、`clock`、`settings`。
- 审查对象：`monitor`、`phone`、`overflow`、`bounds`、`layers`、`responsive`、`eye`。
- 操作：`plus`、`arrowLeft`、`external`、`upload`、`copy`、`play`、`refresh`、`wrench`。
- 状态：`check`、`x`、`alert`、`info`、`shield`。
- AI 演示能力：`sparkle`，只允许出现在明确标注为 AI 的功能中。

## 实现

图标集中定义在 `frontend/js/ui/components.js`，由 `ui.icon(name)` 输出。导航、页面工具和反馈组件必须复用同一来源，禁止在业务页面重新内联另一套 SVG。

完整样张见 `frontend/icon-preview.html`。
