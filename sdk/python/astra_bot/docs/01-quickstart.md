# Быстрый старт

## 1. Установка

Нужны Python 3.10 или новее и телефон с включённой отладкой по USB (или эмулятор: BlueStacks, LDPlayer, MuMu…).

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install astraqt-sdk          # без интернета: файл .whl из архива разработчика (папка sdk)
astra-bot info                   # версия, найден ли adb
astra-bot devices                # телефон должен быть в состоянии device
```

`adb` SDK ищет сам: рядом с Astra Qt, в Android SDK, в PATH. Не нашёл — укажите `--adb путь\к\adb.exe`.

## 2. Новый бот

```powershell
astra-bot new nick.coin-farm --game com.example.game
```

Получится папка `coin-farm`:

```
coin-farm/
  astra-bot.json   манифест: имя, настройки, режимы, разрешения
  main.py          код бота
  README.md        описание для пользователей
  templates/       картинки кнопок для поиска на экране
```

`id` (`nick.coin-farm`) — уникальное имя бота: `автор.название`, латиница, цифры, `. - _`.
Пакет игры (`com.example.game`) видно в адресе страницы игры в Google Play.

## 3. Шаблон кнопки

```powershell
astra-bot shot -o shots\game.png                                   # снимок экрана
astra-bot crop shots\game.png 840 1630 400 120 -o coin-farm\templates\button.png
```

`X Y W H` — левый верхний угол, ширина и высота кнопки в пикселях снимка. Их удобно смотреть в Paint:
мышь на угол — координаты внизу окна. `crop` подскажет базовый размер снимка: впишите его в `screen`
манифеста, тогда шаблоны подстроятся под телефоны с другим разрешением.

## 4. Код

```python
from astra_bot import Bot, run, vision

class CoinFarm(Bot):
    def loop(self):
        frame = self.device.frame()                       # свежий кадр
        button = vision.find(frame, "templates/button.png")
        if button:
            self.device.tap(button)                       # нажать в центр найденного
            self.status("Нажимаю", done=self.counter("done", 1))
        self.sleep(self.settings["delay"])                # пауза; «Стоп» прерывает её сразу

if __name__ == "__main__":
    run(CoinFarm)
```

## 5. Запуск

```powershell
astra-bot run coin-farm                         # Ctrl+C — остановить
astra-bot run coin-farm --set delay=0.5 -v      # настройка и подробный журнал (print() тоже виден)
```

## 6. В Astra Qt

«Боты» → «Мои боты» → «+ Добавить бота» → выберите папку `coin-farm`. Бот получит плашку «ТЕСТ», форму настроек
из манифеста, журнал и статус. Тестовых ботов на тарифе: Basic 1, Plus 2, Pro 3, Max 5.

## Дальше

- Не трогать телефон, а прогонять бота по записи: [инструменты](04-tools.md).
- Отлаживать вместе с нейросетью через MCP: [инструменты → MCP](04-tools.md#mcp).
- Опубликовать: [публикация](06-publishing.md).
