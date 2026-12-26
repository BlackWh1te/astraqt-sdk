# Astra Qt SDK

English: [README.en.md](README.en.md)

Библиотека на Python для ботов к Android-играм и приложениям. Боты работают внутри [Astra Qt](https://astraqt.tech)
(Windows): программа показывает телефон на ПК, запускает бота, отдаёт ему картинку и касания.

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install astraqt-sdk
astra-bot new nick.my-bot --game com.example.game
astra-bot run my-bot
```

Пакет называется `astraqt-sdk`, в коде пишут `from astra_bot import Bot`, команда — `astra-bot`.
`pip install astra-bot` ставит чужой пакет, к Astra Qt он не относится.
Стоял SDK 1.2.0 из архива — сначала удалите его: `pip uninstall astra-bot`.

| Что | Где |
|---|---|
| Руководство разработчика ботов | [docs/dev/](docs/dev/README.md) |
| Правила: какие боты принимаем | [docs/dev/07-rules.md](docs/dev/07-rules.md) |
| Примеры ботов | [examples/](examples/) |
| Протокол бот ↔ Astra Qt | [docs/PROTOCOL.md](docs/PROTOCOL.md) |
| Мост в свою игру | [docs/GAME_BRIDGE.md](docs/GAME_BRIDGE.md) |
| Что изменилось | [CHANGELOG.md](CHANGELOG.md) |

Тесты: `pip install -e sdk/python[dev]`, затем `cd sdk/python` и `python -X utf8 -m pytest -q`.

Лицензия SDK — [Apache 2.0](LICENSE). Сама программа Astra Qt в этот репозиторий не входит.
