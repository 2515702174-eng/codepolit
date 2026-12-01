# 独立桌面编辑器与Windows打包方案

2026-11-17，用户已选择独立桌面编辑器。本文确定应用外壳，优先于此前“桌面或网页待定”的描述；本轮不安装依赖、不生成安装包。

## 推荐交付

首版使用Electron外壳、React/Three.js编辑界面、现有Python/FastAPI独立子进程、SQLite本地数据。Electron自带Chromium，通过GPU渲染三维，不要求用户打开Chrome，也不等同于改用Unity原生引擎。选择理由是保留现有React/Python能力、固定渲染运行时；代价是包体较大，需要随Electron更新安全补丁。Tauri不作为首版并行方案。

Windows x64优先。electron-builder打NSIS按用户安装的Setup.exe；保留unpacked目录包供调试，非必须提供单文件便携版。构建工具候选不与Electron Forge同时维护；如改用官方推荐的Forge，单独调整安装器流程即可，不影响应用结构。

## 打包内容与流程

1. Vite生成editor-web/dist静态资源，Three.js、字体和许可允许的基础模型随包，不依赖在线CDN。
2. 为后端建立专用入口，PyInstaller使用onedir方式收集Python解释器、运行依赖、Playwright驱动、必要规则与axe-core脚本，输出codepolit-backend.exe及依赖目录。不把开发机完整Conda目录、个人data或环境文件放入安装包。
3. Playwright采样浏览器单独处理：要么随完整包附带其版本匹配的Chromium，要么首次使用网页导入时显式下载并校验。首版推荐完整离线包。Electron自带Chromium并不自动等于Playwright可用浏览器，不能省略兼容测试或随意共用二进制。
4. electron-builder的extraResources携带后端onedir目录、采样浏览器、规则和许可声明；这些文件放在app.asar之外，以便操作系统执行。asar打包不是加密或防逆向措施。
5. Electron主进程从固定resources路径启动后端，隐藏控制台，监听仅回环动态空闲端口，健康检查通过才打开编辑器。端口/进程信息由父子进程握手传递；设置启动超时与可诊断错误，不自动杀占用8000的其他程序。
6. 应用退出先停止新任务与等待有限时间，再终止自身后端/采样浏览器进程树，不影响用户原有Chrome或本机服务。
7. 打包Windows x64安装器，在没有Node/Python/Conda/Chrome的测试环境验证新建、导入、3D渲染、保存、重启和卸载。

整个包体大小和显卡兼容性在第一版构建后测量，不能预先承诺几十MB。跨平台需要各平台构建/测试；Windows产物不能直接作为macOS应用。

## 安装目录与用户数据

程序二进制与静态资源只读。数据库、项目模型、图片与日志放在Electron app.getPath('userData')的Codepolit子目录，绝不写安装目录或随升级覆盖。生产后端通过进程环境变量接收该数据目录，不读取环境文件。开发仍使用D:\codepolit，但发行包中不能硬编码这个路径。

第一次导入原有开发项目使用用户显式选择的备份/项目包，不自动扫描旧data目录。数据库迁移前使用backup API；卸载默认保留用户项目，彻底清理需明确选择。首次更新机制采用手动下载新安装器，签名、版本兼容与恢复验证完成后再增加自动更新。

## 桌面安全增量

BrowserWindow必须nodeIntegration=false、contextIsolation=true、sandbox=true；只加载随包应用界面，不把导入HTML或远程URL直接加载成拥有桌面能力的主窗口。preload只暴露项目选择、资源读取等窄接口；禁止通用shell执行和任意磁盘路径读取。IPC按senderFrame、消息类型及路径授权范围校验。

后端回环监听不代表安全。桌面模式增加每次启动随机能力凭据，通过继承管道等受控通道给子进程，禁止放URL或日志；主进程的受限API桥负责添加，渲染层不能借桥请求任意地址。它与现有账号Cookie及写保护并存。需要在P0核验API桥的会话传递和现有工作台兼容性，不以新增token替代owner检查。

上传脚本与模型外部URI仍被限制；Electron不是执行不可信网页脚本的隔离容器。GPU失败时显示原因与可用的二维视图，不静默禁用系统安全功能。前端不获得管理员权限；用户本机服务地址与桌面内部动态端口严格分开。

## 新增依赖与开发软件

开发机新增npm开发依赖electron、electron-builder，Python构建依赖pyinstaller；新增desktop/main、desktop/preload及打包配置。现有Node/npm/Conda可复用。除非依赖确实需要编译原生模块，首版不要求安装Visual Studio C++ Build Tools；不引入Rust/WSL。Blender只供自制复杂模型，可选，不随最终应用强制安装。

用户安装后不需要Node/npm/Python/Conda/Blender；离线完整包也不依赖用户安装Chrome。公开发行建议给程序和安装器签名，可减少来源不明提示，但不能保证系统一定不警告；签名凭据由用户受控保管，不写仓库或日志。

## 项目增量与首个验收门禁

拟新增desktop/package.json、main.ts、preload.ts、builder配置；backend/desktop_entry.py与打包spec；在现有方案目录补分发许可清单。配置和代码在正式实施时生成，本文件不是可直接运行的打包脚本。

先交付最小桌面壳：双击打开、真实3D场景可拖动、后端健康就绪、空白项目保存恢复、关闭无自身孤儿进程。通过后再打完整导入包，最后验证干净机器安装与升级。不将已有CSS UI示意图包装成完成的三维产品。

## 官方参考

- [Electron分发](https://www.electronjs.org/docs/latest/tutorial/application-distribution)
- [Electron安全](https://www.electronjs.org/docs/latest/tutorial/security)
- [electron-builder NSIS](https://www.electron.build/nsis/)
- [PyInstaller运行方式](https://pyinstaller.org/en/stable/operating-mode.html)
- [Playwright与PyInstaller](https://playwright.dev/python/docs/library#pyinstaller)
