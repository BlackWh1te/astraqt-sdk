# Inicio rápido

## 1. Instalación

Necesitas Python 3.10 o posterior y un teléfono con la depuración por USB activada (o un emulador: BlueStacks, LDPlayer, MuMu…).

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install astraqt-sdk          # sin internet: el archivo .whl del kit del desarrollador (carpeta sdk)
astra-bot info                   # versión, si se encontró adb
astra-bot devices                # tu teléfono tiene que estar en estado device
```

El SDK encuentra `adb` por su cuenta: junto a Astra Qt, en el SDK de Android, en PATH. Si no ha encontrado ninguno,
indícaselo con `--adb ruta\a\adb.exe`.

## 2. Un bot nuevo

```powershell
astra-bot new nick.coin-farm --game com.example.game
```

Obtienes una carpeta `coin-farm`:

```
coin-farm/
  astra-bot.json   manifiesto: nombre, ajustes, modos, permisos
  main.py          el código del bot
  README.md        descripción para los usuarios
  templates/       imágenes de los botones que hay que buscar en la pantalla
```

`id` (`nick.coin-farm`) es el nombre único del bot: `autor.nombre`, letras latinas, dígitos, `. - _`.
El paquete del juego (`com.example.game`) se ve en la dirección de la página del juego en Google Play.

## 3. La plantilla de un botón

```powershell
astra-bot shot -o shots\game.png                                   # captura de pantalla
astra-bot crop shots\game.png 840 1630 400 120 -o coin-farm\templates\button.png
```

`X Y W H` son la esquina superior izquierda, el ancho y el alto del botón en píxeles de la captura.
Paint es una forma cómoda de leerlos: pon el ratón en una esquina y las coordenadas aparecen abajo en la ventana.
`crop` te dirá el tamaño base de la captura: escríbelo en `screen` en el manifiesto y las plantillas
se adaptarán solas a teléfonos con otra resolución.

## 4. El código

```python
from astra_bot import Bot, run, vision

class CoinFarm(Bot):
    def loop(self):
        frame = self.device.frame()                       # un fotograma nuevo
        button = vision.find(frame, "templates/button.png")
        if button:
            self.device.tap(button)                       # toca el centro de lo encontrado
            self.status("Tocando", done=self.counter("done", 1))
        self.sleep(self.settings["delay"])                # una pausa; «Detener» la interrumpe al instante

if __name__ == "__main__":
    run(CoinFarm)
```

## 5. Ejecutarlo

```powershell
astra-bot run coin-farm                         # Ctrl+C para parar
astra-bot run coin-farm --set delay=0.5 -v      # un ajuste y un registro detallado (print() también aparece)
```

## 6. Dentro de Astra Qt

«Bots» → «Mis bots» → «+ Añadir bot» → elige la carpeta `coin-farm`. El bot recibe el distintivo «PRUEBA», el formulario de
ajustes del manifiesto, el registro y el estado. Bots de prueba por plan: Basic 1, Plus 2, Pro 3, Max 5.

## Siguiente

- Deja el teléfono en paz y ejecuta el bot contra una grabación: [herramientas](04-tools.md).
- Depura junto con un modelo de IA por MCP: [herramientas → MCP](04-tools.md#mcp).
- Publícalo: [publicación](06-publishing.md).
