# 第三方项目取舍

## 直接依赖

- `openatx/uiautomator2`：Android UI执行客户端，以PyPI依赖方式使用；
- `openatx/adbutils`：Android设备发现和ADB能力，以PyPI依赖方式使用。

本项目不复制这两个仓库的源码。

## 仅借鉴设计

- `TencentQQGYLab/AppAgent`：借鉴人工演示形成页面知识的思路；
- `X-PLUG/MobileAgent`：借鉴规划、执行、校验分层；
- `zai-org/Open-AutoGLM`：未来可作为可选视觉后端，不进入第一阶段核心依赖。

若未来需要引用具体源码，必须先核对许可证、固定来源提交，并放入明确的 `vendor`边界；未经记录不得复制。

