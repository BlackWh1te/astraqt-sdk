# 工作区：英雄、队列、历史、录制

你需要 **Astra Qt 1.5.0** 和 **SDK 1.3.0**。你用 `astra-bot.json` 里的数据描述机器人，用户在 Astra Qt 里
指挥它：机器人没有自己的窗口、网页和服务器。协议的确切规则在
[WORKSPACE.md](../../en/WORKSPACE.md) 里，现成的例子是 `examples/workspace-demo`。

## 用户得到什么

| 标签页 | 它从哪里来 |
|---|---|
| "Overview"（概览） | 人人都有：进度、帧、延迟、带你自己画的区域的预览图、`status_fields` 里的字段 |
| "Heroes"（英雄，或者你自己起的名字） | `workspace.collections` + `self.collections[...].update()` |
| "Queue"（队列） | `workspace.series` + `self.series` |
| "Settings"（设置） | `settings`，人人都有 |
| "Images"（图片） | `icon`、`cover`、英雄和模式的图片；用户可以把其中任何一张换掉 |
| "History"（历史） | 会话人人都有，对局来自 `self.series` |
| "Journal"（日志）、"Recordings"（录制） | 人人都有，不用写代码 |

## 带队列的最短机器人

```python
from astra_bot import Bot, run

class Arena(Bot):
    def loop(self):
        job = self.series.next()              # 暂停时会等待；None — 目标达成或者队列跑完了
        if job is None:
            return False
        self.open_hero(job.hero)              # 你的代码：选中 job.hero 和模式 job.mode
        self.find_match()                     # 搜索对局；被取消了 — 直接 return，对局还没开始
        with self.series.match(job, id=self.read_match_id()) as match:
            while (result := self.see_result()) is None:
                self.play_step(job)
            match.result(result, trophies=self.see_trophies())

if __name__ == "__main__":
    run(Arena)
```

```json
"workspace": {
  "version": 1,
  "collections": [ { "id": "heroes", "title": "英雄", "singular": "英雄", "source": "data/heroes.json",
    "fields": [ { "key": "level", "label": "等级", "type": "int", "role": "level" },
                { "key": "trophies", "label": "奖杯", "type": "int", "role": "trophies" } ] } ],
  "series": { "collection": "heroes", "goals": ["matches", "wins", "trophies", "time"] }
}
```

## 由程序来数对局

- `self.series.next()` — “接下来打谁”。它会检查目标、队列、对局之后的停顿和待确认的结果。
- `with self.series.match(job, id=...)` — 一局对局的开始和结束。每一局的 `id` 都必须是自己的：游戏里的
  战斗编号，或者 `run-number`。不给 `id` 时 SDK 会自己编一个，但那样这一局在机器人崩溃之后就
  没法接着往下算了。
- `match.result("win" | "loss" | "draw" | "unknown", trophies=8)`。结算画面会持续很多帧：你想发多少次就发
  多少次，它只会算一次。没认出来 — 就老实说 `"unknown"`：系列会停下来，由用户自己填结果。
- `match.result(...)` 和 `report(...)` 会返回程序的回答：`counted`、`duplicate`、`conflict`（已经记录了另一个
  结果）、`goal_reached`、`hold`、`progress`。
- `match.cancel("device_lost")` — 这局作废，不算数。如果你是因为出错或者按了 "Stop" 而离开 `with` 的，SDK 会自己取消它。
- 离开 `with` 时既没有结果也没有取消，等同于 `"unknown"`。
- `self.series.report(id, result)` — 事后再发送结果，比如上一次运行中被打断的那一局
  （`self.series.open_match`）。

## 英雄

```python
self.collections["heroes"].update({"ember": {"level": 9, "trophies": 512}}, source="screen")
```

只发送你真的读到的东西。一无所知的字段，程序会显示成一个破折号，而不是零。对局数
和胜率由程序根据历史算出来。

## 行为方案

```python
class Arena(Bot):
    profiles = {"calm": CalmStyle, "bold": BoldStyle}   # 机器人里普通的类
    def play_step(self, job):
        self.behaviour().step(self)                     # 为这一局选中的方案对象
```

这个对象每次运行只创建一次：`CalmStyle()`，或者当构造函数需要机器人时是 `CalmStyle(bot)`。清单文件的
`workspace.profiles` 里写着同样的那些 `id`。程序只传 `id`：没法用它来加载或运行
别人的代码。

## 识别区域和动作按钮

```python
self.regions([{"label": "球", "x": .41, "y": .30, "w": .05, "h": .08, "score": .93}])   # 在 "Overview" 里可以看到

def on_action(self, action):                 # workspace.actions 里的一个按钮
    if action.id == "scan_heroes":
        return f"读到的英雄：{self.scan()}"   # 用户会看到这段文本
```

这些框 1.5 秒后自己消失（`ttl_ms`）。这一组被跳过时 `regions()` 返回 `False`：每秒发得太多了。

## 同时用两根手指

```python
with self.device.finger(0, (0.2, 0.75)) as move, self.device.finger(1, (0.85, 0.75)) as aim:
    move.move((0.25, 0.70))
    aim.move((0.80, 0.60))
```

离开 `with` 时手指会松开，出错时也一样；暂停时、按 "Stop" 时以及设备丢失时，由程序自己
来做这件事。中途暂停：SDK 会等待，并在下一次 `move` 时重新把手指按下去。你需要一部在 Astra Qt 里打开的
手机或模拟器，或者演示画面；光走 ADB 只有一根手指能用。移动：所有手指加起来每秒最多 120 次。

如果别的应用盖住了游戏（来电、通知），SDK 会等它走开，期间什么都不按。

帧和手指可以在不同的线程里：一帧慢了不会把触摸拖住。

## 每秒超过四帧

清单文件里写 `"screen": { "max_fps": 15 }`，最多 30。你能处理多少就要多少。真实的帧率和延迟
显示在 "Overview" 上。画面静止时手机不发新帧：最后一帧会晚 150–500 毫秒才到。

## 没有手机：演示画面

选择 "Demo screen"（演示画面）这个设备，或者运行 `astra-bot run . --demo --goal matches:10`。配上你自己的脚本
（`workspace.demo`），它就是一个简单的游戏：各种画面、按钮、摇杆、对局结果。凡是在真机上难抓的情况都在它上面
检查：`"results": ["win", "unknown", "lost", "cancel"]`、"Minimise the game"（最小化游戏）和 "Disconnect"（断开连接）按钮、1600×900、1600×896、1920×1080 这几种尺寸。

## 放在自己的 .venv 里的神经网络

机器人文件夹里有 `.venv` 时，Astra Qt 会从它那里启动机器人。自带的 Python（3.12、numpy、OpenCV、SDK）这时就不参与了。

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install astraqt-sdk onnxruntime-directml
```

| Python | onnxruntime-directml |
|---|---|
| 3.11、3.12、3.13、3.14 | 1.24.4 |
| 3.10 | 1.23.0 |

- **只装一个**包：`onnxruntime-directml` 和 `onnxruntime` 会互相覆盖。两个里面都有 CPU 支持。
- 在 `numpy`、`cv2` 和 `astra_bot` 之前 `import onnxruntime`：这个库会在自己旁边找自己的 `DirectML.dll`。
- DirectML 需要 `enable_mem_pattern = False` 和顺序执行模式。
- 回退方案就是同一份代码换一个 provider：

```python
import onnxruntime as ort

def session(path):
    options = ort.SessionOptions()
    options.enable_mem_pattern = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    for providers in (["DmlExecutionProvider", "CPUExecutionProvider"], ["CPUExecutionProvider"]):
        try:
            return ort.InferenceSession(path, options, providers=providers)
        except Exception:                      # 没有支持 DirectX 12 的显卡，或者显存被占着
            continue
    raise RuntimeError("这个模型在显卡上和处理器上都没加载起来")
```

在 `on_start` 里加载模型：机器人只有 20 秒时间来 `ready`，所以不要放在模块层级。`.venv` 不适合
目录：认证机器人跑在自带的 Python 上，所以要用的库请提前和我们商量。

## 数据存在哪里

- `self.data_dir` — 机器人的文件夹，你想往里写什么都行。
- 历史、队列、换掉的图片、日志和录制列表属于程序，存在另外的地方；机器人
  看不到它们。更新机器人不会动它们。这些东西都不会发到任何地方。
- `secret` 类型的值是加密保存的，日志里显示成 `•••`。
