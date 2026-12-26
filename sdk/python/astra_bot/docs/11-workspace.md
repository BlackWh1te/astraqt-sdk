# Рабочее место: герои, очередь, история, записи

Нужны **Astra Qt 1.5.0** и **SDK 1.3.0**. Описываете бота данными в `astra-bot.json`, и пользователь управляет им внутри
Astra Qt: своего окна, веб-страницы и сервера у бота нет. Точные правила протокола — [WORKSPACE.md](../WORKSPACE.md), готовый
пример — `examples/workspace-demo`.

## Что получает пользователь

| Вкладка | Откуда берётся |
|---|---|
| Обзор | есть у всех: прогресс, кадры, задержка, предпросмотр с вашими областями, поля `status_fields` |
| Герои (или ваше название) | `workspace.collections` + `self.collections[...].update()` |
| Очередь | `workspace.series` + `self.series` |
| Настройки | `settings`, есть у всех |
| Изображения | `icon`, `cover`, картинки героев и режимов; пользователь может заменить любую |
| История | сессии есть у всех, матчи — от `self.series` |
| Журнал, Записи | есть у всех, код не нужен |

## Самый короткий бот с очередью

```python
from astra_bot import Bot, run

class Arena(Bot):
    def loop(self):
        job = self.series.next()              # ждёт на паузе; None — цель достигнута или очередь кончилась
        if job is None:
            return False
        self.open_hero(job.hero)              # ваш код: выбрать job.hero, режим job.mode
        self.find_match()                     # поиск; отменился — просто return, матч ещё не начат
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
  "collections": [ { "id": "heroes", "title": "Герои", "singular": "герой", "source": "data/heroes.json",
    "fields": [ { "key": "level", "label": "Уровень", "type": "int", "role": "level" },
                { "key": "trophies", "label": "Трофеи", "type": "int", "role": "trophies" } ] } ],
  "series": { "collection": "heroes", "goals": ["matches", "wins", "trophies", "time"] }
}
```

## Матчи считает приложение

- `self.series.next()` — «кем играть дальше». Проверяет цель, очередь, паузу после матча и сверку.
- `with self.series.match(job, id=...)` — начало и конец одного матча. `id` должен быть своим у каждого матча: номер боя из
  игры или `запуск-номер`. Без `id` SDK придумает его сам, но тогда после падения бота продолжить этот же матч нельзя.
- `match.result("win" | "loss" | "draw" | "unknown", trophies=8)`. Экран результата виден много кадров: присылайте сколько угодно
  раз, засчитается один. Не распознали — честно `"unknown"`: серия остановится, пользователь укажет исход сам.
- `match.result(...)` и `report(...)` возвращают ответ приложения: `counted`, `duplicate`, `conflict` (исход уже записан другим),
  `goal_reached`, `hold`, `progress`.
- `match.cancel("device_lost")` — матч сорвался, в счёт не идёт. Если выйти из `with` по ошибке или по «Стоп», SDK отменит сам.
- Выйти из `with` без результата и без отмены — то же, что `"unknown"`.
- `self.series.report(id, result)` — прислать результат позже, например матча, который прервался в прошлом запуске
  (`self.series.open_match`).

## Герои

```python
self.collections["heroes"].update({"ember": {"level": 9, "trophies": 512}}, source="screen")
```

Присылайте только то, что прочитали. Поле, о котором ничего не известно, приложение показывает прочерком, а не нулём. Число матчей
и долю побед считает приложение по истории.

## Профили поведения

```python
class Arena(Bot):
    profiles = {"calm": CalmStyle, "bold": BoldStyle}   # обычные классы бота
    def play_step(self, job):
        self.behaviour().step(self)                     # объект профиля, выбранного для этого матча
```

Объект создаётся один раз на запуск: `CalmStyle()` или `CalmStyle(bot)`, если конструктору нужен бот. В манифесте
`workspace.profiles` те же `id`. Приложение передаёт только `id`: загрузить или выполнить чужой код через него нельзя.

## Области распознавания и действия

```python
self.regions([{"label": "мяч", "x": .41, "y": .30, "w": .05, "h": .08, "score": .93}])   # видно в «Обзоре»

def on_action(self, action):                 # кнопка из workspace.actions
    if action.id == "scan_heroes":
        return f"Прочитано героев: {self.scan()}"   # текст увидит пользователь
```

Рамки гаснут сами через 1,5 с (`ttl_ms`). `regions()` вернёт `False`, если этот кадр рамок пропущен: их слишком много в секунду.

## Два пальца сразу

```python
with self.device.finger(0, (0.2, 0.75)) as move, self.device.finger(1, (0.85, 0.75)) as aim:
    move.move((0.25, 0.70))
    aim.move((0.80, 0.60))
```

Выход из `with` отпускает палец даже при ошибке, а при паузе, «Стоп» и потере устройства это делает само приложение. Пауза в середине:
SDK подождёт и на следующем `move` поставит палец снова. Нужны телефон или эмулятор, открытые в Astra Qt, либо демо-экран; через
голый ADB работает только один палец. Движения — до 120 в секунду на всех.

Если игру закрыло другое приложение (звонок, уведомление), SDK подождёт её возвращения, ничего не нажимая.

Кадры и пальцы могут жить в разных потоках: долгий кадр не задерживает касания.

## Кадры чаще четырёх в секунду

`"screen": { "max_fps": 15 }` в манифесте, до 30. Просите столько, сколько успеваете обработать. Настоящая частота и задержка видны
в «Обзоре». На неподвижном экране телефон новых кадров не шлёт: последний кадр придёт через 150–500 мс.

## Без телефона: демо-экран

Выберите устройство «Демо-экран» или запустите `astra-bot run . --demo --goal matches:10`. Со своим сценарием
(`workspace.demo`) это простая игра: экраны, кнопки, стики, исходы матчей. Проверьте на ней всё, что трудно поймать вживую:
`"results": ["win", "unknown", "lost", "cancel"]`, кнопки «Свернуть игру» и «Отключить», размеры 1600×900, 1600×896, 1920×1080.

## Нейросеть в своей .venv

Astra Qt запускает бота из `.venv` в его папке, если она есть. Встроенный Python (3.12, numpy, OpenCV, SDK) тогда не участвует.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install astraqt-sdk onnxruntime-directml
```

| Python | onnxruntime-directml |
|---|---|
| 3.11, 3.12, 3.13, 3.14 | 1.24.4 |
| 3.10 | 1.23.0 |

- Ставьте **только один** пакет: `onnxruntime-directml` и `onnxruntime` вместе перезаписывают друг друга. CPU есть в обоих.
- `import onnxruntime` раньше `numpy`, `cv2` и `astra_bot`: библиотека ищет свою `DirectML.dll` рядом с собой.
- DirectML требует `enable_mem_pattern = False` и последовательный режим.
- Запасной путь — тот же код с другим провайдером:

```python
import onnxruntime as ort

def session(path):
    options = ort.SessionOptions()
    options.enable_mem_pattern = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    for providers in (["DmlExecutionProvider", "CPUExecutionProvider"], ["CPUExecutionProvider"]):
        try:
            return ort.InferenceSession(path, options, providers=providers)
        except Exception:                      # нет видеокарты с DirectX 12, занята память
            continue
    raise RuntimeError("модель не загрузилась ни на видеокарте, ни на процессоре")
```

Модель грузите в `on_start`: на `ready` у бота 20 секунд, поэтому не на уровне модуля. Для каталога `.venv` не подходит:
проверенные боты работают на встроенном Python, договоритесь с нами о библиотеках заранее.

## Где лежат данные

- `self.data_dir` — папка бота, пишите в неё что угодно.
- История, очередь, замены картинок, журнал и список записей принадлежат приложению и лежат отдельно, бот их не видит. Обновление бота их
  не трогает. Ничего из этого никуда не отправляется.
- Значения `secret` хранятся зашифрованными, в журнале вместо них `•••`.
