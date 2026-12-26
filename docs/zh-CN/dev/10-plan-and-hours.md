# 玩家的订阅：套餐与时长

机器人知道玩家有哪种 Astra Qt 订阅，并据此决定给他什么。对局时长由 **Astra 服务器**
统计，你不用自己写计数器。

## 付费或对所有人免费

只有许可证是必需的：认证机器人要得到 Astra 服务器的许可才会启动，而这件事 SDK 会自己
处理好。其余的由你决定：

| 怎么做 | 在 `astra-bot.json` 里写什么 | 谁能启动它 |
|---|---|---|
| 按套餐，算时长 | `limits`，见下文 | `limits.plans` 里的那些套餐，只要还有时长 |
| 按套餐，不算时长 | 什么都不写 | 任何付费套餐 |
| 对所有人免费 | `"access": "all"` | 所有 Astra Qt 处于有效状态的人，试用也算 |

`access` 是你在目录里申请的东西：机器人发布时，我们会把它和 `limits` 一样复制到服务器上。

## 不同套餐给不同的数值

```python
steps = self.plan.choose({"basic": 10, "plus": 25, "pro": 50, "max": 1000})
```

套餐是 `basic`、`plus`、`pro`、`max`。缺了哪一个，就用离它最近的低一档套餐。当套餐
未知或者还没有套餐时（较旧的 Astra Qt、一次测试运行），用列出的值里**最低**的那个：机器人
绝不承诺超出它能给的东西。

## 时长与等级

限额写在 `astra-bot.json` 里。机器人发布时我们会把它们复制到服务器上；之后不用更新机器人
也能改它们。

```json
"limits": {
  "levels": [{"id": "high", "title": "高"}, {"id": "xhigh", "title": "超高"}, {"id": "max", "title": "最高"}],
  "plans": {
    "basic": {"hours": 48, "level": "high", "extra_level": "xhigh", "extra_hours": 10},
    "plus":  {"hours": 84, "level": "xhigh", "extra_level": "max", "extra_hours": 10},
    "max":   {"hours": null, "level": "max"}
  }
}
```

| 字段 | 含义 |
|---|---|
| `levels` | 从弱到强的等级。没有等级就不写它，那样 `level` 也不需要 |
| `hours` | 在 `level` 及以下每周的小时数，`null` 表示不限 |
| `extra_level`、`extra_hours` | 更高一级上的小时数。它有自己的计数器，**叠加在** `hours` 之上 |
| `unit` | `match`（只在对局进行中计时）或 `time`（机器人工作的全部时间）。不写就是 `match` |

不在 `plans` 里的套餐拿不到这个机器人。一周从订阅开始那天算起，剩下的时长不
结转。

## 一局对局

```python
from astra_bot import NoHours

def loop(self):
    table = self.find_table()               # 等待不计时
    with self.play(self.settings["level"]) as game:
        self.play_match(table, game.level)  # 套餐给的等级
```

- `self.play(level)` 向服务器申请一个通行凭据并等待回答。时长一直算到 `with` 代码块
  结束为止。
- `game.level` 可能比玩家要求的低：就按它来玩。
- 如果时长在对局中间用完了，就把这局打完。服务器不会允许下一局。
- **在**坐上牌桌**之前**就申请凭据：否则机器人占了位置却没法玩。

当不会再有新对局时，`self.play()` 会抛出 `NoHours`。你可以不管它：机器人会自己停下来，并把
原因显示给玩家。如果有什么事必须先收个尾：

```python
try:
    game = self.play("max")
except NoHours as stop:
    self.log.info(stop.message)   # 给玩家看的文本
    self.leave_lobby()
    raise
```

`stop.code`：`no_hours` 表示时长用完了，`refused` 表示服务器关闭了访问（比如订阅
到期了），`offline` 表示服务器一分钟内没有回答。

## 还剩多少

`self.plan.left` 和 `self.plan.extra_left` 是普通时长和更高一级时长剩下的秒数，`None` 表示不限。
`self.plan.week_ends` 是新的时长什么时候到，`self.plan.until` 是订阅的结束时间。

## 在自己的 PC 上试

这件事不需要订阅，SDK 会扮演服务器：

```
astra-bot run --plan basic              像一个用 Basic 的玩家
astra-bot run --plan basic --left 5     还剩 5 分钟：看看机器人怎么停下来
```

认证版本没法这样启动：它只听 Astra 服务器的。
