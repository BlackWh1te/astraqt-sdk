# Astra Game Bridge — a bot for your own game

If you are making **your own** game (an MMORPG, for example) and you want tester bots, load runs or smart NPCs,
there is no need to guess the state from a picture. Add a small bridge to your build: the game hands the world
state to the bot itself and takes test commands.

```
bot (PC) ── self.bridge.connect("tcp:7400") ── adb forward ── the game on the phone: 127.0.0.1:7400
```

- Root is not needed, it works on any phone and emulator.
- The data is exact: coordinates, HP, mobs, quests — no OCR and no templates.
- You can only connect to a game the developer has built the bridge into.

## The bridge protocol

TCP on `127.0.0.1` of the phone (or an abstract socket `localabstract:<name>`), one JSON per line.

The bot's request → the game's answer:

```json
{"id": 1, "method": "state", "params": {}}
{"id": 1, "result": {"scene": "town", "player": {"x": 12.5, "y": 0, "z": -3.1, "hp": 87, "level": 14}}}
```

An error: `{"id": 1, "error": {"code": "unknown_method", "message": "..."}}`.
The game may send an event at any time: `{"event": "mob_died", "data": {"id": 42}}`.

Recommended methods (it is all up to you):

| Method | Answer |
|---|---|
| `hello` | `{"game": "...", "version": "...", "bridge": 1}` |
| `state` | the scene, the player, the resources |
| `entities` | `[{"id", "type", "x", "y", "z", "hp", "hostile"}]` |
| `command` | test commands: `{"name": "spawn", "args": {"type": "wolf", "count": 5}}`, `teleport`, `timescale`, `give_item` |

**Debug builds only.** The bridge must not reach the release for players: turn it on with a build flag, listen
only on `127.0.0.1`, and check a token in `hello` if you want to.

## The bot

```json
"permissions": ["bridge"]
```

```python
from astra_bot import Bot, run

class QaBot(Bot):
    def on_start(self):
        self.game = self.bridge.connect("tcp:7400")
        self.log.info("Game: %s", self.game.request("hello"))
        self.game.request("command", {"name": "spawn", "args": {"type": "wolf", "count": 3}})

    def loop(self):
        mobs = [e for e in self.game.request("entities") if e["hostile"]]
        self.status("Fighting", mobs=len(mobs))
        if not mobs:
            return False
        self.sleep(0.5)

    def on_stop(self, reason):
        self.game.close()

if __name__ == "__main__":
    run(QaBot)
```

You can still tap through `self.device` — the bot plays like a human, and the bridge tells it what is going on.

## Unity (C#), a minimal bridge

```csharp
#if DEVELOPMENT_BUILD || UNITY_EDITOR
using System.IO; using System.Net; using System.Net.Sockets; using System.Threading; using UnityEngine;

public class AstraBridge : MonoBehaviour {
    TcpListener listener;
    void Start() {
        listener = new TcpListener(IPAddress.Loopback, 7400);
        listener.Start();
        new Thread(() => { while (true) Serve(listener.AcceptTcpClient()); }) { IsBackground = true }.Start();
    }
    void Serve(TcpClient client) {
        using var s = client.GetStream(); using var r = new StreamReader(s); using var w = new StreamWriter(s) { AutoFlush = true };
        string line;
        while ((line = r.ReadLine()) != null) {
            var req = JsonUtility.FromJson<Req>(line);
            // Answer from the game's main thread (through a queue); kept short here.
            w.WriteLine("{\"id\":" + req.id + ",\"result\":" + Handle(req.method, line) + "}");
        }
    }
    string Handle(string method, string raw) => method == "hello"
        ? "{\"game\":\"MyGame\",\"version\":\"" + Application.version + "\",\"bridge\":1}" : "{}";
    [System.Serializable] class Req { public int id; public string method; }
}
#endif
```

## Godot (GDScript), a minimal bridge

```gdscript
extends Node
var server := TCPServer.new()
var peers := []

func _ready():
    if OS.is_debug_build():
        server.listen(7400, "127.0.0.1")

func _process(_delta):
    while server.is_connection_available():
        peers.append(server.take_connection())
    for p in peers:
        if p.get_available_bytes() > 0:
            for line in p.get_utf8_string(p.get_available_bytes()).split("\n", false):
                var req = JSON.parse_string(line)
                var result = {"game": "MyGame", "bridge": 1} if req.method == "hello" else {}
                p.put_data((JSON.stringify({"id": req.id, "result": result}) + "\n").to_utf8_buffer())
```
