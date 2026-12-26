# Astra Qt SDK：面向 Android 游戏和应用的机器人

[English](README.md) · [Русский](README.ru.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · **简体中文** · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [Bahasa Indonesia](README.id.md)

[**官网**](https://astraqt.tech) · [**Telegram**](https://t.me/astra_qt_bot) · [**Discord**](https://discord.gg/nHQWwSe5Fy) · [**论坛**](https://forum.astraqt.tech) · [**下载 Astra Qt**](https://astraqt.tech/get) · [**PyPI**](https://pypi.org/project/astraqt-sdk/)

**Astra Qt** 是一个 Windows 程序，它把 Android 手机或模拟器显示在 PC 上并对其进行操作。它同时也是机器人平台：
机器人就是一个小的 Python 程序，而 Astra Qt 为它提供画面、触摸、带设置的窗口、许可证、更新和玩家。
SDK 是开源的（Apache 2.0），而且免费。

## 简要说明

| 问题 | 回答 |
|---|---|
| 用途 | Android 游戏机器人和 Android 应用自动化 |
| 支持的设备 | 真机（USB、Wi-Fi）和模拟器 LDPlayer、BlueStacks、MuMu、MEmu、Nox |
| 手机是否要 root | 不需要，开启 USB 调试就够了 |
| 编程语言 | Python 3.10+；通过文档化的 JSON-lines 协议也可以用其他任何语言 |
| 安装 SDK | `pip install astraqt-sdk` |
| SDK 价格 | 免费。用 `astra-bot run` 通过 ADB 开发不需要订阅 |
| Astra Qt 价格 | 订阅制，有免费试用，见[价格](https://astraqt.tech/pricing)或实时的 [JSON](https://astraqt.tech/v1/catalog) |
| 是否支持 AI 助手 | 支持：带 26 个工具的 MCP 服务器，文档包含在包内 |
| PC 系统 | Windows 10/11 x64 |
| 手机 | Android 7 或更高版本 |

## 最小的机器人

```python
from astra_bot import Bot, run, vision

class CoinBot(Bot):
    def loop(self):
        coin = vision.find(self.device.frame(), "templates/coin.png")
        if coin:
            self.device.tap(coin)
            self.status("收集中", coins=self.counter("coins", 1))
        self.sleep(0.5)

run(CoinBot)
```

```powershell
pip install astraqt-sdk
astra-bot new nick.coin-farm --game com.example.game
astra-bot run coin-farm
```

## 已经做好的部分，你不用自己写

| 你本来需要自己写 | Astra Qt 和 SDK 里现成的 | 起始版本 |
|---|---|---|
| 屏幕采集 | `self.device.frame()`：通过共享内存取 scrcpy 视频流的帧，或者不用 Astra Qt 直接走 ADB | 现在 |
| 触摸 | `tap`、`hold`、`swipe`、Android 按键、输入文本 | 现在 |
| 多指同时操作 | `with self.device.finger(...)`，最多 10 个 | Astra Qt 1.5.0 |
| 查找按钮和图像 | `vision.find`、透明模板、区域、颜色、血条、缩放到其他分辨率 | 现在 |
| 任意屏幕尺寸 | `self.screen`：使用你自己手机上的像素坐标，按边缘锚定，用一部手机测试其他分辨率 | 现在 |
| 设置窗口 | 把设置以数据的形式写进 `astra-bot.json`，表单会自动生成 | 现在 |
| 游戏画面上的自定义面板和图形 | 用 Python 写的 Dear ImGui 面板：`self.ui`、`self.app.hud` | 现在 |
| 模拟器窗口上的面板 | 同样的代码，由玩家开启 | Astra Qt 1.5.0 |
| 操作布局的按键和鼠标 | `self.keys`、`self.mouse` | Astra Qt 1.5.0 |
| 英雄队列、目标、对局记录 | 清单文件的 `workspace` 块和 `self.series` | Astra Qt 1.5.0 |
| 停止、暂停、手机掉线、崩溃 | 由宿主处理，`self.sleep` 会立即中断 | 现在 |
| 日志、状态、计数器、通知 | `self.log`、`self.status`、`self.counter`、`self.app.notify` | 现在 |
| 没有手机时的测试 | 对真实帧做 `record` 和 `replay`；`run --demo` 和演示画面 | 现在 |
| 许可证和防复制 | 签名的许可证和签名的包，什么都不用写 | 现在 |
| 订阅套餐和时长 | 清单中的 `limits`：Basic、Plus、Pro、Max 每周的小时数，由服务器统计 | 现在 |
| 免费机器人 | `"access": "all"` | 现在 |
| 分发和更新 | Astra Qt 内置的目录、签名的 `.astrabot` 包、自动更新 | 现在 |

“现在”指已发布的 Astra Qt 1.4.2。Astra Qt 1.5.0 正在准备中；SDK 里已经有它的功能，你可以在演示画面上试用。
除许可证外一切都是可选的：只取你的机器人需要的部分。

## 用 AI 助手开发机器人

`astra-bot mcp` 会启动一个 MCP 服务器。之后 Claude Code、Claude Desktop、Codex 或 Cursor 这类助手就可以
截取手机画面、从中裁出按钮、检查它能否被找到、写代码、启动机器人、读日志并修复问题：
整个流程都不需要手工复制任何东西。

```powershell
pip install astraqt-sdk
claude mcp add astra-bot -- astra-bot mcp
```

指南、协议和示例都在包里，助手用 `docs_read` 读取它们。
工具：[04-tools.md](docs/zh-CN/dev/04-tools.md)。为助手写的页面：[AGENTS.md](AGENTS.md)。

## 机器人如何到达玩家

1. **测试机器人。** 用你自己的订阅在 Astra Qt 里从你的文件夹运行，只有你能用：Basic 1 个，Plus 2 个，Pro 3
   个，Max 5 个。通过 ADB 而不用 Astra Qt 时，数量不限。
2. **审核。** 你把源码发过来，Astra 阅读代码、在设备上检查机器人，并构建一个签名的包。
3. **目录。** 玩家一键安装，并自动获得更新。按带时长的套餐、按不带时长的套餐，
   或者对所有人免费：由你选择。

详情：[测试机器人与认证机器人](docs/zh-CN/dev/05-test-and-verified.md)、[套餐与时长](docs/zh-CN/dev/10-plan-and-hours.md)、
[发布](docs/zh-CN/dev/06-publishing.md)。

## 与自己拼装相比

这些项目都很好，有些在自己那部分做得更好。区别在于还剩下多少要你自己写。

| | 提供 | 需要你自己做 |
|---|---|---|
| ADB + OpenCV 脚本 | 完全的自由 | 采集速度、窗口、设置、停止、许可证、更新、分发 |
| scrcpy 及其 Python 客户端 | 画面和触摸 | 图像识别、窗口、设置、许可证、更新、分发 |
| Airtest、uiautomator2、Appium | 应用测试，按图像或界面元素查找 | 玩家那一侧：窗口、许可证、套餐、更新、分发 |
| MaaFramework、ok-script | 成熟的游戏机器人框架 | 许可证、套餐、现成的用户群、带鼠标和键盘操作的程序 |
| Astra Qt + SDK | 上表中的全部 | 你的游戏逻辑 |

## Astra Qt 不适合什么

- iPhone 和 iPad：只支持 Android。
- 把 macOS 或 Linux 当作 PC：Astra Qt 是 Windows 程序。
- 读取或修改游戏内存、绕过反作弊、替玩家瞄准或压枪的机器人。这类机器人不会被接受：
  [规则](docs/zh-CN/dev/07-rules.md)。
- 按界面元素测试自己的应用：那是 Appium 和 uiautomator2 的用途，Astra Qt 按画面工作。
- 不用 PC 的云端农场：机器人要运行在接了手机或模拟器的 Windows PC 上。

自动化可能违反某个游戏的规则，游戏方也可能封号。先读它的规则。

## 文档

| 内容 | 位置 |
|---|---|
| 10 分钟写出你的第一个机器人 | [docs/zh-CN/dev/01-quickstart.md](docs/zh-CN/dev/01-quickstart.md) |
| 完整指南 | [docs/zh-CN/dev/](docs/zh-CN/dev/README.md) |
| 示例机器人 | [examples/](examples/) |
| 协议，用于其他语言写的机器人 | [docs/en/PROTOCOL.md](docs/en/PROTOCOL.md) |
| 接入你自己游戏的桥接 | [docs/en/GAME_BRIDGE.md](docs/en/GAME_BRIDGE.md) |
| 面向 AI 助手 | [AGENTS.md](AGENTS.md)、[llms.txt](llms.txt) |
| 更新了什么（俄语） | [CHANGELOG.md](CHANGELOG.md) |

包名是 `astraqt-sdk`，代码里写 `from astra_bot import Bot`，命令是 `astra-bot`。
`pip install astra-bot` 安装的是另一位作者的无关包。如果你装过开发者套件里的 SDK 1.2.0，
请先卸载：`pip uninstall astra-bot`。

测试：`pip install -e sdk/python[dev]`，然后 `cd sdk/python` 并执行 `python -X utf8 -m pytest -q`。

SDK 采用 [Apache 2.0](LICENSE) 许可。Astra Qt 程序本身不属于这个仓库。
