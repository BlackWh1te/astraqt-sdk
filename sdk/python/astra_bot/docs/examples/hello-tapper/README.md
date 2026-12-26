# Hello Tapper

Самый простой бот Astra: нажимает в одну точку экрана с заданной паузой и считает нажатия.
С него удобно начать: весь код — один метод `loop()`.

Настройки:

| Настройка | Что |
|---|---|
| `x`, `y` | точка нажатия в долях экрана: 0.5 / 0.5 — центр |
| `every` | пауза между нажатиями, секунды |
| `times` | сколько раз нажать; 0 — пока не остановите |

```powershell
astra-bot run .                                   # 5 нажатий в центр, раз в 2 с
astra-bot run . --set x=0.9 --set y=0.1 --set times=0 -v
```

---

The simplest Astra bot: taps one point of the screen every few seconds and counts the taps.
Settings: `x`, `y` (point as a share of the screen, 0.5/0.5 = centre), `every` (pause, seconds),
`times` (how many taps, 0 = until stopped).
