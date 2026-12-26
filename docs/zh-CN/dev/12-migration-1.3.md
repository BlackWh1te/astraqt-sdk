# 迁移到 SDK 1.3.0

## 从 SDK 1.2.0 迁移

代码不用改：没有 `workspace` 字段的机器人和以前一样工作。请检查以下几点。

| 以前 | 现在 |
|---|---|
| `device.touch` 回答 `unsupported` | 它能用了：在 Astra Qt 里的手机上和演示画面上有 10 根手指，走 ADB 时 1 根 |
| 最多 40 个设置项 | 最多 120 个；超过 40 个就要写 `"min_host": "1.5.0"` |
| 模板按屏幕的长边缩放 | 按短边缩放，与游戏自身的界面一致；如果找不到，还会再尝试旧的方式 |
| `on_stop` 里可以点击 | 机器人没有 `workspace` 时仍然可以。有 `workspace` 时，"Stop"（停止）会立刻关闭输入，`on_stop` 只留给保存数据 |

包现在叫 `astraqt-sdk`；代码里还是写 `from astra_bot import ...`，命令还是 `astra-bot`。
请先把旧的卸掉：两者的文件装在同一个文件夹里，之后再卸旧的会把新的弄坏。

```powershell
pip uninstall astra-bot
pip install astraqt-sdk
```

迁移的顺序：装新 SDK → `astra-bot check .` → 添加 `workspace` → 在演示画面上检查
→ 在手机上检查。如果机器人离开新标签页就没有意义，就写上 `"min_host": "1.5.0"`。

Astra Qt 1.4.2 及更早的版本既不认识 `workspace` 也不认识 `min_host`：它们会照样启动机器人。所以在机器人里也检查一下（下面是带队列的机器人的例子，`workspace.series`）：

```python
def on_start(self):
    if not self.series.available:
        self.log.error("需要 Astra Qt 1.5.0 或更新的版本")
        self.stop()
```

## 从外部控制器迁移（你自己的窗口或网页面板）

| 控制器里 | Astra Qt 里 |
|---|---|
| 带 "Start"（开始）和 "Stop"（停止）按钮的网页 | 工作区的标题栏，不用写代码 |
| 角色列表和他们的头像 | `workspace.collections`，图片放在包里；用户可以换成自己的 |
| 胜负计数器 | 扔掉它们：有了 `self.series`，程序会记分 |
| 存统计数据的文件 | "History"（历史）→ "Import…"（导入）：一个带 `matches` 列表的 JSON（`id`、`result`、`hero`、`started_at`）；再导入一次也不会产生重复 |
| 你自己的设置文件 | 带 `group`、`unit`、`depends_on`、`scopes` 的 `settings` |
| 策略选择 | `workspace.profiles` + 机器人类里的 `profiles = {...}` |
| 你自己的 ADB 和 `minitouch` | `self.device.finger()`，不需要 `adb` 权限 |
| 录屏 | "Recordings"（录制）标签页，不用写代码 |
| 窗口捕获或 scrcpy | `self.device.frame()`，`screen.max_fps` 最高 30 |
| 存在文件里的日志 | `self.log` |

目前还没有的东西：

- 你自己的、想怎么排就怎么排的标签页：只有 schema 里的集合、字段、图片和按钮；
- 每秒超过 30 帧，以及直接放在显存里的帧；
- 游戏的声音、剪贴板、宏，以及机器人向 AI 提问；
- 一个测试机器人用多台设备；
- 精度好于 2 秒的录制：如果别的应用盖住了游戏并在 2 秒内走开，那些帧可能会进到视频里；
- 光走 ADB 时用多根手指；
- Astra Qt 关着的时候在后台工作。
