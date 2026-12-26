# Панель-пример

Бот со своей **панелью разработчика** в окне Astra Qt: переключатель, ползунок, кнопка, строка состояния
и журнал на 6 строк. Телефон он не трогает — только считает шаги и рисует отладочную рамку поверх картинки.
С него удобно смотреть, как устроены `self.ui` и `self.app.hud` ([руководство](../../docs/dev/09-ui.md)).

| Элемент панели | Что делает |
|---|---|
| «Работать» | пока включён, бот считает шаги и пишет их в журнал панели |
| «Пауза, с» | задержка между шагами, 0.2–5 с (меняется на ходу) |
| «Сбросить счётчик» | нажатие приходит в `on_ui` и обнуляет счёт |
| строка состояния и журнал | бот обновляет их через `panel.set` и `panel.append` |

В манифесте одно разрешение — `app.ui`: свои панели и отладочные фигуры в окне Astra Qt.

```powershell
astra-bot run .                    # панель живёт в dev-хосте: её видно в журнале
astra-bot replay recordings\<папка> .    # то же самое без телефона
```

Панели рисует Astra Qt. На хосте без панелей (старая версия или `astra-bot run`) `panel.show()` вернёт
`False`, бот напишет одно предупреждение и продолжит работать — код менять не нужно.

---

A bot with its own **developer panel** in the Astra Qt window: a toggle, a slider, a button, a state line and
a six-line log. It never taps the phone: it only counts steps and draws a debug box over the picture.
The manifest asks for one permission, `app.ui`. On a host without panels `panel.show()` returns `False`,
the bot logs one warning and keeps running. See `docs/en/dev/09-ui.md`.
