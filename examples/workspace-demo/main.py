"""Spark Arena: пример бота с рабочим местом Astra Qt. Игра вымышленная, картинок и телефона не нужно.

Показывает всё, что нужно сложному боту: очередь и цель (self.series), два независимых пальца (self.device.finger), области
распознавания (self.regions), данные героев (self.collections), профили поведения и кнопку «Прочитать героев с экрана».
"""
import json
import math

from astra_bot import Bot, run

# Координаты в сценарии написаны для 1600×900; бот работает долями экрана, поэтому подходит любой размер.
PLAY = (800 / 1600, 785 / 900)
HERO = (330 / 1600, 610 / 900)
MODE = (1270 / 1600, 610 / 900)
MOVE = (300 / 1600, 640 / 900)
AIM = (1300 / 1600, 640 / 900)
RADIUS = 150
SCREENS = {"menu": (0x2E, 0x1A, 0x14), "search": (0x40, 0x21, 0x2B), "battle": (0x2E, 0x4A, 0x1C), "result": (0x40, 0x33, 0x0E)}
RESULTS = {"win": (0x71, 0xCC, 0x2E), "loss": (0x3C, 0x4C, 0xE7), "draw": (0x0F, 0xC4, 0xF1)}
TROPHIES = {"win": 8, "loss": -4, "draw": 0}


def near(a, b, limit=40):
    return sum(abs(int(x) - int(y)) for x, y in zip(a, b)) < limit


class Calm:
    """Профиль поведения — обычный класс бота. Приложение присылает только его id, код лежит здесь."""
    wide = 0.5

    def point(self, step, reach):
        angle = step * 0.35
        return math.cos(angle) * reach * self.wide, math.sin(angle) * reach * self.wide


class Bold(Calm):
    wide = 1.0


class SparkArena(Bot):
    profiles = {"calm": Calm, "bold": Bold}

    def on_start(self):
        self.heroes = [h["id"] for h in json.loads((self.manifest.folder / "data/heroes.json").read_text("utf-8"))["items"]]
        self.modes = [m.id for m in self.manifest.modes]
        self.rate = self.settings["rate"]          # «нужен перезапуск»: читается один раз
        if self.settings["key"]:
            self.log.info("Ключ для проверки задан: %s", self.settings["key"])   # в журнале вместо него будет •••
        left = self.series.open_match
        if left:
            self.log.info("Прошлый запуск оставил матч %s без результата", left["id"])

    # ------------------------------------------------------------ распознавание
    def look(self):
        """Кадр и название экрана: в этой игре его выдаёт цвет фона."""
        frame = self.device.frame()
        corner = frame.pixel(0.01, 0.5)
        name = next((n for n, color in SCREENS.items() if near(corner, color)), "")
        return frame, name

    @staticmethod
    def code(frame, x, y, w, h, bits):
        value = 0
        for bit in range(bits):
            b, g, r = frame.pixel((x + w * (bit + 0.5) / bits) / 1600, (y + h / 2) / 900)
            value = value * 2 + (b + g + r > 380)
        return value

    def match_id(self, frame):
        code = self.code(frame, 320, 40, 960, 40, 32)
        self.regions([{"label": "матч", "x": 0.2, "y": 0.044, "w": 0.6, "h": 0.045}], ttl_ms=1200)
        return f"spark-{code >> 12:05x}-{code & 0xFFF}"

    def wait_screen(self, *names, timeout=15.0):
        found = []

        def seen():
            found[:] = self.look()
            return found[1] in names

        return tuple(found) if self.wait_until(seen, timeout, 0.05) else (None, "")

    # ------------------------------------------------------------ игра
    def choose(self, target, items, where, area, bits):
        """Листает карточку, пока на экране не окажется нужный номер."""
        if target not in items:
            return
        for _ in range(len(items) + 1):
            frame, _ = self.look()
            now = self.code(frame, *area, bits)
            self.regions([{"label": items[now] if now < len(items) else "?", "x": area[0] / 1600, "y": area[1] / 900, "w": area[2] / 1600, "h": area[3] / 900}])
            if now == items.index(target):
                return
            self.device.tap(*where)
            self.sleep(0.12)

    def fight(self):
        """Два пальца сразу: левый водит стик, правый держит атаку. Выход из with отпускает палец даже при ошибке."""
        style, reach = self.behaviour(), RADIUS * self.settings["range"] / 100
        with self.device.finger(0, MOVE) as left, self.device.finger(1, AIM) as right:
            for step in range(100000):
                dx, dy = style.point(step, reach)
                left.move((MOVE[0] + dx / 1600, MOVE[1] + dy / 900))
                if self.settings["smart"] and self.settings["style"] == "tap" and step % 10 == 9:
                    right.move((AIM[0] + 0.01, AIM[1]))
                if step % 5 == 0:
                    frame, name = self.look()
                    if name != "battle":
                        return frame, name
                self.sleep(1 / self.rate)

    def loop(self):
        job = self.series.next()                    # ждёт на паузе; None — цель достигнута или очередь закончилась
        if job is None:
            self.status("Серия закончена")
            return False
        _, name = self.wait_screen("menu", "result", timeout=10)
        if name == "result":
            self.device.tap(*PLAY)
            self.wait_screen("menu")
        self.status(f"Готовлюсь к матчу {job.number}")
        self.choose(job.hero, self.heroes, HERO, (150, 430, 360, 60), 6)
        self.choose(job.mode, self.modes, MODE, (1150, 430, 240, 60), 4)
        self.device.tap(*PLAY)
        self.status("Ищу матч")
        self.wait_screen("search", "battle", timeout=5)
        frame, name = self.wait_screen("battle", "menu")
        if name != "battle":
            self.log.info("Поиск отменён: матч не начался")
            return
        match_id = self.match_id(frame)
        self.sleep(0.05)
        with self.series.match(job, id=match_id) as match:
            self.status(f"Матч {job.number}")
            frame, name = self.fight()
            if name != "result":
                match.cancel("device_lost", "игра вернулась в меню")
                return
            color = frame.pixel(0.5, 0.38)
            result = next((n for n, c in RESULTS.items() if near(color, c)), "unknown")
            self.regions([{"label": result, "x": 0.3125, "y": 0.267, "w": 0.375, "h": 0.244, "score": 1.0}])
            match.result(result, trophies=TROPHIES.get(result))
        for _ in range(self.settings["repeats"]):   # тот же экран распознан ещё раз: приложение ничего не засчитает
            self.series.report(match_id, result, trophies=TROPHIES.get(result))
        self.status("Матч записан", games=self.counter("games", 1))
        self.device.tap(*PLAY)
        self.sleep(self.settings["pause"])

    # ------------------------------------------------------------ приложение
    def on_action(self, action):
        if action.id == "scan_heroes":
            # Здесь настоящий бот открыл бы экран героев. Первым шести даём значения, остальные остаются прочерком.
            values = {hero: {"level": 5 + i, "trophies": 480 - 37 * i} for i, hero in enumerate(self.heroes[:6])}
            self.collections["heroes"].update(values, source="screen")
            return f"Прочитано героев: {len(values)}"

    def on_series(self, state):
        self.log.debug("Серия: %s", state)

    def on_clip(self, clip):
        self.log.debug("Запись: %s", clip)

    def on_stop(self, reason):
        self.log.info("Закончил: %s", reason)


if __name__ == "__main__":
    run(SparkArena)
