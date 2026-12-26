# Button Clicker

Пример бота со зрением. Ищет кнопку «Забрать» и крестики всплывающих окон по шаблонам, нажимает их,
ведёт счёт и показывает превью с рамками.

Шаблоны `templates/collect.png` и `templates/close.png` вырежьте из снимка своей игры:

```powershell
astra-bot shot -o shots\game.png
astra-bot crop shots\game.png 700 760 200 80 -o templates\collect.png
astra-bot crop shots\game.png 1500 40 60 60 -o templates\close.png
astra-bot run . --mode watch      # сначала посмотреть, что находит
astra-bot run .                   # потом собирать
```

Без телефона, по записи: `astra-bot record --seconds 30`, затем `astra-bot replay recordings\<папка> .`.
