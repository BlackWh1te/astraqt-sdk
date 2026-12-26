"""Hello Tapper: самый простой бот Astra — нажимает в одну точку."""
from astra_bot import Bot, run


class HelloTapper(Bot):
    def loop(self):
        self.device.tap(self.settings["x"], self.settings["y"])
        taps = self.counter("taps", 1)
        self.status("Нажимаю", taps=taps)
        if self.settings["times"] and taps >= self.settings["times"]:
            return False
        self.sleep(self.settings["every"])

    def on_settings(self, changed):
        self.log.info("Новые настройки: %s", changed)


if __name__ == "__main__":
    run(HelloTapper)
