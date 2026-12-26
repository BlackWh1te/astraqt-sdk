"""Панель-пример: бот рисует свою панель в окне Astra Qt и слушает её.

Безопасный демонстрационный бот: он ничего не нажимает на телефоне, только считает шаги,
пишет их в журнал панели и рисует отладочную рамку поверх картинки (`self.app.hud`).
"""
from astra_bot import Bot, run

#: отладочные фигуры: рамка посередине экрана и подпись над ней (доли кадра, цвет #RRGGBB)
SHAPES = [
    {"kind": "box", "x": 0.35, "y": 0.40, "w": 0.30, "h": 0.20, "color": "#2ECC71"},
    {"kind": "text", "x": 0.35, "y": 0.36, "text": "Панель-пример", "color": "#2ECC71"},
]


class PanelDemo(Bot):
    def on_start(self):
        self.steps = 0
        self.panel = (self.ui.panel("main", "Панель-пример", x=0.02, y=0.05, width=280)
                      .text("state", "Жду")
                      .toggle("work", "Работать", True)
                      .slider("pause", "Пауза, с", 1.0, min=0.2, max=5.0, step=0.1)
                      .button("reset", "Сбросить счётчик")
                      .separator()
                      .log("log", 6))
        if not self.panel.show():
            self.log.info("Этот хост не показывает панели — бот работает дальше без неё.")

    def loop(self):
        if self.panel["work"]:
            self.steps += 1
            self.panel.append("log", f"шаг {self.steps}")
            self.panel.set("state", f"Работаю, шагов: {self.steps}")
            self.status("Работаю", steps=self.steps)
        else:
            self.panel.set("state", "Жду: переключатель «Работать» выключен")
            self.status("Жду", steps=self.steps)
        self.app.hud(SHAPES, ttl_ms=1500)
        self.sleep(self.panel["pause"])

    def on_ui(self, event):
        self.log.info("Панель: %s «%s» = %r", event.event, event.id, event.value)
        if event.id == "reset" and event.event == "click":
            self.steps = 0
            self.panel.append("log", "счётчик сброшен")
            self.panel.set("state", "Счётчик сброшен")

    def on_stop(self, reason):
        self.panel.close()


if __name__ == "__main__":
    run(PanelDemo)
