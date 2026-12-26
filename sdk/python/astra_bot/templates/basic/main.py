"""__BOT_NAME__ — бот для Astra Qt.

Запуск без Astra Qt (телефон по USB или эмулятор):   astra-bot run .
Документация: https://github.com/BlackWh1te/astraqt-sdk/tree/main/docs/dev
"""
from pathlib import Path

from astra_bot import Bot, run, vision

BUTTON = "templates/button.png"   # вырежьте: astra-bot shot → astra-bot crop <снимок> X Y W H -o templates/button.png


class MyBot(Bot):
    def on_start(self):
        # Настройки из astra-bot.json: Astra Qt рисует по ним форму, сюда приходят уже проверенные значения.
        self.log.info("Старт: режим %s, нажать %s раз", self.mode, self.settings["rounds"])
        if not (Path(__file__).parent / BUTTON).exists():
            self.log.warning("Нет шаблона %s — бот будет нажимать в центр экрана. Как сделать шаблон: README.md",
                             BUTTON)
        self.status("Работаю", done=0, misses=0)

    def loop(self):
        frame = self.device.frame()                      # свежий кадр экрана (BGR, numpy внутри frame.image)

        if (Path(__file__).parent / BUTTON).exists():
            button = vision.find(frame, BUTTON, threshold=0.85)
            if button is None:
                self.status("Ищу кнопку", misses=self.counter("misses", 1))
                self.sleep(0.5)
                return
            self.device.tap(button)                      # нажать в центр найденной кнопки
        else:
            self.device.tap(0.5, 0.5)                    # доли экрана: середина

        done = self.counter("done", 1)
        self.status("Нажимаю", done=done)
        if done >= self.settings["rounds"] and self.settings["stop_when_done"]:
            self.event("finished", f"Нажал {done} раз")
            return False                                 # закончить запуск
        self.sleep(self.settings["delay"])               # sleep, а не time.sleep: так работает кнопка «Стоп»

    def on_stop(self, reason):
        self.log.info("Стоп: %s", reason)


if __name__ == "__main__":
    run(MyBot)
