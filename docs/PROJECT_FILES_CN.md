# 小红书移动端自动化项目文件说明

本文档说明 `xhs-mobile-automation` 文件夹内各类文件的职责。整个项目可以分为八类：项目配置、项目源码、手机连接、页面识别、动作与流程、安全控制、测试以及自动生成文件。

## 1. 根目录文件

| 文件 | 作用 |
|---|---|
| `README_CN.md` | 项目入口说明，介绍项目目标、安装方式和基础命令。 |
| `pyproject.toml` | Python 项目总配置，包括项目名称、Python 版本、依赖、CLI 入口、pytest 和 Ruff 配置。 |
| `AGENTS.md` | 项目开发规则，例如不得依赖旧迁移包、不得绕过风控、不得未经确认发布。 |
| `.gitignore` | 规定不能进入代码仓库的文件，例如虚拟环境、缓存、日志、截图和 UI XML。 |
| `config/interaction.toml` | 配置流式处理 3 条视频、初始滑动、操作间隔和下一条视频策略。 |

`pyproject.toml` 中的主要工具关系如下：

```text
uiautomator2 -> 手机 UI 执行
adbutils     -> ADB 设备发现
pytest       -> 自动测试
ruff         -> 代码检查
xhs-mobile   -> 项目命令行入口
```

## 2. VS Code 配置

```text
.vscode/
├─ settings.json
├─ tasks.json
└─ extensions.json
```

| 文件 | 作用 |
|---|---|
| `.vscode/settings.json` | 让 VS Code 使用项目的 `.venv`，开启 pytest，并在保存时格式化 Python 代码。 |
| `.vscode/tasks.json` | 提供运行离线测试和 Ruff 检查的 VS Code 任务。 |
| `.vscode/extensions.json` | 推荐安装 Python、Pylance、调试器和 Ruff 扩展。 |

这一部分只服务于开发，不参与手机自动化运行。

## 3. 项目源码 `src/xhs_mobile`

这是项目真正的核心代码。

### 3.1 CLI 入口

```text
src/xhs_mobile/
├─ cli.py
└─ __init__.py
```

| 文件 | 作用 |
|---|---|
| `cli.py` | 接收命令行参数并调用对应模块。 |
| `__init__.py` | 表示 `xhs_mobile` 是一个 Python 包，并提供包级公开接口。 |

当前 CLI 命令：

```powershell
xhs-mobile capabilities
xhs-mobile devices
xhs-mobile inspect --serial <ANDROID_SERIAL>
xhs-mobile account-identity --serial <ANDROID_SERIAL>
xhs-mobile capture-screen --serial <ANDROID_SERIAL> --save-evidence
xhs-mobile plan-comment ...
```

- `capabilities`：查看已经接入的自动化能力。
- `devices`：查看 ADB 设备。
- `inspect`：只读检查当前手机和小红书页面。
- `account-identity`：在个人页读取昵称和小红书号并匹配账号注册表。
- `capture-screen`：显式启用证据保存后截取当前屏幕。
- `plan-comment`：生成评论准备计划，不操作手机。

### 3.2 领域模型 `domain`

```text
domain/
├─ models.py
├─ content.py
├─ streaming.py
└─ __init__.py
```

| 文件 | 作用 |
|---|---|
| `models.py` | 定义页面类型、风险类型和工作流状态。 |
| `content.py` | 标准化评论文本并计算 SHA-256 指纹。 |
| `streaming.py` | 定义流式批次配置并校验数量、滑动和间隔范围。 |
| `__init__.py` | 统一导出领域模型。 |

`models.py` 中的主要对象：

```text
PageKind       当前是什么页面
RiskKind       当前是否遇到登录、协议、验证或账号异常
WorkflowStage  评论任务执行到哪个阶段
```

这一层不连接手机，也不执行点击，只保存业务概念。

### 3.3 设备接口 `device`

```text
device/
├─ contracts.py
└─ __init__.py
```

| 文件 | 作用 |
|---|---|
| `contracts.py` | 规定手机执行器必须具备哪些能力。 |
| `__init__.py` | 对外导出设备接口。 |

主要接口和数据对象：

- `DeviceRecord`：ADB 设备记录。
- `DeviceInfo`：屏幕尺寸、当前应用和 Activity 等设备信息。
- `DeviceKey`：返回、Home、Enter 等 Android 按键。
- `UiQuery`：查找手机控件的条件。
- `ElementInfo`：控件文字、位置、资源 ID 和状态。
- `DeviceSession`：完整手机操作接口。
- `DeviceInventory`：设备发现接口。

这一层只规定“能做什么”，不关心具体由哪个第三方库实现。

### 3.4 第三方工具适配层 `infrastructure`

```text
infrastructure/
├─ account_registry.py
├─ adb_screenshot.py
├─ adb_inventory.py
├─ interaction_config.py
├─ uiautomator.py
└─ __init__.py
```

| 文件 | 作用 |
|---|---|
| `account_registry.py` | 读取账号昵称和小红书号注册表。 |
| `adb_screenshot.py` | 通过 ADB 在内存中获取 PNG 截图帧。 |
| `adb_inventory.py` | 使用 `adbutils` 发现手机，并检查序列号和授权状态。 |
| `interaction_config.py` | 读取并校验 `config/interaction.toml`。 |
| `uiautomator.py` | 使用 `uiautomator2` 真正读取和操作手机。 |
| `__init__.py` | 标记这是一个 Python 包。 |

`uiautomator.py` 已接入以下能力：

```text
唤醒手机
启动、停止和等待应用
按键
坐标点击
滑动
等待控件
读取控件
点击控件
清空输入框
输入文本
读取 UI XML
```

真实连接链路：

```text
项目工作流
-> DeviceSession
-> UiautomatorSession
-> uiautomator2
-> ADB
-> Android 手机
```

### 3.5 UI 解析层 `perception`

```text
perception/
├─ ui_document.py
└─ __init__.py
```

| 文件 | 作用 |
|---|---|
| `ui_document.py` | 把 UIAutomator2 返回的 XML 解析成标准控件节点。 |
| `__init__.py` | 导出 UI 解析对象。 |

每个控件节点会保存：

```text
文字
无障碍描述
resource-id
控件类型
屏幕范围
是否可点击
是否启用
是否选中
```

这一层把“手机原始页面”转换成“项目能够理解的页面文档”。

### 3.6 小红书页面层 `pages`

```text
pages/
├─ detector.py
├─ specs.py
└─ __init__.py
```

| 文件 | 作用 |
|---|---|
| `detector.py` | 根据 Activity 和 UI 文字判断当前页面。 |
| `specs.py` | 保存每个小红书页面的关键控件知识。 |
| `__init__.py` | 统一导出页面检测和页面规格。 |

当前能够描述或识别：

- 个人主页；
- 笔记详情页；
- 评论编辑器；
- 图片选择器；
- 相册列表；
- 登录页；
- 首次协议页；
- 验证或风控页。

`detector.py` 回答“当前在哪个页面”，`specs.py` 回答“页面上的评论框、图片按钮和相册入口在哪里”。

### 3.7 动作层 `actions`

```text
actions/
├─ models.py
├─ resolver.py
├─ executor.py
└─ __init__.py
```

| 文件 | 作用 |
|---|---|
| `models.py` | 定义标准动作、定位器和动作计划。 |
| `resolver.py` | 把项目的语义定位器转换成 UIAutomator2 查询条件。 |
| `executor.py` | 按照顺序执行动作计划。 |
| `__init__.py` | 导出动作层公开接口。 |

当前动作模型包括：

```text
核对账号
打开笔记
确认页面
点击控件
输入评论
选择相册
选择图片槽位
检查图片
返回编辑器
等待人工确认
```

动作模型中没有自动发布动作。

`resolver.py` 会把“评论输入框”这样的语义定位转换成 UIAutomator2 可以执行的条件，例如：

```text
className = android.widget.EditText
```

或者：

```text
resourceId = com.xingin.xhs:id/xxx
```

`executor.py` 在执行前检查：

- 是否明确允许实时执行；
- 评论原文与计划指纹是否一致；
- 是否包含禁止的发布动作；
- 所有结构定位是否已经校准。

### 3.8 应用层 `application`

| 文件 | 作用 |
|---|---|
| `streaming_batch.py` | 单视频流式选择、截图、首次批次批准、自动点赞评论，以及详情流/首页重启策略。 |
| `__init__.py` | 导出流式应用用例。 |

流式用例只保留当前一条候选，不预先检索三条。它既支持详情流上滑，也支持回首页重新随机选择，但不会重新定位已处理的视频。第一条批准后，当前批次的后续两条不再询问。

### 3.9 工作流层 `workflows`

```text
workflows/
├─ comment.py
├─ prepare_comment.py
└─ __init__.py
```

| 文件 | 作用 |
|---|---|
| `comment.py` | 管理评论任务的状态变化。 |
| `prepare_comment.py` | 根据账号、笔记、评论和图片生成完整动作计划。 |
| `__init__.py` | 导出评论工作流。 |

`comment.py` 管理以下状态：

```text
创建任务
-> 账号确认
-> 笔记确认
-> 评论框准备
-> 图片准备
-> 内容准备完成
-> 等待人工确认
```

`prepare_comment.py` 负责生成具体步骤，但不直接点击手机。

### 3.10 安全层 `safety`

```text
safety/
├─ account_lease.py
├─ identity.py
├─ policy.py
└─ __init__.py
```

| 文件 | 作用 |
|---|---|
| `account_lease.py` | 在同一批次内短时复用一次完整账号身份读取，并处理超时与失效。 |
| `identity.py` | 要求昵称和小红书号同时匹配。 |
| `policy.py` | 判断是否满足提交条件。 |
| `__init__.py` | 导出安全策略。 |

安全策略检查：

- 当前是否遇到验证或风控；
- 当前是否处于评论编辑器；
- 实际账号是否为目标账号；
- 实际笔记是否为目标笔记；
- 准备后的评论指纹是否发生变化；
- 是否获得明确的人工确认。

当前动作执行器本身没有发布动作，因此安全层也是为后续发布阶段预留的第二道门。

### 3.11 存储层 `storage`

```text
storage/
├─ runtime_paths.py
└─ __init__.py
```

| 文件 | 作用 |
|---|---|
| `runtime_paths.py` | 决定日志、运行状态和证据保存位置。 |
| `__init__.py` | 导出存储路径接口。 |

运行文件只能保存到：

```text
%LOCALAPPDATA%\XhsMobileAutomation
```

默认不保存截图和完整 UI XML，避免把手机运行数据写入项目源码目录。

## 4. 测试文件 `tests`

测试文件不参与正式运行，只用于验证代码行为。

| 文件 | 验证内容 |
|---|---|
| `test_device_inventory.py` | ADB 设备发现和序列号选择。 |
| `test_uiautomator_actions.py` | UIAutomator2 启动、点击、滑动和输入等能力。 |
| `test_page_detection.py` | 小红书页面识别。 |
| `test_page_specs.py` | 页面控件规格。 |
| `test_action_plan.py` | 评论计划顺序、内容脱敏以及不存在发布动作。 |
| `test_locator_executor.py` | Locator 解析和动作执行器。 |
| `test_workflow.py` | 评论工作流状态机。 |
| `test_safety.py` | 账号、笔记、指纹、风险和人工确认检查。 |
| `test_account_lease.py` | 批次身份凭证的复用、超时、失效和设备绑定。 |
| `test_streaming_batch.py` | 三条单视频流、两种下一条策略、首次批次批准、间隔、停批和去重。 |
| `test_runtime_paths.py` | 运行文件不会写入项目目录。 |
| `test_cli_read_only.py` | `devices` 和 `inspect` 保持只读。 |
| `test_cli_plan_comment.py` | 评论规划命令不会输出评论原文。 |
| `test_cli_capabilities.py` | 能力清单正确，并且自动发布关闭。 |

当前共有 65 项自动测试。

## 5. 文档目录 `docs`

| 文件 | 作用 |
|---|---|
| `ARCHITECTURE_CN.md` | 项目整体分层和依赖关系。 |
| `THIRD_PARTY_CN.md` | 记录直接使用和仅借鉴的 GitHub 项目。 |
| `COMMENT_PLAN.md` | 评论准备计划的命令和安全边界。 |
| `UIAUTOMATOR2_INTEGRATION.md` | UIAutomator2 已经接入的能力。 |
| `PROJECT_FILES_CN.md` | 本文档，说明整个项目文件夹中各类文件的作用。 |

第三方项目关系：

```text
uiautomator2、adbutils
-> 直接作为 Python 依赖使用

AppAgent、MobileAgent
-> 借鉴页面知识、规划、执行和验证的分层思想

旧迁移包
-> 只参考业务流程，不作为运行依赖
```

## 6. 虚拟环境 `.venv`

```text
.venv/
├─ Scripts/
├─ Lib/
└─ pyvenv.cfg
```

这个目录保存项目自己的 Python 解释器和第三方依赖，包括：

- Python；
- pip；
- pytest；
- Ruff；
- uiautomator2；
- adbutils；
- `xhs-mobile.exe`。

`.venv` 是自动生成目录，不应手动修改，也不属于正式源码。

## 7. 缓存文件

```text
.pytest_cache/
.ruff_cache/
**/__pycache__/
*.pyc
```

- `.pytest_cache`：保存 pytest 上一次运行的信息。
- `.ruff_cache`：加速代码检查。
- `__pycache__`：保存 Python 编译缓存。
- `*.pyc`：Python 编译后的字节码。

这些文件可以随时重新生成，不属于项目源码。

## 8. 当前不存在的文件

新项目目前没有：

```text
Excel 任务表
账号配置
图片素材
任务结果
真机校准文件
运行日志
截图
旧迁移包代码
BAT 启动脚本
浏览器执行器
```

## 9. 完整运行关系

```text
CLI 接收任务
-> Workflows 生成流程
-> Actions 生成并执行动作
-> Pages 识别小红书页面
-> Perception 解析手机 UI
-> Uiautomator2 操作 Android
-> Safety 阻止风险操作和未经确认的发布
```

这套结构的核心目标是：手机能力与业务流程分离、旧迁移包与新项目分离、可测试动作与真实手机操作分离，并在所有不可逆操作之前保留明确的安全边界。
