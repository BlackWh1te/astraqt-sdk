"""Бот играет клавишами и мышью, а не координатами: где какая кнопка, написано в layout.json.

Раскладка — обычный профиль управления Astra Qt: откройте игру, расставьте кнопки в редакторе (Ctrl+Shift+K) и
положите файл профиля рядом с ботом. Автоприцел и антиотдача в соревновательных играх запрещены (07-rules.md).
"""
from astra_bot import Bot, run

SCREENS = {"menu": (0x3A, 0x1C, 0x10), "field": (0x2E, 0x4A, 0x1C), "done": (0x40, 0x33, 0x0E)}  # цвет фона: B, G, R


class KeysDemo(Bot):
    def on_start(self):
        self.log.info("Раскладка: %s", ", ".join(f"{key.replace('Key_', '')} — {title}" for key, title in self.keys.names.items()))
        self.rounds = 0

    def screen(self):
        corner = self.device.frame().pixel(0.01, 0.5)
        return next((name for name, color in SCREENS.items() if all(abs(int(a) - b) < 12 for a, b in zip(corner, color))), "")

    def loop(self):
        screen = self.screen()
        if screen == "menu":
            if self.rounds >= self.settings["rounds"]:
                return False
            self.keys.press("Enter")
            self.sleep(0.4)
        elif screen == "field":
            turn = self.settings["turn"]
            with self.keys.held("W"):               # бежим вперёд всё время, пока идёт блок
                while self.screen() == "field":
                    self.mouse.move(turn, 0)        # и одновременно водим камерой
                    self.mouse.move(-turn, 0)
            self.rounds += 1
            self.status("Круг пройден", rounds=self.rounds)
        self.sleep(0.2)


if __name__ == "__main__":
    run(KeysDemo)
