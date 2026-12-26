"""Button Clicker: пример бота со зрением.

Показывает: шаблоны (vision.find / find_any), режимы, настройки на лету, счётчики, события, превью с разметкой,
проверку «открыта ли игра» и аккуратную остановку.
"""
import cv2

from astra_bot import Bot, run, vision

COLLECT = ["templates/collect.png"]                 # кнопка «Забрать» (можно несколько вариантов)
CLOSE = ["templates/close.png"]                     # крестик всплывающего окна
PAUSES = {"slow": 1.5, "normal": 0.7, "fast": 0.3}


class ButtonClicker(Bot):
    def on_start(self):
        self.watch_only = self.mode == "watch"
        self.log.info("Режим: %s", "наблюдение" if self.watch_only else "сбор")

    def loop(self):
        frame = self.device.frame()
        threshold = self.settings["threshold"]
        collect = vision.find_any(frame, COLLECT, threshold)
        close = vision.find_any(frame, CLOSE, threshold) if self.settings["close_popups"] else None

        self.show(frame, collect, close)
        if self.watch_only:
            self.status("Смотрю", idle=self.counter("idle", 0 if (collect or close) else 1))
        elif close is not None:
            self.device.tap(close)
            self.status("Закрыл окно", closed=self.counter("closed", 1))
        elif collect is not None:
            self.device.tap(collect)
            n = self.counter("collected", 1)
            self.status("Забрал", collected=n)
            if n % 10 == 0:
                self.event("milestone", f"Забрано {n}")
        else:
            self.status("Жду", idle=self.counter("idle", 1))

        self.sleep(PAUSES[self.settings["speed"]])

    def show(self, frame, *hits):
        """Превью для карточки бота в Astra Qt: рамки вокруг найденного."""
        image = frame.image.copy()
        for hit in hits:
            if hit is not None:
                cv2.rectangle(image, (hit.x, hit.y), (hit.x + hit.w, hit.y + hit.h), (0, 220, 120), 3)
                cv2.putText(image, f"{hit.name} {hit.score:.2f}", (hit.x, max(20, hit.y - 8)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 220, 120), 2)
        self.preview(image)

    def on_settings(self, changed):
        self.log.info("Настройки изменены: %s", changed)

    def on_pause(self):
        self.log.info("Пользователь взял телефон — жду")


if __name__ == "__main__":
    run(ButtonClicker)
