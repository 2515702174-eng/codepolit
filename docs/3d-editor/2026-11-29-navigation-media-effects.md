# 导航组件、动效与图片导入交付

## 本轮实现

组件库新增导航栏、面包屑、标签切换、滑动轮播、步骤条和提示条。目前共 27 种基础组件，加上 10 种外观变体，共 37 个可选条目。组件采用原生 HTML/CSS；本轮没有引入第三方 UI 框架运行依赖。

标签支持点击及方向键、Home、End 切换。轮播支持前后按钮、圆点、键盘、鼠标拖动、触屏横向滑动，以及可配置的自动播放、暂停和播放间隔。鼠标悬停、内部获得焦点、页面隐藏时暂停自动切换。系统要求减少动画时，关闭自动播放并取消组件动画。

属性栏新增呼吸、旋转、闪烁、淡入和时长配置。顶层组件可设置吸顶及顶部距离。吸顶作用范围为导出页面自身的画布滚动容器，支持运行预览；嵌套组件需要先移到页面顶层。

新增“运行预览”，在独立沙盒 iframe 中测试真实交互。编辑画布仍用于选中、拖动和调整尺寸。

## HTML 导入、修改、导出

可粘贴或选择 HTML 文件导入，在右侧 HTML 面板修改并应用；选择组件时高亮对应代码。导入的简单文本、标题、按钮、链接和图片可继续从属性栏修改；复杂结构通过 HTML 面板编辑。

React JSX/TSX 和 Vue SFC 延续静态结构导入能力。动态表达式和行为有转换限制，并提供确认提示；不会执行导入内容里的脚本，也不编译完整框架项目。

导出支持 HTML 片段和完整页面。本轮加入组件及画布标识元数据，使本工具导出的页面可以再次导入，保留组件类型、图片和动效设置。导入会重新规范化内容，不承诺任意网页源码的逐字往返一致。

基本组件仍无需脚本；标签、轮播、吸顶导出时附带固定的原生交互脚本，无需 React/Vue 或外部 CDN。片段粘贴到其他网站时，宿主必须保留相应样式及脚本；限制内联脚本的 CSP 需由宿主采用其允许的脚本部署方式。编辑器的运行预览使用本地脚本资源，未放宽项目现有 CSP。

## 图片添加

- 顶部“添加图片”：本地文件选择，支持多张。
- 将本地图片拖入画布。
- 从剪贴板粘贴图片（在文本框编辑时不拦截粘贴）。
- 属性栏替换选中的图片，或填写图片地址。
- 图片适配支持裁切铺满、完整显示、拉伸。

本地支持 PNG、JPEG、WebP，单张最多 5 MB、2400 万像素，每批最多 6 张。校验图片内容后压缩为最长边不超过 1600 px 的 WebP，保留透明度，直接嵌入 HTML，无需图片上传服务；页面内嵌图片总量有约 16 MB 限制。GIF、SVG 暂不在本地上传范围。HTML 导入允许包含内嵌图片的较大文件，非图片代码仍保持大小限制。

## 参考及后续候选

本轮参考官方组件文档的常见模式，自行实现原生组件：

- [daisyUI Navbar](https://daisyui.com/components/navbar/)
- [daisyUI Carousel](https://daisyui.com/components/carousel/)
- [shadcn/ui Carousel](https://ui.shadcn.com/docs/components/carousel)
- [Web Awesome Carousel](https://webawesome.com/docs/components/carousel/)
- [Element Plus Carousel](https://element-plus.org/en-US/component/carousel.html)

建议下一批考虑侧边导航、页脚、返回顶部、下拉菜单、弹窗、抽屉、工具提示、骨架屏和时间轴；这些不属于本轮已实现功能。布局仍基于现有的绝对定位画布。

## 验证

新增自动化覆盖图片选择、替换、嵌入导出、再次导入、拖放、粘贴、无效文件拒绝；以及标签、轮播按钮、鼠标拖动、自动播放与暂停、吸顶、减少动画偏好、生产 CSP 下的预览、导入后文字修改。

验证命令：

```text
node --test tests/editor2d-model.test.cjs tests/editor2d-components.test.cjs tests/editor2d-extras.test.cjs
D:/Danaconda3/envs/Codepilot/python.exe tests/verify_editor2d_media_effects.py
D:/Danaconda3/envs/Codepilot/python.exe tests/verify_editor2d_import.py
D:/Danaconda3/envs/Codepilot/python.exe tests/verify_editor2d_components.py
D:/Danaconda3/envs/Codepilot/python.exe tests/verify_editor2d_resource_design.py
D:/Danaconda3/envs/Codepilot/python.exe tests/verify_editor2d_browser.py
D:/Danaconda3/envs/Codepilot/python.exe tests/verify_editor2d_viewport.py
```

上述验证均通过：13 项 Node 测试，以及 6 组浏览器验证。JavaScript 语法检查与本轮涉及的已跟踪文件差异空白检查通过。未运行无关的后端全量测试。

未访问环境变量配置文件；未修改后端策略。
