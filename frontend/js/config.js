/* CodePilot Frontend Inspector — 应用配置 */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});

  CodePilot.config = {
    /** 演示模式：true = 使用 Mock 数据；false = 请求真实 API（默认） */
    DEMO_MODE: false,

    /** 暂存的 P1 → P2 SVG 背景形变。代码保留，当前页面端关闭。 */
    ENABLE_WORKSPACE_MORPH: false,

    /** 真实接口基地址（DEMO_MODE=false 时使用，具体路径见 README / 设置页） */
    API_BASE: '/api',

    VERSION: '0.2.0',
    BUILD: 'layout-inspector',

    BRAND: {
      name: 'CodePilot',
      sub: 'Frontend Inspector',
      title: '前端网页审查'
    },

    /** 传统布局审查只暴露 8 个用户可选项；原四项能力已并入其中。 */
    CHECK_TYPES: [
      { id: 'text-clipping', module: 'geometry', label: '文本溢出与裁切', desc: '检查长文本、失效省略和不可见裁切。' },
      { id: 'media-sizing', module: 'geometry', label: '图片与 SVG 尺寸', desc: '检查媒体超出容器、视口或导致布局膨胀。' },
      { id: 'resource-failures', module: 'geometry', label: '静态资源加载', desc: '区分 HTTP 错误、网络失败与图片未加载。' },
      { id: 'scroll-anomaly', module: 'geometry', label: '页面边界与滚动', desc: '合并检查页面溢出、元素越界、异常裁切及跨视口变化。' },
      { id: 'box-model', module: 'geometry', label: '盒模型与输入框', desc: '检查表单控件及 padding、border 引起的实际越界。' },
      { id: 'table-overflow', module: 'geometry', label: '表格溢出', desc: '区分正常横向滚动与关键列不可访问。' },
      { id: 'click-target', module: 'geometry', label: '疑似遮挡', desc: '通过实际命中采样检查关键按钮、链接和标题是否被其他元素覆盖。' },
      { id: 'motion-focus', module: 'geometry', label: '减少动画偏好', desc: '模拟减少动画偏好，比较页面实际运行中的长动画。' },
      {
        id: 'template-aesthetic',
        module: 'design',
        label: '模板化结构',
        desc: '识别重复卡片、等权网格和居中标题等同质化结构。'
      },
      {
        id: 'ai-style-signals',
        module: 'design',
        label: 'AI 感装饰信号',
        desc: '检查胶囊、渐变、阴影和宽字距标签的组合；不判断生成来源。'
      },
      { id: 'redundant-copy', module: 'design', label: '冗杂赘述', desc: '检查重复说明、无意义注释、过程性文字，以及过量难懂的防御性补充。' },
      { id: 'typography-patterns', module: 'design', label: '排版模板化', desc: '检查标题层级、行长、字重、居中比例与字距的重复模式。' },
      { id: 'axe-accessibility', module: 'design', label: '无障碍检查', desc: '检查文字对比度、图片替代文本、表单标签、按钮名称与 ARIA 语义。' },
      { id: 'generic-illustrations', module: 'design', available: false, label: '图标与插图同质化', desc: '检查通用图标、重复插图及与内容缺少关联的装饰背景。' },
      { id: 'generic-copy', module: 'design', available: false, label: '文案模板化', desc: '检查空泛价值主张、重复行动按钮及产品信息缺失。' },
      { id: 'cross-page-consistency', module: 'design', available: false, label: '跨页面一致性与相似度', desc: '对比组件、设计样式、页面结构及参考页面中的相似位置。' }
    ],

    /** 支持的视口（示例尺寸，后续可由配置服务提供） */
    VIEWPORTS: [
      { id: 'desktop-1440', label: '桌面 1440', size: '1440 × 900', group: 'desktop' },
      { id: 'desktop-1280', label: '桌面 1280', size: '1280 × 800', group: 'desktop' },
      { id: 'desktop-1024', label: '桌面 1024', size: '1024 × 768', group: 'desktop' },
      { id: 'mobile-390', label: '手机 390', size: '390 × 844', group: 'mobile' },
      { id: 'mobile-375', label: '手机 375', size: '375 × 812', group: 'mobile' }
    ],

    DEFAULT_VIEWPORTS: ['desktop-1440', 'mobile-390'],
    DEFAULT_CHECKS: ['text-clipping', 'media-sizing', 'resource-failures', 'scroll-anomaly',
      'box-model', 'table-overflow', 'click-target', 'motion-focus'],

    /** UI 文案集中管理，避免散落硬编码 */
    COPY: {
      demoTag: '演示数据 · Mock',
      demoTagShort: '演示数据',
      demoBanner:
        '当前为前端原型演示：扫描结果、AI 修复建议与验证结论均由本地示例数据生成，不代表真实检测能力。',
      fixDemoBanner: 'AI 建议为演示生成内容；接受/拒绝操作只更新界面状态，不会修改任何真实代码。',
      verifyDemoBanner: '验证结果为模拟结论；“通过”指指定模拟测试验证通过，不代表页面绝对无缺陷。',
      scanFailTip: '仅审查你有权访问的目标；演示模式下不会发起任何真实网络请求。'
    }
  };
  CodePilot.config.viewportOf = function (id) {
    return CodePilot.config.VIEWPORTS.find(function (vp) { return vp.id === id; }) || CodePilot.config.VIEWPORTS[0];
  };
})(window);
