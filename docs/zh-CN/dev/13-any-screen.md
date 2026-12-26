# 一个机器人适配所有屏幕

你只有一部手机，玩家却有很多种：19.5:9、20:9、16:9、平板、模拟器。`self.screen` 会把你的
坐标和模板换算到玩家的屏幕上。它是可选的：`self.device` 和 `vision` 还和以前一样工作。

你需要 SDK 1.3.0。它在已发布的 Astra Qt 1.4.2 里也能用，但那一版内置的是 SDK 1.2.0：把新的
装进机器人文件夹，`py -m venv .venv` 然后 `.venv\Scripts\pip install astraqt-sdk`。

## 机器人为什么会坏掉

游戏不会把画面拉伸。按钮保持自己的大小，并贴着自己那条边："Play"（开始）贴在右下角，
牌桌贴在正中间。屏幕更长时，它们之间的距离就不一样了，从你手机上取的坐标
就会点偏。

## 怎么用

1. 写下**你自己**那张截图的尺寸（`astra-bot shot` 会打印出来）：

```json
"screen": { "base_width": 1440, "base_height": 3120, "orientation": "portrait" }
```

2. 裁模板。`crop` 会在模板旁边的 `templates/places.json` 里记住每一个是从哪儿来的：

```powershell
astra-bot crop shots\game.png 1040 2800 340 220 -o templates\play.png
```

3. 代码里用 `self.screen` 代替 `vision` 和 `self.device`：

```python
def loop(self):
    if self.screen.tap_template("templates/play.png"):       # SDK 知道缩放和位置
        self.status("游戏中")
    self.screen.tap(1290, 2950, anchor="bottom right")       # 你那张截图的像素
    self.screen.swipe((200, 2900), (720, 1560))              # 把一张牌从手里打到桌上
    self.sleep(0.5)
```

| 调用 | 它做什么 |
|---|---|
| `find(template, threshold=0.85, region=None)` | 查找模板：先在裁它的地方找，然后在整个屏幕上找；返回 `Match` 或 `None` |
| `wait_for(template, timeout=10)`、`tap_template(template, timeout=0)` | 等它出现；找到并点击 |
| `tap(x, y)`、`hold(x, y, ms=600)`、`swipe(from, to, ms=300)` | 数字是你那张截图的像素，`Match` 和 `Point` 是已经找到的位置 |
| `frame()` | 用你那张截图的像素表示的帧：基准为 1440×3120 时，1080×2400 看起来像 1440×3200 |
| `region(x, y, w, h)`、`point(x, y)` | 这块区域或这个点在玩家屏幕上的位置，给 `frame().crop(...)` 用 |
| `to_device(x, y)` | 给 `self.device` 用的比例，比如 `with self.device.finger(0, self.screen.to_device(300, 2700)):` |
| `size` | 用你的像素表示的玩家屏幕尺寸 |

`self.screen` 找到的东西用 `self.screen.tap` 点，`vision` 在普通帧上找到的东西用 `self.device.tap` 点。

## 锚点

`anchor` 说明按钮贴着哪条边：`left`、`right`、`top`、`bottom`、`center` 和 `stretch`（按百分比
定位），比如 `"bottom right"`。不写它时，SDK 会取最近的那条边，并把屏幕中间三分之一的
部分按中心算。这是猜的，通常猜得对。如果某个按钮在别的屏幕上偏了，就自己写 `anchor`：
写在调用里，或者在裁的时候写，`astra-bot crop ... --anchor "bottom right"`。

## 游戏的缩放：screen.scale

| 取值 | 什么时候用 |
|---|---|
| `"short"`（不写这个字段也一样） | 按钮大小跟着短边走；适合大多数游戏 |
| `"width"`、`"height"` | 跟着宽度或高度走：在平板上看得出区别 |
| 0 到 1 之间的一个数 | 介于两者之间，就像 Unity 里的 Match：0 是宽度，1 是高度 |
| `"auto"` | SDK 按它找到的第一个模板量出缩放比例，并为这块屏幕记住它 |

## 怎么检查别的屏幕

**在你自己的手机上。** 手机会临时切换成另一种尺寸的屏幕，游戏就会按玩家看到的样子
来摆它的按钮：

```powershell
astra-bot shot --screen 1080x2400 -o shots\20x9.png
astra-bot run . --screen 720x1600
```

`astra-bot` 在改任何东西之前都会先问一声，并在结束时把原来的屏幕恢复回去。如果数据线提前拔了，
下一次带 `--screen` 启动或者 `astra-bot screen reset` 都会把它恢复回来。最常见的屏幕是 `1080x2400`、
`1080x2340`、`720x1600`、`1440x3120`，模拟器的 `1080x1920` 和 `720x1280`，平板的 `1600x2560`。

在 realme、OPPO 和 OnePlus 上，先在开发者选项里打开 "Disable permission monitoring"（停用权限监控），
小米上是 "USB debugging (Security settings)"（USB 调试，安全设置）。

**用截图。** 把不同手机的截图收集到一个文件夹里，比如从玩家那里收集：

```powershell
astra-bot screens shots .
```

这条命令会显示哪个模板在哪张截图上找到了，以及在什么位置。在图片编辑器里拉伸到另一种尺寸的
截图不行：真正的游戏会把按钮摆在别的地方。

## 如果某种屏幕完全不合适

写明机器人能适配哪些比例，长边比短边：

```json
"screen": { "base_width": 1440, "base_height": 3120, "aspect": [1.77, 2.4] }
```

在别的屏幕上，机器人不会启动，而且会马上说明原因，而不是在对局中途才停下来。

## 迁移一个只为一部手机写的机器人

1. 写上你手机的 `base_width` 和 `base_height`。
2. 自己读像素的代码：改用 `frame = self.screen.frame()`。在你自己的手机上，帧还是原样。
3. 按数字点击：`self.device.tap(x, y)` → `self.screen.tap(x, y)`。区域：`self.screen.region(x, y, w, h)`。
4. 检查 `--screen 1080x2400` 和 `--screen 720x1600`，在点偏的地方写上 `anchor`。
5. 机器人里你自己那套 `wm size` 不再需要了：玩家的屏幕保持原样。

## self.screen 做不到什么

- 另一套界面布局：如果游戏在平板上显示的是别的按钮，就需要它们自己的模板。
- 很小的图案：在 720×1600 上，一个数字只有它在 1440×3120 上的一半大，可能根本认不出来。请在 `720x1600` 上检查。
- 旋转：为竖屏写的机器人在横屏上不工作。

示例：[examples/any-screen](../../../examples/any-screen/)。
