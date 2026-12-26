# astra-bot.json 清单文件

机器人文件夹根目录下的一个文件。Astra Qt 按它显示机器人卡片、绘制设置表单、
申请权限并启动进程。用 `astra-bot check` 检查它。

```json
{
  "format": "astra-bot",
  "format_version": 1,
  "id": "nick.coin-farm",
  "name": "Coin Farm",
  "version": "1.2.0",
  "author": { "name": "nick", "contact": "@nick" },
  "description": "在跑图模式下收集金币。",
  "game": { "title": "示例游戏", "packages": ["com.example.game"], "require_foreground": true },
  "entry": { "python": "main.py" },
  "sdk": ">=1.0",
  "permissions": ["app.macros"],
  "screen": { "base_width": 2340, "base_height": 1080, "orientation": "landscape" },
  "modes": [
    { "id": "run", "title": "跑图", "sub": "一路跑并收集金币" },
    { "id": "daily", "title": "日常", "sub": "领了奖励就走" }
  ],
  "settings": [
    { "key": "rounds", "type": "int", "label": "跑图次数", "default": 10, "min": 1, "max": 500 },
    { "key": "delay", "type": "float", "label": "暂停，秒", "default": 0.8, "min": 0.1, "max": 10 },
    { "key": "boost", "type": "bool", "label": "领取加速", "default": false },
    { "key": "route", "type": "choice", "label": "路线", "default": "left",
      "options": [{ "value": "left", "label": "左" }, { "value": "right", "label": "右" }] },
    { "key": "note", "type": "text", "label": "备注", "default": "", "max_length": 40 }
  ],
  "status_fields": [ { "key": "coins", "label": "金币" }, { "key": "runs", "label": "次数" } ],
  "changelog": [
    { "version": "1.2.0", "date": "2026-12-26", "ru": ["Бот сам забирает награды"],
      "en": ["The bot collects rewards by itself"] }
  ]
}
```

## 字段

| 字段 | 是否必填 | 说明 |
|---|---|---|
| `format`、`format_version` | 是 | `"astra-bot"` 和 `1` |
| `id` | 是 | 3–64 个字符，取自 `a-z 0-9 . - _`，最好写成 `author.name`。它永远不能改：目录、更新和许可证都按它走 |
| `name` | 是 | 最多 60 个字符 |
| `version` | 是 | `1.0.0`；每一个要进目录的新构建都需要一个新版本号 |
| `author` | 是 | `{"name", "contact"}` 或一个字符串 |
| `description` | 否 | 最多 500 个字符 |
| `game.packages` | 否 | 机器人在其中工作的 Android 包 |
| `game.require_foreground` | 否 | 设置了 `packages` 时默认为 `true`：当屏幕上是别的应用时，Astra Qt 不会让机器人点击 |
| `entry` | 是 | `{"python": "main.py"}`；进目录的版本由我们自己构建 exe |
| `sdk` | 否 | 机器人在哪个 SDK 版本上检查过 |
| `permissions` | 否 | 见下文 |
| `screen` | 否 | 模板是从多大的截图上裁下来的、屏幕方向，以及 `max_fps` — 机器人每秒需要多少帧（1–30，默认 4）。可选的 `scale` 和 `aspect`：[一个机器人适配所有屏幕](13-any-screen.md) |
| `icon`、`cover` | 否 | 机器人的图片：机器人文件夹里的 PNG、JPEG 或 WebP 文件 |
| `min_host` | 否 | 机器人能运行的最低 Astra Qt 版本，比如 `"1.5.0"`。Astra Qt 从 1.5.0 起会检查它；1.4.2 及更早的版本不认识这个字段，照样启动机器人 |
| `access` | 否 | 在目录里谁能拿到这个机器人：`"paid"` — 按套餐（不写这个字段也一样），`"all"` — 对所有人免费，不计时长：[套餐与时长](10-plan-and-hours.md#付费或对所有人免费) |
| `layout` | 否 | 给 `self.keys` 和 `self.mouse` 用的按键布局，需要 `app.profile` 权限：[按键和鼠标](03-api.md) |
| `workspace` | 否 | 英雄、队列、行为方案、动作按钮、演示画面：[工作区](11-workspace.md) |
| `i18n` | 否 | 标签的翻译：`{"en": {"Герои": "Heroes"}}` |
| `modes` | 否 | 运行模式；第一个是默认的；代码里是 `self.mode` |
| `settings` | 否 | 最多 120 个设置项（1.5.0 之前的 Astra Qt — 40 个），在 Astra Qt 里是表单；代码里是 `self.settings["key"]` |
| `status_fields` | 否 | 卡片上 `self.status(...)` 各字段的标签 |
| `changelog` | 否 | 每个版本改了什么，最新的在最前面：`{"version", "date", "ru": [...], "en": [...]}`。可选：[版本历史](06-publishing.md#2-改了什么版本历史) |

## 设置项

| `type` | 字段 | 代码里 |
|---|---|---|
| `bool` | `default` | `True` / `False` |
| `int` | `default`、`min`、`max`、`step` | `int`，始终在 `min..max` 之内 |
| `float` | `default`、`min`、`max`、`step` | `float` |
| `choice` | `options`（`[{value, label}]` 或一列值）、`default` | 那个 `value` |
| `text` | `default`、`max_length`（最多 2000） | `str` |

它们都可以写 `key`（拉丁字母、数字、`_`）、`label`（最多 60 个字符）和 `help`（提示，最多
300 个字符）。它们也都可以写 `group`（表单里的分组）、`unit`（单位）、`depends_on`（设置项在什么时候
可用）、`scopes`（`hero`、`device`）、`restart`（需要重启），`text` 还有 `secret`，`choice` 的选项还有 `image`。
详情：[WORKSPACE.md](../../en/WORKSPACE.md#settings-the-new-fields)。
给编辑器用的完整文件 schema：`docs/astra-bot.schema.json`（写在清单文件开头的 `"$schema"`）。

送到的值已经检查过了：SDK 会转换类型，并把数字保持在范围之内。
用户可以在机器人运行时改设置：`self.settings` 会更新，并且会调用 `on_settings(changed)`。

## 权限

| 权限 | 它给什么 | 用户看到什么 |
|---|---|---|
| `app.profile` | 按布局使用按键和鼠标（`self.keys`、`self.mouse`、`self.app.press_key`） | 首次运行前的清单 |
| `app.macros` | 运行用户的宏 | 同上 |
| `app.record` | 录像并重放最后几秒 | 同上 |
| `app.ai` | 就画面内容向用户自己的 AI 提问（暂未提供） | 这次提问从他在服务商那里的账户扣费 |
| `app.ui` | 在 Astra Qt 窗口里显示自己的面板和调试图形（[面板](09-ui.md)） | 同上 |
| `files` | 把机器人文件夹里的文件发到手机 | 同上 |
| `bridge` | 连接到你游戏里的桥接 | 同上 |
| `adb` | adb 的路径和设备序列号：机器人自己操作手机 | **一条警告** |
| `network` | 访问互联网（在申请里说明去哪里、为什么） | 同上 |

没有权限时方法会返回 `not_permitted` 错误。只拿你需要的：每多一个
权限，目录审核就更慢一点。
