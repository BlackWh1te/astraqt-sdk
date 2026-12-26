# 开发者工具

全都是 `astra-bot` 命令。接了不止一台设备时，用 `--device <serial>` 选设备。

| 命令 | 做什么用 |
|---|---|
| `astra-bot devices` | 手机和模拟器的列表 |
| `astra-bot shot [-o file.png]` | 给模板用的截图 |
| `astra-bot crop <screenshot> X Y W H -o templates/name.png` | 裁一个模板；如果看起来有好几处匹配就会警告你 |
| `astra-bot record --seconds 30 --fps 2` | 把帧录制到 `recordings/<time>` |
| `astra-bot replay recordings/<folder> <bot>` | 让机器人跑录制好的画面，不用手机 |
| `astra-bot run <bot> [--mode m] [--set k=v] [-v]` | 在设备上运行它 |
| `astra-bot run <bot> --screen 1080x2400` | 在你的手机上用另一种屏幕尺寸运行它（或者 `shot`）；休息过后用 `astra-bot screen reset` 把屏幕恢复回来 |
| `astra-bot screens <screenshots> <bot>` | 在来自不同手机的截图上，哪些模板能找到（[屏幕](13-any-screen.md)） |
| `astra-bot run <bot> --no-ticket` | 检查机器人在没有许可证时会自己停下来 |
| `astra-bot bench` | 截图的速度 |
| `astra-bot check [--strict]` | 检查清单文件；加 `--strict` 就是目录审核用的代码检查 |
| `astra-bot pack` | 为申请构建 `.astrabot` |
| `astra-bot mcp [--bot folder]` | 给 AI 模型用的 MCP 服务器 |
| `astra-bot info` | 版本、adb、测试密钥 |

## 录制与不接手机运行

一份录制就是一个文件夹，里面是 PNG 帧和 `frames.jsonl`。`replay` 把一帧接一帧交给机器人，
并把点击写进帧旁边的 `actions-<time>.jsonl`（哪个动作，在哪一帧上）。这样很容易做到：

- 在同一组画面上调试图像识别；
- 检查一次改动有没有弄坏机器人（比较改动前后的 `actions-*.jsonl`）；
- 手上没有手机也能干活。

`--loop` 会把录制一遍遍循环播放。帧用完时，机器人正常停止（`replay_end`）。

## MCP

MCP 让 AI 模型（Claude Desktop、Claude Code、Codex、Cursor 等等）和你一起在手机和机器人上
干活：看画面、裁模板、写和修机器人代码、运行它并读日志。

```powershell
claude mcp add astra-bot -- astra-bot mcp --bot D:\bots\coin-farm
```

Claude Desktop 和其他 stdio 客户端：命令就是不带参数的 `astra-bot mcp`。如果 **Astra Qt 正在
运行**，服务器会自己找到它（文件 `%LOCALAPPDATA%\AstraQt\mcp.json`）并通过它工作：
快速的帧、那个会话里的手机、它的许可证和它的确认窗口。如果没运行 — 就还像以前那样走 ADB。
只要和 Astra Qt 的连接还在，SDK 就不会给它的手机发 `adb input`（双重输入会弄坏触摸）。

### 工具

| 分组 | 工具 | 它们做什么 |
|---|---|---|
| 通用 | `astra_status` | Python、各种库、adb、手机、Astra Qt、机器人文件夹、正在运行的机器人，还有一条提示 |
| | `docs_read(topic)` | 指南里的一篇文档：quickstart、manifest、api、tools、rules、errors、protocol…… |
| 手机 | `phone_screenshot` | 一张截图（JPEG 1024 像素 + 文本里给出完整帧的尺寸） |
| | `phone_tap`、`phone_swipe`、`phone_key`、`phone_text` | 点击、滑动、系统按键、输入文本 |
| 图像识别 | `cv_crop` | 裁一个模板、检查它是否唯一、记下基准帧尺寸 |
| | `cv_find` | 查找模板：所有匹配、最高分、一张带框的图 |
| | `cv_color` | 某个点的颜色（B、G、R 和十六进制） |
| 项目 | `bot_create`、`bot_add`、`bot_list` | 在机器人文件夹里新建机器人、添加一个文件夹、列出机器人 |
| | `bot_files`、`bot_read`、`bot_write`、`bot_edit`、`bot_undo` | 机器人的文件（编辑历史在 `.astra-history/` 里） |
| | `bot_check` | 清单文件和代码 |
| 运行 | `bot_start`、`bot_stop`、`bot_reload` | 启动、停止、改完之后重启 |
| | `bot_status`、`bot_logs`、`bot_frame` | 状态（崩溃后带上 stderr 的末尾）、按 `since` 游标取日志、机器人看到的帧 |
| | `bot_settings` | 不带 `values` — 返回当前值和 schema，带 `values` — 修改它们（其余的保持不变） |

旧名字 `screenshot`、`tap`、`swipe`、`key`、`crop_template`、`find_template`、`devices` 仍然可用，
它们是新名字的别名。

### 调用规则

- **坐标是屏幕宽高的 0..1 比例**（正中间是 `0.5, 0.5`）；整数 `0` 和 `1`
  也是比例。只有带 `"units": "px"` 时才是像素。区域是以比例表示的 `[x, y, w, h]`。
- **机器人按清单文件里的 `id` 来指定**；只有 `bot_create` 和 `bot_add` 才需要文件夹。
- **错误**以 `{code, message, hint, next}` 的形式送到 — 见 [08-errors.md](08-errors.md)。
- 机器人的文件只能在它自己的文件夹里编辑，而且只能是这些扩展名：
  `.py .json .md .txt .toml .yaml .yml .ini .cfg`，最大 256 KB；每次写入之前，上一个版本都会进
  `.astra-history/`（`bot_undo` 能把它取回来）。

服务器自己建议给模型的工作顺序（`instructions`，以及提示词 `new_bot` 和 `fix_bot`）：

```
astra_status → bot_create → phone_screenshot → cv_crop → cv_find → bot_write/bot_edit
             → bot_start  → bot_logs(since)  → bot_edit → bot_reload
```

文档和示例就放在服务器里面：资源 `astra://docs/<topic>` 和
`astra://examples/<name>/<file>`（通过 `docs_read` 拿到的也是同样的文本）。
英文指南也在那里：`docs_read(topic, lang="en")` 或者资源 `astra://docs/en/<topic>`
（提示词 `new_bot` 和 `fix_bot` 接受同样的 `lang`）。

给模型的一个任务示例：“做一个领取每日奖励的机器人：截个图，把按钮裁出来，
把 main.py 写完，运行它并检查日志。”

在 Astra Qt 里，同样的工具会放进它自己的 MCP 服务器（"Settings"（设置）→ MCP）；两边的集合目前还不一样。

## 详细日志

`astra-bot run -v` 会显示 `print()` 以及机器人写到 stderr 的一切。变量 `ASTRA_BOT_DEBUG=1`
会打开 `self.log` 的 `debug` 级别。
