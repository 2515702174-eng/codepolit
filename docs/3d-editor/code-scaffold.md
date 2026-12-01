# 实施代码骨架与运行约定

本文件是方案配套代码，不是已部署实现。实际目录在实施阶段创建；所有路由必须先完成身份、owner、请求预算、同源和字段校验。不能将以下局部骨架直接当作安全功能完成的证据。

## 后端模型边界

拟放置于 `backend/editor/schemas.py`：

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', populate_by_name=True)

class WorkspaceCreate(StrictModel):
    name: str = Field(min_length=1, max_length=80)
    source_kind: Literal['blank'] = Field(default='blank', alias='sourceKind')

class Viewport(StrictModel):
    width: int = Field(ge=320, le=2560)
    height: int = Field(ge=320, le=1600)

class UrlImportInput(StrictModel):
    target_id: str = Field(pattern=r'^[a-f0-9]{32}$', alias='targetId')
    path: str = Field(min_length=1, max_length=2048)
    viewport: Viewport
    base_revision: int = Field(ge=1, alias='baseRevision')

class ActionExecuteInput(StrictModel):
    document_revision: int = Field(ge=1, alias='documentRevision')
    input: dict = Field(default_factory=dict)
```

上面只验证局部形状；服务层继续校验名称非空白、path根相对与编码规范化、target归属、动作/资源引用、JSON深度与有限数字、文档总大小、HTTP方法与路径允许列表。动作请求不收URL、方法或任意headers。执行去重使用HTTP `Idempotency-Key`，如UI生成clientExecutionId，其值直接作为该头，不另外维护两套执行ID。

拟放置于 `backend/editor/router.py` 的组织方式：

```python
from fastapi import APIRouter, Request

router = APIRouter(prefix='/api/editor', tags=['editor'])

@router.post('/workspaces', status_code=201)
def create_workspace(body: WorkspaceCreate, request: Request):
    # request.state.user 必须由既有鉴权中间件可靠建立。
    return request.app.state.editor_repository.create_workspace(
        owner_id=request.state.user['id'], name=body.name.strip()
    )
```

将模型显式导入router；`create_app` lifespan中初始化repository/manager，路由注册放在根静态mount前。测试与生产都通过应用工厂注入data目录，禁止仓库代码内部硬编码真实数据库路径。

## 保存事务

`save_document(owner_id,wid,expected_revision,document)` 必须在一次事务里：

1. 检查未删除workspace的owner，核对target与资源属于此workspace。
2. 校验并净化完整GrapesJS数据和Codepolit元数据；不通过直接返回422。
3. `BEGIN IMMEDIATE` 后条件更新 `WHERE workspace_id=? AND revision=?`。
4. 影响行数为0时返回412；成功则插入新revision快照并提交。
5. 返回新ETag `"rev-N"`。存储错误回滚；客户端保持未保存状态。

所有值用SQL参数传入，不拼接用户字段。迁移完成前不注册写入路由。

## React适配层用法

```tsx
// 示意：adapter由工作台生命周期创建，卸载时dispose。
function updateButtonWidth(adapter: EditorAdapter, selectedId: string, width: number) {
  if (!Number.isFinite(width) || width < 1 || width > 10000) return;
  adapter.transact('修改按钮宽度', [{
    type: 'setStyle', ids: [selectedId], patch: { width: `${width}px` }
  }]);
}
```

前端不直接改DOM后另外保存JSON；订阅adapter的document事件触发保存，geometry事件只刷新派生3D数据。点击预览组件发送actionId，不发送代码或请求地址。

## 依赖安装和运行步骤（本轮未执行）

先进入 `D:\codepolit` 并激活 `conda activate Codepilot`；若Shell无法激活，使用 `D:\Danaconda3\envs\Codepilot\python.exe`。不要为解决裸python占位程序问题新建另一套环境。

实施时先写好editor-web/package.json，再运行以下步骤：

```powershell
npm --prefix editor-web install
npm --prefix editor-web run build
& 'D:\Danaconda3\envs\Codepilot\python.exe' -m pip install -r requirements.lock.txt
# 后端已存在的启动入口；新依赖锁更新、迁移通过后再运行。
& 'D:\Danaconda3\envs\Codepilot\python.exe' -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

开发前端在另一个终端 `npm --prefix editor-web run dev -- --host 127.0.0.1 --port 5173 --strictPort`。生产只运行Python服务，访问 `/editor/`，不暴露Vite开发服务器。端口冲突时显示错误，不自动杀其他进程。首次install用于生成精确锁；之后安装使用 `npm --prefix editor-web ci`。

需下载的是项目依赖包，当前已核实的机器不需要新装Node/Python/数据库服务。浏览器仅在现有Chrome和Playwright Chromium均不可用时补装匹配浏览器，实际命令由浏览器检查结果决定。本轮不升级现有环境。

新增配置只从进程环境读取，例：`os.environ.get('CODEPILOT_EDITOR_ENABLED', '0') == '1'`。不创建或读取任何环境文件，不要求填写密钥；首版本机API连接器不支持凭据保存。

## 构建、权限与停用

- Vite base为`/editor/`，dist资源只从此路径加载；根工作台和其Hash路由保持原入口。
- Node/npm只在开发/构建阶段必需，生产静态资源不需要Node后台服务。
- 新能力默认关闭；禁用editor时已有审查可继续工作。迁移新增数据保留，不以停用为由删表。
- 不自动执行git commit/push或安装Windows服务；不要求管理员权限。只有实际遇到受限下载/浏览器/端口操作时按工具权限机制申请。
