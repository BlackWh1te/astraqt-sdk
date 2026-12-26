# Astra Qt 的机器人 — 开发者指南

English: [English version](../../en/dev/README.md)

Astra Qt 是一个在 PC 上玩手机游戏的程序，同时也是**面向机器人开发者的工具箱**。
程序能做的一切（高速画面流、点击、按键方案、录制、你自己的面板）都通过引擎开放给你的机器人。
你只写逻辑：在画面上找什么、点哪里。

## 从哪里开始

1. [快速开始](01-quickstart.md) — 10 分钟写出你的第一个机器人。
2. [astra-bot.json 清单文件](02-manifest.md) — 名称、设置、模式、权限。
3. [机器人 API](03-api.md) — `self.device`、`vision`、`self.app`、状态、事件、停止。
4. [工具](04-tools.md) — 截图、模板、录制、不接手机运行、给 AI 模型用的 MCP。
5. [测试机器人与认证机器人](05-test-and-verified.md) — 许可证、套餐限制。
6. [发布](06-publishing.md) — 怎样进入目录并赚到钱。
7. [规则](07-rules.md) — 什么可以做，什么不可以。
8. [工具错误](08-errors.md) — MCP 错误代码：它们的含义和处理办法。
9. [机器人面板](09-ui.md) — 在 Astra Qt 里属于你自己的窗口，带开关和日志，还有调试图形。
10. [玩家的订阅](10-plan-and-hours.md) — 套餐、时长和等级：在 Basic、Plus、Pro 和 Max 上分别给什么。
11. [工作区](11-workspace.md) — 英雄、队列、目标、历史、两根手指、演示画面、放在 `.venv` 里的神经网络。
12. [迁移到 SDK 1.3.0](12-migration-1.3.md) — 从旧的 SDK 和你自己的控制器迁移过来。
13. [一个机器人适配所有屏幕](13-any-screen.md) — `self.screen`：在任何玩家的屏幕上都用你手机的坐标。

如果你自己做游戏，还有 [Astra Game Bridge](../../en/GAME_BRIDGE.md)：机器人直接从游戏里拿到世界的状态。
用其他语言写的机器人的协议是 [PROTOCOL.md](../../en/PROTOCOL.md) 和
[WORKSPACE.md](../../en/WORKSPACE.md)。

## 工作原理

```
 你的机器人 (Python + SDK)  ⇄  Astra Qt (或 astra-bot run)  ⇄  手机 / 模拟器
        逻辑                 帧、点击、许可证、                 游戏
                             设置、日志、状态
```

机器人是一个单独的进程。Astra Qt 启动它，给它画面帧并执行点击，显示设置表单、日志和状态，
在按钮被按下时停止机器人。机器人永远看不到你的密码和 Astra 令牌。

## 当前状态

| 部分 | 是否就绪 |
|---|---|
| SDK `astra_bot`、CLI `astra-bot`、通过 ADB 运行、录制、MCP | 是 |
| Astra Qt 里的 "Bots"（机器人）页面（测试机器人和认证机器人） | 是，Astra Qt 1.3.0 及更新版本；机器人面板 — 1.3.1 及更新版本；工作区 — 1.5.0 |
| Astra Qt 里的目录 | 是，Astra Qt 1.4.2 及更新版本 |
| [网站上的申请](https://astraqt.tech/en/developers/submit) | 是 |

不用 Astra Qt 也可以开发和检查机器人，用 `astra-bot run`：它的行为和 Astra Qt 完全一样
（同样的协议、同样的测试许可证、同样的点击检查）。
