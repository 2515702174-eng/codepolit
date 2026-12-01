# 源码静态导入与HTML检查器
日期：2026-11-29。范围由用户确认：粘贴JSX/TSX或Vue SFC，先导入静态结构，明确提示动态逻辑限制。

## 使用
- 顶部“导入代码”：选择HTML、React JSX/TSX或Vue SFC，粘贴源码或选择.html/.htm/.jsx/.tsx/.vue文件。
- “解析预览”识别组件并列出限制；存在警告时勾选确认后才能“导入画布”。导入会替换当前画布，可撤销。
- 右侧默认HTML页签，显示当前页面的规范化HTML；选中组件时高亮对应节点及其子树。
- 修改HTML后，“应用HTML”进入同一解析/确认流程；支持直接增加、删除或修改HTML元素。
- “还原”撤销尚未应用的源码草稿；画布选择/移动不会覆盖草稿。
- 属性页签继续编辑坐标、尺寸和CSS。导入组件的内容通过HTML编辑，内容属性只读，避免显示与底层markup不一致。
- 后续仍导出原生HTML，而不是恢复原始React/Vue源码。HTML检查器的data-cp-*用于内部选中映射，普通HTML导出不包含这些编辑映射。

## 支持与限制
- HTML支持常见静态标签、行内/内嵌CSS，测量当前固定视口布局，转换为绝对定位组件。
- 表单、按钮、链接、列表、表格、折叠面板等原生子树作为整体组件导入，普通容器的子元素可单独选择。
- React使用@babel/parser解析JSX和TypeScript语法，支持单个静态返回的组件、Fragment、字面量属性及静态style对象。
- Vue使用官方compiler-sfc/compiler-dom解析template和CSS。
- 不执行React/Vue脚本、Hook、事件、循环、条件、插值、依赖加载或自定义组件逻辑；动态内容使用明确占位，自定义组件不展开；在解析结果中提示。
- 不支持完整工程导入、构建执行、依赖安装、SCSS/Pug预处理或源码双向还原。
- HTML和CSS净化会移除脚本、事件、不支持标签/属性、不安全URL、编辑器保留标识和外部CSS资源。图片测量不加载远程内容。
- CSS转换不是完整CSS引擎持久化：响应式、伪元素、复杂选择器、动画、多重阴影/四边不同值等可能不完全保留，导入预览会提示。请结合画布检查。
- 使用allow-same-origin且不允许脚本的隐藏sandbox iframe测量布局，并设置default-src none的子文档CSP。不放宽原应用CSP，不执行源代码。
- 源码上限250KB，原始DOM最多600元素，可编辑节点最多200，页面/组件最大4000px。
- 文件先检查扩展名和大小再读取，拒绝.env及其他不支持文件。源码仅在浏览器内存处理，无上传服务或真实业务请求。

## 浏览器接口
CodePilot.editor2d.importSource({source,format:'html'|'react'|'vue',acceptWarnings:false})
返回Promise。无警告时应用导入；有警告且未确认时返回committed:false及scene/warnings；显式acceptWarnings:true后提交。
Editor2DImport.parseSource(source,format)只解析，返回scene/warnings，不修改编辑器。
Editor2DImport.serialize(scene)返回规范化HTML及组件ID到字符范围的映射，用于选中高亮。
以上是本地编辑器接口，本轮没有增加FastAPI上传/执行接口。

## 文件与依赖
- frontend/js/editor2d/source-parsers.entry.js：React/Vue源码适配器。
- frontend/js/editor2d/source-parsers.bundle.js：离线解析器包，约1MB，不依赖CDN。
- frontend/js/editor2d/importer.js：净化、布局采样、模型转换和HTML映射。
- tools/editor-import/package.json/package-lock.json：隔离依赖并锁定版本，不修改根依赖。
- tools/editor-import/build.mjs：在仓库根目录执行node tools/editor-import/build.mjs重建解析器。
- 安装依赖：npm ci --prefix tools/editor-import。Babel/Vue许可证在tools/editor-import/licenses，构建包保留法律注释。
- 官方API参考：https://babeljs.io/docs/babel-parser 、https://github.com/vuejs/core/tree/main/packages/compiler-sfc 。

## 验证
- 10项模型/组件单元测试通过。
- tests/verify_editor2d_import.py：HTML/TSX/Vue、原生HTML新增、选中高亮、代码回写、撤销、警告确认、脚本不执行、错误/体积限制、JSX文件选择均通过。
- CSS/HTML导出、旧拖动/换父级、停靠/缩放、组件资源面板、登录双入口浏览器回归通过。
- 修复小尺寸原生控件被编辑器工具栏最小高度影响的问题；停靠宽度变化保持画布中心；规范化往返保留选中ID、名称、padding和基础阴影/hover。
- 未运行完整后端测试；未迁移数据库、提交或推送。不访问.env系列文件。

