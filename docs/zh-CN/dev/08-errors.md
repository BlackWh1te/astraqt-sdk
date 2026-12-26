# 工具错误（MCP）

`astra-bot mcp` 的工具每次调用失败，回答的方式都一样：`isError: true`，而且
`structuredContent` 里和文本里是同一份 JSON。

```json
{
  "code": "edit_not_unique",
  "message": "这段内容在 main.py 里出现了 3 次。",
  "hint": "取更大的一段，让它是唯一的；或者传 replace_all: true。",
  "next": "bot_read"
}
```

- `code` — 给程序和 AI 模型看的，永远是拉丁字母；
- `message` — 发生了什么，用大白话说；
- `hint` — 该怎么办；
- `next` — 下一步该调用哪个工具（接下来由人来决定时它是空的）。

有时它们旁边还有额外的字段，比如 `problems` — 清单文件问题的列表。

这些代码来自机器人协议（`docs/en/PROTOCOL.md`）加上工具自己的代码。代码里的
对照表是 `sdk/python/astra_bot/mcp_errors.py`（`CODES`）。

## 协议错误码

| `code` | 什么意思 | 该怎么办 | `next` |
|---|---|---|---|
| `bad_params` | 调用的参数不对 | 检查名字和取值：坐标是 0..1 的比例，区域是 `[x, y, w, h]`，时间的单位是毫秒 | `docs_read` |
| `unknown_method` | 没有这个工具 | 从工具列表里取名字 | — |
| `unsupported` | 这个输入做不到这件事 | 换一个工具做同样的事，或者在 Astra Qt 里手动做 | `astra_status` |
| `not_permitted` | 这个动作没有权限 | 把权限加进 `astra-bot.json`，由人在 Astra Qt 里确认 | `bot_read` |
| `paused` | 手机在人的手里 | 等一等再试 | `astra_status` |
| `not_foreground` | 机器人的游戏不在屏幕上 | 在手机上打开游戏 | `phone_screenshot` |
| `rate_limited` | 连续的动作太多了 | 歇一下，调用得少一点 | — |
| `device_lost` | 手机断开了 | 检查数据线和 USB 调试 | `astra_status` |
| `timeout` | 设备（或 Astra Qt）没有及时回答 | 重复这次调用 | `astra_status` |
| `internal` | Astra 内部出错 | 重试；如果一直这样，把这段文本给用户看 | — |

## 工具错误码

| `code` | 什么意思 | 该怎么办 | `next` |
|---|---|---|---|
| `needs_plan` | 需要另一种 Astra 套餐：Astra Qt 的 MCP 需要 Basic 订阅，由 AI 来点击手机需要 Pro | 套餐由人来换，不是 AI；没有 Pro 就让机器人去操作手机（`bot_start`） | `astra_status` |
| `needs_consent` | 需要人在 Astra Qt 窗口里允许 | 请人按一下 "Allow"（允许）再试一次 | `astra_status` |
| `phone_busy` | 手机已经被 Astra Qt 或某个机器人占着了 | 通过 Astra Qt 来做；机器人可以用 `bot_stop` 停掉 | `astra_status` |
| `no_python` | 没给机器人找到合适的 Python | 需要 Python 3.10+；Astra Qt 自带了一个 | `astra_status` |
| `sdk_missing` | 这个 Python 里没有 `astra_bot` 库 | `pip install astraqt-sdk`，或者从 Astra Qt 里启动它 | `astra_status` |
| `bot_not_found` | 没有这个 `id` 的机器人 | 从机器人列表里取 `id` | `bot_list` |
| `bad_manifest` | `astra-bot.json` 有错误 | 修掉 `problems` 字段里列出的问题 | `bot_read` |
| `limit_reached` | 套餐里测试机器人的名额用完了 | 在 Astra Qt 里停掉或删掉另一个机器人 | `bot_list` |
| `not_running` | 机器人没在运行 | 用 `bot_start` 启动它 | `bot_start` |
| `no_device` | 手机没连上 | 连一部打开了 USB 调试的手机，或者启动 Astra Qt | `astra_status` |
| `no_screenshot` | 还没有截图 | 截个图 | `phone_screenshot` |
| `file_not_allowed` | 这个文件不该碰 | 只能是机器人文件夹里的文件：`.py .json .md .txt .toml .yaml .yml .ini .cfg`，最大 256 KB | `bot_files` |
| `edit_not_found` | 文件里没有这段文本 | 读一遍文件，把这段一字不差地抄下来，连缩进一起 | `bot_read` |
| `edit_not_unique` | 这段出现了好几次 | 取更大的一段，或者用 `replace_all: true` | `bot_read` |

## 常见情况

| 你看到什么 | 为什么 | 该怎么办 |
|---|---|---|
| `bot_logs` 显示 `ModuleNotFoundError: cv2` | 机器人有自己的 Python，里面没有 OpenCV | 往它的 `.venv` 里 `pip install astraqt-sdk`，或者从 Astra Qt 启动它（用自带的 Python） |
| `phone_tap` 就比例的问题回答 `bad_params` | 坐标里写的是像素而不是比例 | 用 0..1 的比例，或者加 `"units": "px"` |
| Astra Qt 运行时 `phone_text` 回答 `phone_busy` | 文本不能通过 ADB 发给在 Astra Qt 里打开的手机（会弄坏触摸） | 在 Astra Qt 里手动输入文本 |
| `cv_find` 什么都没找到，分数是 0.7 | 模板是从尺寸不同的帧上裁下来的 | 检查 `screen.base_width/base_height`，或者用 `cv_crop` 重新裁一次模板 |
| `bot_start` 回答 `needs_consent` | 测试机器人的首次运行要由人确认 | 在 Astra Qt 里按 "Allow"（允许） |
