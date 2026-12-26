# Bots for Astra Qt — developer guide

Русский: [русская версия](../../dev/README.md)

Astra Qt is an app for playing phone games on a PC, and it is also a **toolkit for bot developers**.
Everything the app can do (fast screen stream, taps, key profiles, recording, your own panels)
is open to your bot through the engine. You only write the logic: what to look for on the screen and what to tap.

## Where to start

1. [Quick start](01-quickstart.md) — your first bot in 10 minutes.
2. [The astra-bot.json manifest](02-manifest.md) — name, settings, modes, permissions.
3. [Bot API](03-api.md) — `self.device`, `vision`, `self.app`, status, events, stopping.
4. [Tools](04-tools.md) — screenshots, templates, recordings, running without a phone, MCP for AI models.
5. [Test and verified bots](05-test-and-verified.md) — licences, plan limits.
6. [Publishing](06-publishing.md) — how to get into the catalogue and earn money.
7. [Rules](07-rules.md) — what is allowed and what is not.
8. [Tool errors](08-errors.md) — MCP error codes: what they mean and what to do.
9. [Bot panels](09-ui.md) — your own window with toggles and a log inside Astra Qt, plus debug shapes.
10. [The player's subscription](10-plan-and-hours.md) — plan, hours and levels: what to give on Basic, Plus, Pro and Max.
11. [The workspace](11-workspace.md) — heroes, the queue, goals, history, two fingers, the demo screen, a neural network in a `.venv`.
12. [Moving to SDK 1.3.0](12-migration-1.3.md) — from the old SDK and from your own controller.
13. [One bot for every screen](13-any-screen.md) — `self.screen`: the coordinates of your phone on any player's screen.

If you make your own game, there is [Astra Game Bridge](../GAME_BRIDGE.md): the bot gets the state of the world
straight from the game. The protocol for bots written in other languages is [PROTOCOL.md](../PROTOCOL.md) and
[WORKSPACE.md](../WORKSPACE.md).

## How it works

```
 Your bot (Python + SDK)  ⇄  Astra Qt (or astra-bot run)  ⇄  phone / emulator
        logic                frames, taps, licence,           game
                             settings, log, status
```

A bot is a separate process. Astra Qt starts it, gives it screen frames and performs the taps, shows the
settings form, the log and the status, and stops the bot when the button is pressed. The bot never sees your
passwords or your Astra tokens.

## Current state

| Part | Ready |
|---|---|
| SDK `astra_bot`, CLI `astra-bot`, running through ADB, recordings, MCP | yes |
| The "Bots" page in Astra Qt (test and verified bots) | yes, Astra Qt 1.3.0 and newer; bot panels — 1.3.1 and newer; the workspace — 1.5.0 |
| The catalogue inside Astra Qt | yes, Astra Qt 1.4.2 and newer |
| [Applications on the website](https://astraqt.tech/en/developers/submit) | yes |

You can also develop and check a bot without Astra Qt, with `astra-bot run`: it behaves exactly like
Astra Qt (same protocol, same test licence, same checks on taps).
