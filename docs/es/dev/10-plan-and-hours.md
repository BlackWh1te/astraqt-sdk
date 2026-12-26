# La suscripción del jugador: plan y horas

El bot sabe qué suscripción de Astra Qt tiene el jugador y decide qué darle con ella. Las horas de partida las cuenta
el **servidor de Astra**, no tienes que escribir ningún contador.

## De pago, o gratis para todos

Solo la licencia es obligatoria: un bot verificado arranca con el permiso del servidor de Astra, y el SDK se ocupa de
eso por su cuenta. El resto depende de ti:

| Cómo | Qué escribir en `astra-bot.json` | Quién puede arrancarlo |
|---|---|---|
| por plan, con horas | `limits`, ver abajo | los planes de `limits.plans` mientras les queden horas |
| por plan, sin horas | nada | cualquier plan de pago |
| gratis para todos | `"access": "all"` | todo el que tenga Astra Qt activa, también en la prueba gratuita |

`access` es lo que pides en el catálogo: cuando el bot se publica lo copiamos al servidor, igual que `limits`.

## Valores distintos para planes distintos

```python
steps = self.plan.choose({"basic": 10, "plus": 25, "pro": 50, "max": 1000})
```

Los planes son `basic`, `plus`, `pro`, `max`. Si falta alguno, se usa el plan inferior más cercano. Cuando el plan es
desconocido o todavía no hay ninguno (una Astra Qt antigua, una ejecución de prueba), se usa el valor **más bajo** de los
listados: el bot nunca promete más de lo que puede dar.

## Horas y niveles

Los límites viven en `astra-bot.json`. Cuando el bot se publica los copiamos al servidor; después se pueden cambiar
sin actualizar el bot.

```json
"limits": {
  "levels": [{"id": "high", "title": "High"}, {"id": "xhigh", "title": "X-High"}, {"id": "max", "title": "Max"}],
  "plans": {
    "basic": {"hours": 48, "level": "high", "extra_level": "xhigh", "extra_hours": 10},
    "plus":  {"hours": 84, "level": "xhigh", "extra_level": "max", "extra_hours": 10},
    "max":   {"hours": null, "level": "max"}
  }
}
```

| Campo | Qué significa |
|---|---|
| `levels` | los niveles de más débil a más fuerte. Omítelo si no tienes ninguno, entonces `level` tampoco hace falta |
| `hours` | horas a la semana en `level` y por debajo, `null` significa sin límite |
| `extra_level`, `extra_hours` | horas en un nivel superior. Un contador aparte, **además de** `hours` |
| `unit` | `match` (las horas se cuentan solo durante una partida) o `time` (todo el tiempo que el bot trabaja). Sin el campo, `match` |

Un plan que no esté en `plans` no recibe el bot. La semana se cuenta desde el inicio de la suscripción, no se arrastra nada.

## Una partida

```python
from astra_bot import NoHours

def loop(self):
    table = self.find_table()               # la espera no cuenta
    with self.play(self.settings["level"]) as game:
        self.play_match(table, game.level)  # el nivel que da el plan
```

- `self.play(level)` le pide un permiso al servidor y espera la respuesta. Las horas se cuentan hasta el final del
  bloque `with`.
- `game.level` puede ser más bajo que el que pidió el jugador: juega en ese.
- Si las horas se acaban durante una partida, termínala. El servidor no permitirá la siguiente.
- Pide el permiso **antes** de sentarte a la mesa: si no, el bot ocupa un sitio y no puede jugar.

Cuando no vaya a haber una partida nueva, `self.play()` lanza `NoHours`. Puedes ignorarlo: el bot se para solo y le muestra
el motivo al jugador. Si hay que terminar algo primero:

```python
try:
    game = self.play("max")
except NoHours as stop:
    self.log.info(stop.message)   # un texto para el jugador
    self.leave_lobby()
    raise
```

`stop.code`: `no_hours` significa que las horas se agotaron, `refused` que el servidor cerró el acceso (que la suscripción se
acabó, por ejemplo), `offline` que el servidor no respondió en un minuto.

## Lo que queda

`self.plan.left` y `self.plan.extra_left` son segundos de horas normales y del nivel superior, `None` es sin límite.
`self.plan.week_ends` es cuándo llegan horas nuevas, `self.plan.until` es el final de la suscripción.

## Probarlo en tu propio PC

Para esto no necesitas suscripción, el SDK hace de servidor:

```
astra-bot run --plan basic              como un jugador con Basic
astra-bot run --plan basic --left 5     quedan 5 minutos: mira cómo se para el bot
```

Una compilación verificada no se puede arrancar así: solo escucha al servidor de Astra.
