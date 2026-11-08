# CodePilot Calibration Icons

## 视觉语法

- 统一使用 `24×24` viewBox、`1.75px` 描边、圆端点和圆连接。
- 开放的四角用于表达视口、取景、边界和审查范围。
- 短刻度、十字轴和局部强调线用于表达测量结果或当前动作。
- 图标默认单色；`.icon-accent` 只标记被测对象、当前动作或结果，不做随机双色装饰。
- 正文按钮显示 16px，导航显示 20px，视口与检查项显示 22px，品牌显示 24px。
- 禁止混入 emoji、实心图标、不同描边粗细或无语义的装饰线。

## 分类

- 品牌与导航：`logo`、`chart`、`scan`、`doc`、`clock`、`settings`。
- 审查对象：`monitor`、`phone`、`overflow`、`bounds`、`layers`、`responsive`、`eye`。
- 操作：`plus`、`arrowLeft`、`external`、`upload`、`copy`、`play`、`refresh`、`wrench`。
- 状态：`check`、`x`、`alert`、`info`、`shield`。
- AI 演示能力：`sparkle`，只允许出现在明确标注为 AI 的功能中。

## 实现

图标集中定义在 `frontend/js/ui/components.js`，由 `ui.icon(name)` 输出。导航、页面工具和反馈组件必须复用同一来源，禁止在业务页面重新内联另一套 SVG。

完整样张见 `frontend/icon-preview.html`。
