# 机器人 API

```python
from astra_bot import Bot, run, vision, Frame, Match, Point, CallError, Stopped
```

## 生命周期

```python
class MyBot(Bot):
    def on_start(self): ...            # 只执行一次，在第一次 loop() 之前
    def loop(self): ...                # 反复执行；返回 False 结束这次运行
    def on_stop(self, reason): ...     # 结束时执行一次；机器人没有 workspace 时这里可以点击
    def on_series(self, state): ...    # 队列、目标或暂停状态变了（工作区）
    def on_action(self, action): ...   # 用户按了 workspace.actions 里的某个按钮
    def on_clip(self, clip): ...       # 开始了一段录像，或者录像已保存
    def on_settings(self, changed): ...# 用户在机器人运行时改了设置
    def on_ui(self, event): ...        # 用户动了你面板里的某个控件（self.ui）
    def on_pause(self): ...            # 用户把手机拿走了
    def on_resume(self): ...           # 又还回来了

if __name__ == "__main__":
    run(MyBot)
```

`on_stop` 里的 `reason`：

| `reason` | 什么时候 |
|---|---|
| `finished` | `loop()` 返回了 False，或者 `self.stop()` 没有给自己的原因 |
| `user` | 用户按了 "Stop"（停止） |
| `licence` | 许可证到期了，或者程序把它收走了 |
| `no_hours` / `refused` / `offline` | 套餐的时长用完了 / 服务器拒绝了 / 服务器没有回答（`NoHours`） |
| `device_lost` | 手机或模拟器断开了 |
| `app_exit` | Astra Qt 正在关闭 |
| `host_gone` | 程序不在了：机器人的 `stdin` 被关闭 |
| `stop` | 宿主关闭了输入（`stopping`）：带 `workspace` 的机器人已经在停止 |
| `replay_end` | 录制播完了（`astra-bot replay`） |
| `call_failed:<code>` | 对宿主的一次调用失败了（`CallError`），比如 `call_failed:timeout` |
| `error:<Exception>` | 机器人崩溃了 |

运行根本没开始时完全不会走到 `on_stop`：`bad_manifest`、`no_hello`、`bad_protocol`、
`wrong_bot`、`bad_run_kind`、`no_licence`。它们会出现在日志和退出码里（docs/en/PROTOCOL.md 里的
`stopped.reason`）。

`on_stop` 有 15 秒时间，其中 `self.sleep()` 一次最多等 2 秒。只有没有 `workspace` 的机器人里才能点击：
有 `workspace` 时，从停止的第一秒起输入就被关闭，SDK 会跳过这些点击。
`on_stop` 抛出的异常（包括 `self.stop()`）不再破坏运行的收尾：SDK 会往日志里写一行，
然后正常结束。

用户拿着手机的时候（暂停），点击会等待，`self.sleep()` 也不会结束 — 机器人之后会从
原地继续。你不用为此做任何事。

## self 给你什么

| | |
|---|---|
| `self.device` | 画面和输入 |
| `self.screen` | 在任何屏幕上使用你手机的坐标和模板（[屏幕](13-any-screen.md)） |
| `self.app` | Astra Qt 的工具：操作方案、宏、录像、AI、HUD |
| `self.ui` | 在 Astra Qt 窗口里属于你自己的面板（[面板](09-ui.md)） |
| `self.bridge` | 通往你游戏的桥接（[GAME_BRIDGE](../../en/GAME_BRIDGE.md)） |
| `self.settings` | 设置（只读），`self.settings["rounds"]` |
| `self.mode` | 运行模式的 id |
| `self.log` | 日志：`self.log.info(...)`、`.warning`、`.error`；在 Astra Qt 里可见 |
| `self.data_dir` | 存放机器人文件的文件夹（状态、缓存），在多次运行之间保留 |
| `self.manifest` | 解析好的清单文件 |
| `self.run_kind` | `"test"` 或 `"verified"` |
| `self.stopping`、`self.paused` | 标志位 |

## 等待和停止

| | |
|---|---|
| `self.sleep(seconds)` | 暂停。用它代替 `time.sleep`："Stop" 会立刻打断它 |
| `self.wait_until(function, timeout, interval=0.25)` | 等到函数返回真值为止；返回 `True`/`False` |
| `self.wait_for(template, timeout=10, threshold=0.85, region=None)` | 等某张图片出现；返回 `Match` 或 `None` |
| `self.tap_template(template, timeout=0)` | 找到并点击；点到了返回 `True` |
| `self.stop(reason="finished")` | 从代码里结束这次运行 |
| `self.thread(function, *args, name=None)` | 在单独的线程里做自己的事；返回一个 `Thread` |

停止是建立在 `Stopped` 异常之上的：用户按 "Stop" 时，它会从 `sleep` 和各种点击里飞出来。
和 `KeyboardInterrupt` 一样，它不是继承自 `Exception` 的，所以你代码里的 `try/except Exception`
捕获不到它。不要写光秃秃的 `except:`，设备错误要用 `except CallError` 捕获。

### 你自己的线程

`self.thread(self.watch_chat)` 会启动一个后台线程："Stop" 会悄悄穿过它（线程里的 `Stopped`
只是结束这个线程），而其他任何错误都会连同调用栈写进日志，不会结束这次运行。
各个钩子（`on_settings`、`on_ui`、`on_series`、`on_action`……）始终在 `loop()` 的线程里运行，所以你
不用自己加锁；在后台线程里 `self.sleep()` 和输入照常工作，同样会被 "Stop" 打断。
`Connection.call`（对宿主的任何调用）可能连续等上两个超时：
先是调用队列，然后是回答本身 — `timeout=15` 时最多就是 30 秒。

## 状态和历史

```python
self.status("运行中", coins=120, runs=3)    # 状态行 + 卡片上的字段
self.event("drop", "掉落了一把剑", rarity="epic")   # 历史里的一行
self.counter("coins", 5)                  # 简单的计数器：+5，返回总数
self.preview(image)                       # 卡片上的一张图（带你自己画的框的帧）
```

`status` 可以经常调用：SDK 每秒最多发送 5 次。没人在看机器人卡片的时候，`preview`
不花任何代价。

## 设备：self.device

### 帧

```python
frame = self.device.frame()          # Frame：frame.image（numpy BGR）、frame.width、frame.height
frame = self.device.frame(max_side=960)   # 小一点 — 搜索更快
frame.pixel(100, 200)                # (B, G, R)
piece = frame.crop((x, y, w, h))     # 帧的一部分：它的坐标从该区域的角上算起
frame.save("debug.png")
```

裁出来的帧保留着 `piece.origin` — 它的左上角在完整帧里的像素位置 — 而 `piece.to_full(hit)`
会把在这块上找到的东西换回完整帧的坐标。在一块上做 `vision.find` 返回的仍然是这块的
坐标：`self.device.tap(piece.to_full(hit))`。

在 Astra Qt 里一帧 1–10 毫秒就到（画面流）。在 `astra-bot run`（ADB）里要 0.3–1.5 秒，
取决于屏幕分辨率：在大屏幕上 SDK 会自己选择快速的 JPEG 截图
（`ASTRA_ADB_CAPTURE=raw` 给出精确的像素，但更慢）。调试图像识别时，录制更
方便（`astra-bot record` / `replay`）。

### 坐标

任何地方你都可以传**帧像素**（整数）、**屏幕比例**（小数，从 0 到 1）、
一个 `Point` 或者一个 `Match`：

```python
self.device.tap(540, 1650)       # 最新一帧的像素
self.device.tap(0.5, 0.85)       # 比例：宽度的正中间，高度的 85%
self.device.tap(match)           # 找到的模板的中心
```

### 输入

| | |
|---|---|
| `tap(point)` | 一次点击 |
| `hold(point, ms=600)` | 长按 |
| `swipe(from, to, ms=300)` | 滑动 |
| `touch("down"/"move"/"up", point, pointer=0)` | 多点触控，手指 0–9：Astra Qt 里的手机和演示画面；通过 ADB 只有 0 号手指 |
| `with finger(0, point) as f: f.move(point)` | 会自己松开的手指，出错时也一样（[两根手指](11-workspace.md#同时用两根手指)） |
| `release()` | 松开所有手指 |
| `key("back")` / `back()` / `home()` | Android 按键：返回、主页、最近任务、回车、删除、volume_up/down、power |
| `text("hello")` | 输入文本（通过 ADB 只能输入拉丁字母） |

### 应用和其他

| | |
|---|---|
| `foreground()` | 屏幕上那个应用的包名 |
| `game_open()` | 清单文件里的游戏是否在屏幕上 |
| `start_app()` / `stop_app()` | 启动/关闭游戏（只限 `game.packages` 里的包） |
| `clipboard(text=None)` | 剪贴板（Astra Qt） |
| `push_file("data/save.json")` | 把机器人文件夹里的文件放进 `/sdcard/Download`（`files` 权限） |

## 图像识别：vision

```python
hit = vision.find(frame, "templates/play.png", threshold=0.85, region=(0, 0.5, 1, 0.5))
hits = vision.find_all(frame, "templates/coin.png", 0.9, max_results=20)
best = vision.find_any(frame, ["templates/ok.png", "templates/ok_pressed.png"])
```

- `Match`：`x, y, w, h, score, name`，`match.center`。
- `region` 是以像素或比例表示的 `(x, y, w, h)`：只在那里搜索（更快，也不会误中）。
  比例是指四个数都在 0..1 之内、并且至少有一个是小数的区域：
  `(0, 0.5, 1, 0.5)` 是帧的下半部分。四个数都是整数就是像素：`(0, 0, 1, 1)` 是
  1×1 像素的一块。混着写会被拒绝（`(0, 0.5, 1920, 0.5)` 是错误）。
- 透明的 PNG 按它不透明的部分匹配：在图片编辑器里把背景抠掉。
- 清单文件里有 `screen.base_width/base_height` 时，模板会自己缩放。否则就用 `scale=0.5`。
  缩放跟着**短**边走（游戏界面的大小跟着屏幕高度走）：2400×1080 的
  截图在 1920×1080 的帧上是 1.0，在 2560×1440 上是 1.333。当帧的宽高比不同、
  并且在那个缩放下什么都没找到时，SDK 会用旧的长边缩放再找最后一遍。
- `gray=True` 在灰度里搜索（更快，不在乎颜色）。

| 颜色和画面 | |
|---|---|
| `find_color(frame, (B,G,R), tolerance=20, region=None)` | 该颜色像素的中心，找不到就是 `None` |
| `count_color(...)` | 这样的像素有多少个 |
| `color_near(frame, point, (B,G,R), tolerance)` | 那个点的颜色是否足够接近？ |
| `bar_fill(frame, region, (B,G,R))` | 血条/蓝条有多满：0..1 |
| `diff(a, b, region)` / `changed(a, b)` | 画面变了没有 |

OpenCV 里的颜色是 **B, G, R**，不是 RGB。

要识别文字就接任意一个 OCR 库（比如 `rapidocr`）。

## Astra Qt 的工具：self.app

| | 权限 |
|---|---|
| `profile_keys()` | `app.profile` — 游戏操作方案里的按键 |
| `press_key("Q")` | `app.profile` — 像从键盘上那样按下它 |
| `macros()`、`run_macro(id)` | `app.macros`；暂未提供：Astra Qt 1.3.1 回答 `unsupported` |
| `record("save_replay", seconds=30)` | `app.record` — 保存最后几秒的视频 |
| `ai_ask("画面上有什么？")` | `app.ai`；暂未提供：Astra Qt 1.3.1 回答 `unsupported` |
| `hud([{"kind": "box", "x":.., "y":.., "w":.., "h":.., "text": "mob"}])` | `app.ui` — 画在手机窗口上面的图形 |
| `notify("完成", "收集了 100 个")` | — 托盘里的一条通知 |

在 `astra-bot run` 里，它们全都（除了 `notify` 和 `hud`）回答 `CallError("unsupported")`：请在 Astra Qt 里检查。

## 按键和鼠标：self.keys、self.mouse

机器人可以用和真人一样的按钮来玩：用按键和鼠标移动，而不是坐标。每个按钮在画面上的
位置写在**布局**里。它就是 Astra Qt 普通的操作方案：在编辑器里摆好按钮
（Ctrl+Shift+K），再把方案文件放进机器人文件夹。

```json
"permissions": ["app.profile"],
"layout": "layout.json"
```

```python
self.keys.press("Q")                    # 按下并松开
self.keys.hold("W", 1.5)                # 按住一秒半
with self.keys.held("W", "Shift"):      # 在代码块执行期间一直按住
    self.mouse.move(400, 0)             # 同时把镜头向右转
    self.mouse.click("left")            # 鼠标按键：left、right、middle、back、forward
self.mouse.move(0, -150, ms=300)        # 0.3 秒内平滑地向上
```

- 没有 `layout` 时，会取用户在“Controls”（操作）页面上选的方案，但只在“Phone in Astra Qt”（Astra Qt 里的手机）
  这个设备上有效。有了自己的布局，机器人就不依赖用户给按键分配了什么，在任何设备上都能用。
- `self.keys.names` — 布局里的按键和它们的标签，`self.keys.source` — `"bot"` 或 `"user"`，`self.keys.reload()`
  会重新读取它。
- `mouse.move(dx, dy)`：`dx` 向右，`dy` 向下。单位是在宽 1920 像素的手机窗口里、灵敏度为 1.0 时
  鼠标移动的一个像素。灵敏度、DPI、窗口大小以及窗口是否处于活动状态都不影响：同一条命令
  就是同样的转动幅度。不写 `ms` 时速度是每秒 3750 个单位。
- 按键和鼠标也是触摸，所以对它们同样适用：暂停、“Stop”、屏幕上有别的应用、每秒 120
  次移动的上限。代码块结束时、出错后以及机器人停止时，所有按住的东西都会松开。
- 支持：普通按钮、双击和多连击、滑动、摇杆、鼠标视角和 Android 按键（在 Astra Qt 里的手机上
  只有 Back 和 Home）。瞄准（`KMT_AIM`）和宏只在用户自己的方案里有效。
- 在通过 ADB 连接的模拟器上只有一根手指：按键和视角同时来会得到 `CallError("busy")`。
- 有了布局不等于可以不公平地玩：竞技模式里的自瞄和压枪被[规则](07-rules.md)
  禁止，这样的机器人不会被目录接受。

现成的机器人是 `examples/keys-demo`，它不需要手机。老的 `self.app.press_key()` 保持原样。

## 面板：self.ui

```python
self.panel = (self.ui.panel("main", "点击器")
              .toggle("farm", "挂机", True)
              .slider("speed", "暂停，秒", 1.0, min=0.2, max=5.0, step=0.1)
              .button("reset", "重置")
              .log("log", 6))
self.panel.show()                       # False — 这个宿主不画面板，机器人继续运行
self.panel.append("log", "第 12 圈")      # 往面板日志里写一行
self.sleep(self.panel["speed"])         # 滑块的值
```

按下和改变会送到 `on_ui(event)` 里：`event.panel`、`event.id`、`event.event`（`change` 或
`click`）、`event.value`。它需要 `app.ui` 权限。详情：[机器人面板](09-ui.md)。

## 错误

`CallError.code`：`bad_params`、`not_permitted`、`not_foreground`、`rate_limited`（每秒超过 30 个
动作）、`paused`、`device_lost`、`timeout`、`unsupported`、`internal`。`DeviceLost` 表示手机
断开了。未处理的异常会让机器人以退出码 1 停止，并在日志里留下完整的调用栈。
