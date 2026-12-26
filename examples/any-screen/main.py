"""Один бот на экранах разных телефонов: docs/dev/13-any-screen.md.

Без телефона:   astra-bot screens screens .
"""
from astra_bot import Bot, run


class AnyScreen(Bot):
    def loop(self):
        table = self.screen.find("templates/table.png")          # масштаб и место шаблона SDK знает сам
        if table is None:
            self.status("Жду стол")
            self.sleep(1)
            return
        self.screen.tap(table)
        self.screen.tap(605, 1455, anchor="bottom right")        # «Играть»: пиксели своего снимка 720x1560
        self.status("Играю", taps=self.counter("taps", 2))
        self.sleep(1)


if __name__ == "__main__":
    run(AnyScreen)
