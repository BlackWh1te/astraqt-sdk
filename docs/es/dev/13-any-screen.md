# Un bot para cualquier pantalla

Tú tienes un teléfono y los jugadores tienen muchos: 19.5:9, 20:9, 16:9, tabletas, emuladores. `self.screen` traduce tus
coordenadas y plantillas a la pantalla del jugador. Es opcional: `self.device` y `vision` funcionan como antes.

Necesitas el SDK 1.3.0. También funciona en la Astra Qt 1.4.2 publicada, pero esa lleva dentro el SDK 1.2.0: instala el
nuevo en la carpeta del bot, `py -m venv .venv` y `.venv\Scripts\pip install astraqt-sdk`.

## Por qué un bot se rompe

Un juego no estira la imagen. Un botón conserva su tamaño y se agarra a su propio borde: «Jugar» a la esquina inferior
derecha, la mesa al centro. En una pantalla más alargada la distancia entre ellos es otra, y las coordenadas de tu
teléfono fallan.

## Cómo usarlo

1. Anota el tamaño de **tu** captura de pantalla (`astra-bot shot` lo muestra):

```json
"screen": { "base_width": 1440, "base_height": 3120, "orientation": "portrait" }
```

2. Corta las plantillas. `crop` recuerda junto a ellas, en `templates/places.json`, de dónde viene cada una:

```powershell
astra-bot crop shots\game.png 1040 2800 340 220 -o templates\play.png
```

3. En el código usa `self.screen` en lugar de `vision` y `self.device`:

```python
def loop(self):
    if self.screen.tap_template("templates/play.png"):       # el SDK sabe la escala y el sitio
        self.status("Jugando")
    self.screen.tap(1290, 2950, anchor="bottom right")       # píxeles de tu captura
    self.screen.swipe((200, 2900), (720, 1560))              # una carta de la mano a la mesa
    self.sleep(0.5)
```

| Llamada | Qué hace |
|---|---|
| `find(template, threshold=0.85, region=None)` | buscar una plantilla: primero donde se cortó, luego en toda la pantalla; `Match` o `None` |
| `wait_for(template, timeout=10)`, `tap_template(template, timeout=0)` | esperarla; buscar y tocar |
| `tap(x, y)`, `hold(x, y, ms=600)`, `swipe(from, to, ms=300)` | los números son píxeles de tu captura, `Match` y `Point` son lugares ya encontrados |
| `frame()` | el fotograma en píxeles de tu captura: 1080×2400 con una base de 1440×3120 se ve como 1440×3200 |
| `region(x, y, w, h)`, `point(x, y)` | dónde está esta área o este punto en la pantalla del jugador, para `frame().crop(...)` |
| `to_device(x, y)` | fracciones para `self.device`, por ejemplo `with self.device.finger(0, self.screen.to_device(300, 2700)):` |
| `size` | el tamaño de la pantalla del jugador en tus píxeles |

Lo que encontró `self.screen` tócalo con `self.screen.tap`, y lo que encontró `vision` en un fotograma normal, con `self.device.tap`.

## Anclajes

`anchor` dice a qué borde se agarra el botón: `left`, `right`, `top`, `bottom`, `center` y `stretch` (un sitio en tanto
por ciento), por ejemplo `"bottom right"`. Sin él el SDK toma el borde más cercano y cuenta el tercio central de la
pantalla desde el centro. Eso es una suposición, normalmente acertada. Si un botón se desplaza en otra pantalla, escribe
`anchor` tú mismo: en la llamada, o al cortar, `astra-bot crop ... --anchor "bottom right"`.

## La escala del juego: screen.scale

| Valor | Cuándo |
|---|---|
| `"short"` (lo mismo que sin el campo) | el tamaño de los botones sigue el lado corto; vale para la mayoría de los juegos |
| `"width"`, `"height"` | sigue el ancho o el alto: se nota en las tabletas |
| un número de 0 a 1 | algo intermedio, como Match en Unity: 0 es el ancho, 1 es el alto |
| `"auto"` | el SDK mide la escala con la primera plantilla que encuentra y la recuerda para esta pantalla |

## Cómo comprobar otras pantallas

**En tu propio teléfono.** El teléfono muestra durante un rato una pantalla de otro tamaño, y el juego coloca sus botones
tal como los ve el jugador:

```powershell
astra-bot shot --screen 1080x2400 -o shots\20x9.png
astra-bot run . --screen 720x1600
```

`astra-bot` pregunta antes de cambiar nada y devuelve la pantalla antigua al final. Si el cable se salió antes, el
siguiente arranque con `--screen` o `astra-bot screen reset` la devuelve. Las pantallas más habituales son `1080x2400`,
`1080x2340`, `720x1600`, `1440x3120`, los emuladores `1080x1920` y `720x1280`, la tableta `1600x2560`.

En realme, OPPO y OnePlus activa primero «Desactivar la supervisión de permisos» en las opciones de desarrollador, y en
Xiaomi «Depuración USB (ajustes de seguridad)».

**Con capturas de pantalla.** Reúne en una carpeta capturas de distintos teléfonos, por ejemplo de los jugadores:

```powershell
astra-bot screens shots .
```

El comando muestra qué plantilla se encontró en qué captura, y dónde. Una captura estirada a otro tamaño en un editor de
imágenes no sirve: el juego real colocaría los botones de otra manera.

## Si una pantalla no encaja en absoluto

Escribe qué proporciones admite el bot, el lado largo respecto al corto:

```json
"screen": { "base_width": 1440, "base_height": 3120, "aspect": [1.77, 2.4] }
```

En otra pantalla el bot no arranca y dice por qué al momento, en vez de pararse en mitad de una partida.

## Pasar un bot escrito para un solo teléfono

1. Escribe `base_width` y `base_height` de tu teléfono.
2. El código que lee píxeles por su cuenta: usa `frame = self.screen.frame()`. En tu teléfono el fotograma se queda igual.
3. Los toques por números: `self.device.tap(x, y)` → `self.screen.tap(x, y)`. Las áreas: `self.screen.region(x, y, w, h)`.
4. Comprueba `--screen 1080x2400` y `--screen 720x1600`, y pon `anchor` donde haya fallado.
5. Ya no hace falta tu propio `wm size` en el bot: la pantalla del jugador se queda como está.

## Qué no puede hacer self.screen

- Otra disposición: si el juego muestra otros botones en una tableta, hacen falta plantillas propias.
- Imágenes diminutas: en 720×1600 un dígito tiene la mitad del tamaño que en 1440×3120 y puede quedar ilegible. Compruébalo en `720x1600`.
- La rotación: un bot para pantalla vertical no funciona en una horizontal.

Ejemplo: [examples/any-screen](../../../examples/any-screen/).
