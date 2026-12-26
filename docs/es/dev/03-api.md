# API del bot

```python
from astra_bot import Bot, run, vision, Frame, Match, Point, CallError, Stopped
```

## Ciclo de vida

```python
class MyBot(Bot):
    def on_start(self): ...            # una vez, antes del primer loop()
    def loop(self): ...                # una y otra vez; devuelve False para terminar la ejecución
    def on_stop(self, reason): ...     # una vez al final; aquí los toques funcionan mientras el bot no tenga workspace
    def on_series(self, state): ...    # cambió la cola, el objetivo o la pausa (el espacio de trabajo)
    def on_action(self, action): ...   # el usuario pulsó un botón de workspace.actions
    def on_clip(self, clip): ...       # una grabación ha empezado o se ha guardado
    def on_settings(self, changed): ...# el usuario cambió los ajustes mientras el bot está en marcha
    def on_ui(self, event): ...        # el usuario tocó algo en tu panel (self.ui)
    def on_pause(self): ...            # el usuario cogió el teléfono
    def on_resume(self): ...           # y lo devolvió

if __name__ == "__main__":
    run(MyBot)
```

`reason` en `on_stop`:

| `reason` | Cuándo |
|---|---|
| `finished` | `loop()` devolvió False, o `self.stop()` sin un motivo propio |
| `user` | el usuario pulsó «Detener» |
| `licence` | la licencia se acabó o el programa la retiró |
| `no_hours` / `refused` / `offline` | las horas del plan se agotaron / el servidor se negó / el servidor no respondió (`NoHours`) |
| `device_lost` | el teléfono o el emulador se desconectó |
| `app_exit` | Astra Qt se está cerrando |
| `host_gone` | el programa ya no está: se cerró el `stdin` del bot |
| `stop` | el anfitrión cerró la entrada (`stopping`): un bot con `workspace` ya se está parando |
| `replay_end` | la grabación terminó (`astra-bot replay`) |
| `call_failed:<code>` | falló una llamada al anfitrión (`CallError`), por ejemplo `call_failed:timeout` |
| `error:<Exception>` | el bot se cayó |

A `on_stop` no se llega siquiera cuando la ejecución nunca empezó: `bad_manifest`, `no_hello`, `bad_protocol`,
`wrong_bot`, `bad_run_kind`, `no_licence`. Aparecen en el registro y en el código de salida (`stopped.reason`
en docs/en/PROTOCOL.md).

`on_stop` tiene 15 segundos, y allí `self.sleep()` espera como mucho 2 segundos cada vez. Los toques solo funcionan en bots
sin `workspace`: con él la entrada se cierra desde el primer segundo de la parada y el SDK los omite.
Una excepción en `on_stop` (`self.stop()` incluido) ya no rompe el final de la ejecución: el SDK escribe una línea
en el registro y termina como es debido.

Mientras el usuario tiene el teléfono en la mano (en pausa), los toques esperan y `self.sleep()` no termina: el bot
continuará desde el mismo punto. No tienes que hacer nada al respecto.

## Qué te da self

| | |
|---|---|
| `self.device` | la pantalla y la entrada |
| `self.screen` | las coordenadas y las plantillas de tu teléfono en cualquier pantalla ([pantallas](13-any-screen.md)) |
| `self.app` | las herramientas de Astra Qt: perfiles, macros, grabación, IA, HUD |
| `self.ui` | tus propios paneles en la ventana de Astra Qt ([paneles](09-ui.md)) |
| `self.bridge` | el puente hacia tu juego ([GAME_BRIDGE](../../en/GAME_BRIDGE.md)) |
| `self.settings` | los ajustes (solo lectura), `self.settings["rounds"]` |
| `self.mode` | el id del modo de ejecución |
| `self.log` | el registro: `self.log.info(...)`, `.warning`, `.error`; visible en Astra Qt |
| `self.data_dir` | una carpeta para los archivos del bot (estado, caché), se conserva entre ejecuciones |
| `self.manifest` | el manifiesto ya leído |
| `self.run_kind` | `"test"` o `"verified"` |
| `self.stopping`, `self.paused` | banderas |

## Esperar y parar

| | |
|---|---|
| `self.sleep(seconds)` | una pausa. Úsala en lugar de `time.sleep`: «Detener» la interrumpe al instante |
| `self.wait_until(function, timeout, interval=0.25)` | espera hasta que la función devuelva algo verdadero; `True`/`False` |
| `self.wait_for(template, timeout=10, threshold=0.85, region=None)` | espera a que aparezca una imagen; `Match` o `None` |
| `self.tap_template(template, timeout=0)` | busca y toca; `True` si tocó |
| `self.stop(reason="finished")` | terminar la ejecución desde el código |
| `self.thread(function, *args, name=None)` | tu propio trabajo en un hilo aparte; devuelve un `Thread` |

La parada se basa en la excepción `Stopped`: sale de `sleep` y de los toques cuando el usuario pulsa
«Detener». Igual que `KeyboardInterrupt`, no hereda de `Exception`, así que un `try/except Exception` de tu
código no la atrapará. No escribas un `except:` pelado y captura los errores del dispositivo con `except CallError`.

### Tus propios hilos

`self.thread(self.watch_chat)` arranca un hilo en segundo plano: «Detener» lo atraviesa en silencio (un `Stopped` dentro
simplemente termina el hilo), y cualquier otro error se escribe en el registro con su traza sin terminar la ejecución.
Los ganchos (`on_settings`, `on_ui`, `on_series`, `on_action`, ...) siempre se ejecutan en el hilo de `loop()`, así que no
tienes que bloquear nada por tu cuenta; en un hilo en segundo plano `self.sleep()` y la entrada funcionan como siempre y
«Detener» los interrumpe igual. `Connection.call` (cualquier llamada al anfitrión) puede esperar hasta dos tiempos de espera
seguidos: primero la cola de llamadas y luego la respuesta — con `timeout=15` eso son hasta 30 segundos.

## Estado e historial

```python
self.status("En marcha", coins=120, runs=3)    # la línea de estado + los campos de la ficha
self.event("drop", "Cayó una espada", rarity="epic")   # una línea en el historial
self.counter("coins", 5)                  # un contador simple: +5, devuelve el total
self.preview(image)                       # una imagen en la ficha (un fotograma con tus propios recuadros)
```

Puedes llamar a `status` a menudo: el SDK lo envía como mucho 5 veces por segundo. `preview` no cuesta nada mientras
nadie mira la ficha del bot.

## El dispositivo: self.device

### Fotogramas

```python
frame = self.device.frame()          # Frame: frame.image (numpy BGR), frame.width, frame.height
frame = self.device.frame(max_side=960)   # más pequeño: más rápido de buscar
frame.pixel(100, 200)                # (B, G, R)
piece = frame.crop((x, y, w, h))     # una parte del fotograma: sus coordenadas empiezan en la esquina de la región
frame.save("debug.png")
```

Un fotograma recortado conserva `piece.origin` — su esquina superior izquierda en píxeles del fotograma completo — y
`piece.to_full(hit)` convierte lo encontrado en el trozo de vuelta a coordenadas del fotograma completo. `vision.find`
sobre un trozo sigue devolviendo las coordenadas de ese trozo: `self.device.tap(piece.to_full(hit))`.

En Astra Qt un fotograma llega en 1–10 ms (el vídeo de la pantalla). En `astra-bot run` (ADB) tarda de 0,3 a 1,5 s
según la resolución de la pantalla: en pantallas grandes el SDK elige por su cuenta una captura JPEG rápida
(`ASTRA_ADB_CAPTURE=raw` da los píxeles exactos pero es más lento). Para depurar la visión son más
cómodas las grabaciones (`astra-bot record` / `replay`).

### Coordenadas

En todas partes puedes pasar **píxeles del fotograma** (números enteros), **fracciones de la pantalla** (decimales, de 0 a 1),
un `Point` o un `Match`:

```python
self.device.tap(540, 1650)       # píxeles del último fotograma
self.device.tap(0.5, 0.85)       # fracciones: la mitad del ancho, el 85 % del alto
self.device.tap(match)           # el centro de la plantilla encontrada
```

### Entrada

| | |
|---|---|
| `tap(point)` | un toque |
| `hold(point, ms=600)` | una pulsación larga |
| `swipe(from, to, ms=300)` | un deslizamiento |
| `touch("down"/"move"/"up", point, pointer=0)` | multitoque, dedos 0–9: un teléfono en Astra Qt y la pantalla demo; por ADB solo el dedo 0 |
| `with finger(0, point) as f: f.move(point)` | un dedo que se suelta solo, incluso si hay un error ([dos dedos](11-workspace.md#dos-dedos-a-la-vez)) |
| `release()` | soltar todos los dedos |
| `key("back")` / `back()` / `home()` | botones de Android: back, home, recents, enter, del, volume_up/down, power |
| `text("hello")` | escribir texto (por ADB, solo letras latinas) |

### Aplicaciones y lo demás

| | |
|---|---|
| `foreground()` | el paquete de la aplicación que está en la pantalla |
| `game_open()` | si el juego del manifiesto está en la pantalla |
| `start_app()` / `stop_app()` | abrir/cerrar el juego (solo los paquetes de `game.packages`) |
| `clipboard(text=None)` | el portapapeles (Astra Qt) |
| `push_file("data/save.json")` | un archivo de la carpeta del bot a `/sdcard/Download` (el permiso `files`) |

## Visión: vision

```python
hit = vision.find(frame, "templates/play.png", threshold=0.85, region=(0, 0.5, 1, 0.5))
hits = vision.find_all(frame, "templates/coin.png", 0.9, max_results=20)
best = vision.find_any(frame, ["templates/ok.png", "templates/ok_pressed.png"])
```

- `Match`: `x, y, w, h, score, name`, `match.center`.
- `region` es `(x, y, w, h)` en píxeles o en fracciones: buscar solo ahí (más rápido y sin falsos aciertos).
  Las fracciones son una región donde los cuatro números están entre 0 y 1 y al menos uno es decimal:
  `(0, 0.5, 1, 0.5)` es la mitad inferior del fotograma. Los cuatro enteros son píxeles: `(0, 0, 1, 1)` es un
  área de 1×1 px. Mezclarlos se rechaza (`(0, 0.5, 1920, 0.5)` es un error).
- Un PNG transparente se busca por su parte opaca: recorta el fondo en un editor de imágenes.
- Las plantillas se escalan solas cuando el manifiesto tiene `screen.base_width/base_height`. Si no, usa `scale=0.5`.
  La escala sigue el lado **corto** (el tamaño de la interfaz del juego sigue el alto de la pantalla): una captura de
  2400×1080 sobre un fotograma de 1920×1080 es 1.0, y sobre 2560×1440 es 1.333. Cuando el fotograma tiene otra proporción
  y no se encontró nada con esa escala, el SDK hace una última pasada con la antigua escala del lado largo.
- `gray=True` busca en tonos de gris (más rápido, no le importa el color).

| Color y pantalla | |
|---|---|
| `find_color(frame, (B,G,R), tolerance=20, region=None)` | el centro de los píxeles de ese color, o `None` |
| `count_color(...)` | cuántos píxeles así hay |
| `color_near(frame, point, (B,G,R), tolerance)` | ¿el color en ese punto es lo bastante parecido? |
| `bar_fill(frame, region, (B,G,R))` | cuán llena está una barra de HP/MP: 0..1 |
| `diff(a, b, region)` / `changed(a, b)` | si la pantalla ha cambiado |

Los colores en OpenCV son **B, G, R**, no RGB.

Para el texto, conecta cualquier biblioteca de OCR (`rapidocr`, por ejemplo).

## Herramientas de Astra Qt: self.app

| | Permiso |
|---|---|
| `profile_keys()` | `app.profile` — los botones del perfil de control del juego |
| `press_key("Q")` | `app.profile` — pulsarlo como si fuera desde el teclado |
| `macros()`, `run_macro(id)` | `app.macros`; todavía no disponible: Astra Qt 1.3.1 responde `unsupported` |
| `record("save_replay", seconds=30)` | `app.record` — guardar los últimos segundos de vídeo |
| `ai_ask("¿Qué hay en la pantalla?")` | `app.ai`; todavía no disponible: Astra Qt 1.3.1 responde `unsupported` |
| `hud([{"kind": "box", "x":.., "y":.., "w":.., "h":.., "text": "mob"}])` | `app.ui` — figuras encima de la ventana del teléfono |
| `notify("Listo", "100 recogidas")` | — una notificación en la bandeja |

En `astra-bot run` todas ellas (salvo `notify` y `hud`) responden `CallError("unsupported")`: compruébalas en Astra Qt.

## Teclas y ratón: self.keys, self.mouse

Un bot puede jugar con los mismos botones que una persona: con teclas y movimiento del ratón en lugar de coordenadas. Dónde
está cada botón en la pantalla se describe en un **esquema**. Es un perfil de control normal de Astra Qt: coloca los botones
en el editor (Ctrl+Shift+K) y pon el archivo del perfil en la carpeta del bot.

```json
"permissions": ["app.profile"],
"layout": "layout.json"
```

```python
self.keys.press("Q")                    # pulsar y soltar
self.keys.hold("W", 1.5)                # mantener un segundo y medio
with self.keys.held("W", "Shift"):      # mantener mientras se ejecuta el bloque
    self.mouse.move(400, 0)             # y girar la cámara a la derecha al mismo tiempo
    self.mouse.click("left")            # botones del ratón: left, right, middle, back, forward
self.mouse.move(0, -150, ms=300)        # suavemente hacia arriba en 0,3 s
```

- Sin `layout` se toma el perfil que el usuario haya elegido en la página «Controles», pero solo en el dispositivo «Teléfono
  en Astra Qt». Con su propio esquema el bot no depende de lo que el usuario haya asignado a las teclas y funciona en cualquier dispositivo.
- `self.keys.names` — las teclas del esquema y sus etiquetas, `self.keys.source` — `"bot"` o `"user"`, `self.keys.reload()`
  lo vuelve a leer.
- `mouse.move(dx, dy)`: `dx` a la derecha, `dy` hacia abajo. La unidad es un píxel de movimiento del ratón en una ventana de teléfono de 1920 píxeles de ancho
  con sensibilidad 1.0. La sensibilidad, los DPI, el tamaño de la ventana y si está activa no importan: un comando es
  siempre el mismo giro. Sin `ms` la velocidad es de 3750 unidades por segundo.
- Las teclas y el ratón son toques, así que les vale lo mismo: la pausa, «Detener», otra aplicación en la pantalla, el límite de 120
  movimientos por segundo. Todo lo que se mantenga se suelta al final del bloque, tras un error y cuando el bot se para.
- Compatibles: un botón simple, una pulsación doble y múltiple, un deslizamiento, un joystick, la cámara con el ratón y una tecla de Android (en el teléfono en
  Astra Qt solo Back y Home). El apuntado (`KMT_AIM`) y las macros solo funcionan en el perfil del usuario.
- En un emulador a través de ADB hay un solo dedo: una tecla y la cámara al mismo tiempo dan `CallError("busy")`.
- Un esquema no es permiso para jugar sucio: el apuntado automático y el antirretroceso en modos competitivos están prohibidos por las
  [reglas](07-rules.md), y un bot así no se aceptará en el catálogo.

Un bot ya hecho es `examples/keys-demo`, no necesita teléfono. El antiguo `self.app.press_key()` se ha quedado como estaba.

## Paneles: self.ui

```python
self.panel = (self.ui.panel("main", "Clicker")
              .toggle("farm", "Farmear", True)
              .slider("speed", "Pausa, s", 1.0, min=0.2, max=5.0, step=0.1)
              .button("reset", "Reiniciar")
              .log("log", 6))
self.panel.show()                       # False: este anfitrión no dibuja paneles, el bot continúa
self.panel.append("log", "vuelta 12")      # una línea en el registro del panel
self.sleep(self.panel["speed"])         # el valor del deslizador
```

Las pulsaciones y los cambios llegan a `on_ui(event)`: `event.panel`, `event.id`, `event.event` (`change` o
`click`), `event.value`. Necesita el permiso `app.ui`. Los detalles: [paneles del bot](09-ui.md).

## Errores

`CallError.code`: `bad_params`, `not_permitted`, `not_foreground`, `rate_limited` (más de 30 acciones por
segundo), `paused`, `device_lost`, `timeout`, `unsupported`, `internal`. `DeviceLost` significa que el teléfono se
desconectó. Una excepción no capturada detiene el bot con código de salida 1 y una traza completa en el registro.
