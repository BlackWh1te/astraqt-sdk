# 快速开始

## 1. 安装

你需要 Python 3.10 或更新版本，以及一部打开了 USB 调试的手机（或者一个模拟器：BlueStacks、LDPlayer、MuMu……）。

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install astraqt-sdk          # 离线：开发者套件里的 .whl 文件（sdk 文件夹）
astra-bot info                   # 版本，以及有没有找到 adb
astra-bot devices                # 你的手机必须处于 device 状态
```

SDK 会自己找 `adb`：在 Astra Qt 旁边、在 Android SDK 里、在 PATH 里。如果没找到，
用 `--adb path\to\adb.exe` 指给它。

## 2. 新建机器人

```powershell
astra-bot new nick.coin-farm --game com.example.game
```

你会得到一个 `coin-farm` 文件夹：

```
coin-farm/
  astra-bot.json   清单文件：名称、设置、模式、权限
  main.py          机器人代码
  README.md        给用户看的说明
  templates/       要在画面上查找的按钮图片
```

`id`（`nick.coin-farm`）是机器人的唯一名字：`author.name`，拉丁字母、数字、`. - _`。
游戏包名（`com.example.game`）可以在 Google Play 上游戏页面的网址里看到。

## 3. 按钮模板

```powershell
astra-bot shot -o shots\game.png                                   # 截图
astra-bot crop shots\game.png 840 1630 400 120 -o coin-farm\templates\button.png
```

`X Y W H` 是按钮在截图像素里的左上角、宽度和高度。
用画图程序读这些数很方便：把鼠标放到角上，坐标就显示在窗口下方。
`crop` 会告诉你截图的基准尺寸：把它写进清单文件的 `screen` 里，模板
就会自己适配分辨率不同的手机。

## 4. 代码

```python
from astra_bot import Bot, run, vision

class CoinFarm(Bot):
    def loop(self):
        frame = self.device.frame()                       # 一帧新画面
        button = vision.find(frame, "templates/button.png")
        if button:
            self.device.tap(button)                       # 点击找到的东西的中心
            self.status("点击中", done=self.counter("done", 1))
        self.sleep(self.settings["delay"])                # 暂停；"Stop"（停止）会立刻打断它

if __name__ == "__main__":
    run(CoinFarm)
```

## 5. 运行

```powershell
astra-bot run coin-farm                         # Ctrl+C 停止
astra-bot run coin-farm --set delay=0.5 -v      # 一个设置项和详细日志（print() 也会显示）
```

## 6. 在 Astra Qt 里

"Bots"（机器人）→ "My bots"（我的机器人）→ "+ Add bot"（添加机器人）→ 选择 `coin-farm` 文件夹。机器人会带上 "TEST" 标记、来自
清单文件的设置表单、日志和状态。每个套餐的测试机器人数量：Basic 1 个，Plus 2 个，Pro 3 个，Max 5 个。

## 下一步

- 让手机歇着，让机器人跑录制好的画面：[工具](04-tools.md)。
- 通过 MCP 和 AI 模型一起调试：[工具 → MCP](04-tools.md#mcp)。
- 发布它：[发布](06-publishing.md)。
