# Astra Game Bridge — бот для своей игры

Если вы делаете **свою** игру (например, MMORPG) и хотите ботов-тестеров, нагрузочные прогоны или умных NPC,
не нужно угадывать состояние по картинке. Добавьте в свою сборку маленький мост: игра сама отдаёт боту
состояние мира и принимает тестовые команды.

```
бот (ПК) ── self.bridge.connect("tcp:7400") ── adb forward ── игра на телефоне: 127.0.0.1:7400
```

- Root не нужен, работает на любом телефоне и эмуляторе.
- Данные точные: координаты, HP, мобы, квесты — без OCR и шаблонов.
- Подключиться можно только к игре, в которую разработчик сам встроил мост.

## Протокол моста

TCP на `127.0.0.1` телефона (или abstract-сокет `localabstract:<имя>`), JSON по строке.

Запрос бота → ответ игры:

```json
{"id": 1, "method": "state", "params": {}}
{"id": 1, "result": {"scene": "town", "player": {"x": 12.5, "y": 0, "z": -3.1, "hp": 87, "level": 14}}}
```

Ошибка: `{"id": 1, "error": {"code": "unknown_method", "message": "..."}}`.
Игра может в любой момент прислать событие: `{"event": "mob_died", "data": {"id": 42}}`.

Рекомендуемые методы (всё на ваше усмотрение):

| Метод | Ответ |
|---|---|
| `hello` | `{"game": "...", "version": "...", "bridge": 1}` |
| `state` | сцена, игрок, ресурсы |
| `entities` | `[{"id", "type", "x", "y", "z", "hp", "hostile"}]` |
| `command` | тестовые команды: `{"name": "spawn", "args": {"type": "wolf", "count": 5}}`, `teleport`, `timescale`, `give_item` |

**Только в отладочных сборках.** Мост не должен попадать в релиз для игроков: включайте его флагом сборки,
слушайте только `127.0.0.1`, при желании проверяйте токен в `hello`.

## Бот

```json
"permissions": ["bridge"]
```

```python
from astra_bot import Bot, run

class QaBot(Bot):
    def on_start(self):
        self.game = self.bridge.connect("tcp:7400")
        self.log.info("Игра: %s", self.game.request("hello"))
        self.game.request("command", {"name": "spawn", "args": {"type": "wolf", "count": 3}})

    def loop(self):
        mobs = [e for e in self.game.request("entities") if e["hostile"]]
        self.status("Бой", mobs=len(mobs))
        if not mobs:
            return False
        self.sleep(0.5)

    def on_stop(self, reason):
        self.game.close()

if __name__ == "__main__":
    run(QaBot)
```

Нажимать по-прежнему можно через `self.device` — бот играет как человек, а мост говорит, что происходит.

## Unity (C#), минимальный мост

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
            // Отвечайте из главного потока игры (через очередь), здесь — для краткости.
            w.WriteLine("{\"id\":" + req.id + ",\"result\":" + Handle(req.method, line) + "}");
        }
    }
    string Handle(string method, string raw) => method == "hello"
        ? "{\"game\":\"MyGame\",\"version\":\"" + Application.version + "\",\"bridge\":1}" : "{}";
    [System.Serializable] class Req { public int id; public string method; }
}
#endif
```

## Godot (GDScript), минимальный мост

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
