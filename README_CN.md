# 小红书移动端自动化

这是一个从零建立的独立项目。迁移包只用于理解业务流程，不作为源码基座，也不是本项目的运行依赖。

## 当前范围

- Android设备的显式 serial 连接；
- uiautomator2主驱动与 adbutils设备能力；
- 小红书页面、登录、首次协议和风险状态识别；
- 不可逆操作前的安全门；
- 离线可测试的评论工作流状态机；
- 单视频流式批次编排：第一条执行前批准一次；后续可在详情流进入下一条，也可退出到首页重新随机选择；
- 运行证据默认关闭，启用后写入 `%LOCALAPPDATA%\XhsMobileAutomation`。
- 可显式启用 ADB 截屏，供人工或对话中的视觉模型理解当前真实画面；截图不会触发点赞、评论或发布。

当前版本不包含真实评论提交实现。

流式编排参数位于 `config/interaction.toml`。当前默认 `next_video_strategy = "home_restart"`，表示每条结束后回首页重新随机滑动和选择；改为 `"detail_feed"` 才会在详情页直接上滑。当前只完成应用层状态机和离线验证；真实可见视频读取、详情流定位和 AI 评论生成仍需通过正式设备/模型适配器注入，尚未提供可执行 CLI。

真机操作前必须遵守 [执行规则记忆](docs/OPERATION_RULES_CN.md)：`home_restart` 回首页后
仍必须重新随机下滑；点赞数量和评论数量分别执行，不能把“评论 1 条”扩大成每条评论。

## 开发

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
```

查看CLI：

```powershell
xhs-mobile --help
```

只读检查默认不保存截图或UI XML：

```powershell
xhs-mobile inspect --serial <ANDROID_SERIAL>
```

显式保存当前屏幕截图：

```powershell
xhs-mobile capture-screen --serial <ANDROID_SERIAL> --save-evidence
```

截图只会写入 `%LOCALAPPDATA%\XhsMobileAutomation\screenshots`。它可能包含个人信息，分析完成后应按需删除。项目本身不生成评论；截图可以交给对话中的视觉模型生成候选评论。流式测试批次只在第一条不可逆操作前要求一次批次批准，后续评论不再逐条询问。

架构说明见 [docs/ARCHITECTURE_CN.md](docs/ARCHITECTURE_CN.md)。

新接手者请先阅读 [docs/项目结构说明.md](docs/项目结构说明.md)，其中包含目录职责、修改流程、当前完成度和风控规则文件位置。
