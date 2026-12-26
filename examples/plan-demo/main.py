"""The player's plan and hours: docs/dev/10-plan-and-hours.md.

    astra-bot run examples/plan-demo --plan basic --left 0.1     six seconds are left: see how it stops
"""
from astra_bot import Bot, run


class PlanDemo(Bot):
    def on_start(self):
        self.steps = self.plan.choose({"basic": 10, "plus": 25, "pro": 50, "max": 1000})
        self.log.info("Тариф %s, шагов %s", self.plan.id, self.steps)

    def loop(self):
        self.status("Жду стол")
        self.sleep(1)                                    # waiting is not counted
        with self.play(self.settings["level"]) as game:  # NoHours ends the bot by itself, the player sees why
            self.status(f"Играю на уровне {game.level}", left=self.left(game))
            self.sleep(3)                                # one match

    def left(self, game):
        seconds = self.plan.extra_left if game.extra else self.plan.left
        return "без лимита" if seconds is None else f"{seconds / 60:.1f} мин"


if __name__ == "__main__":
    run(PlanDemo)
