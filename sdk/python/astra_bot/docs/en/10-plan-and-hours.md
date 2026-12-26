# The player's subscription: plan and hours

The bot knows which Astra Qt subscription the player has and decides what to give on it. Hours of matches are counted
by the **Astra server**, you do not have to write a counter.

## Paid, or free for everybody

Only the licence is mandatory: a verified bot starts with the permission of the Astra server, and the SDK takes care of
that by itself. The rest is up to you:

| How | What to write in `astra-bot.json` | Who can start it |
|---|---|---|
| by plan, with hours | `limits`, see below | the plans in `limits.plans` while there are hours left |
| by plan, without hours | nothing | any paid plan |
| free for everybody | `"access": "all"` | everybody whose Astra Qt is active, the trial too |

`access` is what you ask for in the catalogue: when the bot is published we copy it to the server, like `limits`.

## Different values for different plans

```python
steps = self.plan.choose({"basic": 10, "plus": 25, "pro": 50, "max": 1000})
```

The plans are `basic`, `plus`, `pro`, `max`. If one is missing, the nearest lower plan is used. When the plan is
unknown or there is none yet (an older Astra Qt, a test run), the **lowest** of the listed values is used: the bot
never promises more than it may give.

## Hours and levels

Limits live in `astra-bot.json`. When the bot is published we copy them to the server; after that they can be changed
without an update of the bot.

```json
"limits": {
  "levels": [{"id": "high", "title": "High"}, {"id": "xhigh", "title": "X-High"}, {"id": "max", "title": "Max"}],
  "plans": {
    "basic": {"hours": 48, "level": "high", "extra_level": "xhigh", "extra_hours": 10},
    "plus":  {"hours": 84, "level": "xhigh", "extra_level": "max", "extra_hours": 10},
    "max":   {"hours": null, "level": "max"}
  }
}
```

| Field | Meaning |
|---|---|
| `levels` | levels from weak to strong. Leave it out if you have none, then `level` is not needed either |
| `hours` | hours a week on `level` and below, `null` means unlimited |
| `extra_level`, `extra_hours` | hours on a level above. A counter of its own, **on top of** `hours` |
| `unit` | `match` (hours are counted only during a match) or `time` (all the time the bot works). `match` if left out |

A plan that is not in `plans` does not get the bot. The week counts from the start of the subscription, nothing is
carried over.

## A match

```python
from astra_bot import NoHours

def loop(self):
    table = self.find_table()               # waiting is not counted
    with self.play(self.settings["level"]) as game:
        self.play_match(table, game.level)  # the level the plan gives
```

- `self.play(level)` asks the server for a pass and waits for the answer. Hours are counted until the end of the
  `with` block.
- `game.level` may be lower than the player asked for: play on it.
- If the hours run out during a match, finish it. The server will not allow the next one.
- Ask for the pass **before** you sit down at the table: otherwise the bot takes a seat and cannot play.

When there will be no new match, `self.play()` raises `NoHours`. You can ignore it: the bot stops by itself and shows
the reason to the player. If something has to be finished first:

```python
try:
    game = self.play("max")
except NoHours as stop:
    self.log.info(stop.message)   # a text for the player
    self.leave_lobby()
    raise
```

`stop.code`: `no_hours` means the hours are used up, `refused` means the server closed the access (the subscription is
over, for example), `offline` means the server did not answer within a minute.

## What is left

`self.plan.left` and `self.plan.extra_left` are seconds of ordinary hours and of the level above, `None` is unlimited.
`self.plan.week_ends` is when new hours come, `self.plan.until` is the end of the subscription.

## Trying it on your own PC

You do not need a subscription for this, the SDK plays the server:

```
astra-bot run --plan basic              like a player with Basic
astra-bot run --plan basic --left 5     5 minutes are left: see how the bot stops
```

A verified build cannot be started this way: it listens to the Astra server only.
