# 真机服务适配器

项目现已提供两组正式真机服务适配器：

- `XhsAccountAdapter`：个人页身份读取、设置页导航、账号切换页解析和单次账号选择；
- `XhsCommentAdapter`：编辑器原文、唯一发送控件、单次发送以及发送后结果观察。

两者只通过项目的 `DeviceSession` 协议操作设备，实际运行时使用
`UiautomatorSession`。页面识别和 XML 解析继续分别位于 `pages` 与
`perception` 层。

## 账号切换装配

```python
from xhs_mobile.infrastructure import XhsAccountAdapter, load_account_registry
from xhs_mobile.infrastructure.uiautomator import UiautomatorSession
from xhs_mobile.safety import AccountVerificationLease
from xhs_mobile.workflows import SwitchAccountRequest, SwitchAccountWorkflow

session = UiautomatorSession.connect(serial)
registry = load_account_registry(accounts_file)
accounts = XhsAccountAdapter()
lease = AccountVerificationLease(accounts.read_identity)

workflow = SwitchAccountWorkflow(
    session,
    registry,
    accounts.services(),
    account_lease=lease,
)
result = workflow.execute(
    SwitchAccountRequest(
        target_account_ref="ACC03",
        explicit_confirmation=True,
    )
)
```

`explicit_confirmation=True` 只能在调用方已经获得该目标账号的精确授权后传入。
适配器在切换页同时匹配昵称和小红书号，要求唯一可点击候选，并且只点击一次。
点击后的页面若无法确定，工作流返回 `uncertain`，不得自动重试。
如果该次目标选择随后精确出现首次协议页，适配器允许点击唯一的“同意”、
“同意并继续”或“我知道了”控件一次，然后继续进行个人页双字段身份核验。该例外只存在于已经
获得具体目标批准的换号调用内，不适用于登录、验证码、滑块、频率限制或账号异常。

## 评论发送装配

```python
from xhs_mobile.infrastructure import XhsAccountAdapter, XhsCommentAdapter

accounts = XhsAccountAdapter()
comments = XhsCommentAdapter(
    read_identity=accounts.read_identity,
    read_note_id=read_current_note_id,
    read_comment_count=read_current_comment_count,
)

services = comments.services()
```

`read_current_note_id` 和 `read_current_comment_count` 是显式注入端口。当前小红书 UI
没有提供一套已验证、跨页面和跨版本都稳定的统一笔记 ID/评论数选择器，因此适配器
不会从标题、作者或任意数字猜测它们。未实现稳定笔记 ID 时，应让读取器抛出错误，
使工作流在发送前停止。评论数不可读时可以返回 `None`，但发送结果必须由评论可见或
其他确定后置条件证明，否则结果为 `uncertain`。

评论发送适配器始终从同一帧新鲜 UI 树中确认：

1. 当前为评论编辑器页面且无风险；
2. 只有一个启用的 `EditText`；
3. 只有一个包含“发送”文字的可点击控件；
4. 编辑器内容非空。

确认后只点击一次。页面观察、失败信号和评论结果读取不会再次点击发送。
