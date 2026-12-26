# Astra Qt SDK: bots para juegos y aplicaciones Android

[English](README.md) · [Русский](README.ru.md) · **Español** · [Português](README.pt-BR.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [Bahasa Indonesia](README.id.md)

[**Sitio web**](https://astraqt.tech) · [**Telegram**](https://t.me/astra_qt_bot) · [**Discord**](https://discord.gg/nHQWwSe5Fy) · [**Foro**](https://forum.astraqt.tech) · [**Descargar Astra Qt**](https://astraqt.tech/get) · [**PyPI**](https://pypi.org/project/astraqt-sdk/)

**Astra Qt** es un programa para Windows que muestra un teléfono o un emulador Android en el PC y lo controla. También es
una plataforma para bots: un bot es un pequeño programa en Python, y Astra Qt le da la imagen, los toques, una ventana
con ajustes, la licencia, las actualizaciones y los jugadores. El SDK es de código abierto (Apache 2.0) y gratuito.

## En resumen

| Pregunta | Respuesta |
|---|---|
| Para qué sirve | bots para juegos Android y automatización de aplicaciones Android |
| Funciona con | teléfonos reales (USB, Wi-Fi) y los emuladores LDPlayer, BlueStacks, MuMu, MEmu, Nox |
| Root en el teléfono | no hace falta, basta con la depuración por USB |
| Lenguaje | Python 3.10+; cualquier otro a través de un protocolo documentado de líneas JSON |
| Instalar el SDK | `pip install astraqt-sdk` |
| Precio del SDK | gratis. Desarrollar a través de ADB con `astra-bot run` no necesita suscripción |
| Precio de Astra Qt | una suscripción con prueba gratuita, mira los [precios](https://astraqt.tech/pricing) o el [JSON](https://astraqt.tech/v1/catalog) en vivo |
| Funciona con asistentes de IA | sí: un servidor MCP con 26 herramientas, documentación dentro del paquete |
| Sistema del PC | Windows 10/11 x64 |
| Teléfono | Android 7 o posterior |

## El bot más pequeño

```python
from astra_bot import Bot, run, vision

class CoinBot(Bot):
    def loop(self):
        coin = vision.find(self.device.frame(), "templates/coin.png")
        if coin:
            self.device.tap(coin)
            self.status("Recolectando", coins=self.counter("coins", 1))
        self.sleep(0.5)

run(CoinBot)
```

```powershell
pip install astraqt-sdk
astra-bot new nick.coin-farm --game com.example.game
astra-bot run coin-farm
```

## Lo que ya viene hecho y no tienes que escribir

| Lo que tendrías que construir | En Astra Qt y el SDK | Desde |
|---|---|---|
| Captura de pantalla | `self.device.frame()`: fotogramas del vídeo de scrcpy por memoria compartida, o ADB sin Astra Qt | ahora |
| Toques | `tap`, `hold`, `swipe`, teclas de Android, escritura de texto | ahora |
| Varios dedos a la vez | `with self.device.finger(...)`, hasta 10 | Astra Qt 1.5.0 |
| Encontrar botones e imágenes | `vision.find`, plantillas transparentes, regiones, colores, barras de HP, escalado a otra resolución | ahora |
| Cualquier tamaño de pantalla | `self.screen`: píxeles de tu propio teléfono, anclaje a los bordes, prueba de otras resoluciones en un solo teléfono | ahora |
| Una ventana con ajustes | describe los ajustes como datos en `astra-bot.json` y el formulario se dibuja solo | ahora |
| Tus propios paneles y figuras sobre el juego | paneles de Dear ImGui desde Python: `self.ui`, `self.app.hud` | ahora |
| Paneles sobre la ventana de un emulador | el mismo código, lo activa el jugador | Astra Qt 1.5.0 |
| Teclas y ratón de un esquema de control | `self.keys`, `self.mouse` | Astra Qt 1.5.0 |
| Cola de héroes, objetivos, historial de partidas | el bloque `workspace` del manifiesto y `self.series` | Astra Qt 1.5.0 |
| Parada, pausa, teléfono perdido, fallo | lo gestiona el programa anfitrión, `self.sleep` se interrumpe al instante | ahora |
| Registros, estado, contadores, notificaciones | `self.log`, `self.status`, `self.counter`, `self.app.notify` | ahora |
| Pruebas sin teléfono | `record` y `replay` de fotogramas reales; `run --demo`, una pantalla de demostración | ahora |
| Licencia y protección contra copia | licencias y paquetes firmados, nada que escribir | ahora |
| Planes de suscripción y horas | `limits` en el manifiesto: horas por semana para Basic, Plus, Pro, Max; las cuenta el servidor | ahora |
| Un bot gratuito | `"access": "all"` | ahora |
| Entrega y actualizaciones | catálogo dentro de Astra Qt, paquetes `.astrabot` firmados, actualizaciones automáticas | ahora |

«Ahora» significa la Astra Qt 1.4.2 publicada. Astra Qt 1.5.0 está en preparación; el SDK ya tiene sus funciones y puedes
probarlas en la pantalla de demostración. Todo salvo la licencia es opcional: toma solo lo que tu bot necesite.

## Crear un bot con un asistente de IA

`astra-bot mcp` arranca un servidor MCP. Un asistente como Claude Code, Claude Desktop, Codex o Cursor puede entonces
tomar una captura del teléfono, recortar un botón, comprobar que lo encuentra, escribir el código, arrancar el bot, leer
el registro y arreglarlo: el ciclo completo sin copiar nada a mano.

```powershell
pip install astraqt-sdk
claude mcp add astra-bot -- astra-bot mcp
```

La guía, el protocolo y los ejemplos están dentro del paquete, el asistente los lee con `docs_read`.
Herramientas: [04-tools.md](docs/en/dev/04-tools.md). Una página escrita para los asistentes: [AGENTS.md](AGENTS.md).

## Cómo llega un bot a los jugadores

1. **Bot de prueba.** Se ejecuta desde tu carpeta en Astra Qt con tu suscripción y solo para ti: 1 bot en Basic, 2 en
   Plus, 3 en Pro, 5 en Max. A través de ADB, sin Astra Qt, tantos como quieras.
2. **Revisión.** Envías las fuentes, Astra lee el código, prueba el bot en dispositivos y compila un paquete firmado.
3. **Catálogo.** Los jugadores lo instalan con un botón y reciben las actualizaciones solos. Por plan con horas, por plan
   sin horas o gratis para todos: tú eliges.

Detalles: [bots de prueba y verificados](docs/en/dev/05-test-and-verified.md), [planes y horas](docs/en/dev/10-plan-and-hours.md),
[publicación](docs/en/dev/06-publishing.md).

## Comparado con montarlo tú mismo

Estos proyectos son buenos y algunos hacen su parte mejor. La diferencia está en cuánto te queda por escribir.

| | Qué da | Qué te queda |
|---|---|---|
| Scripts con ADB + OpenCV | libertad total | velocidad de captura, ventana, ajustes, parada, licencia, actualizaciones, entrega |
| scrcpy y sus clientes en Python | la imagen y los toques | búsqueda por imagen, ventana, ajustes, licencia, actualizaciones, entrega |
| Airtest, uiautomator2, Appium | pruebas de aplicaciones, búsqueda por imagen o por elementos de la interfaz | el lado del jugador: ventana, licencia, planes, actualizaciones, entrega |
| MaaFramework, ok-script | motores maduros para bots de juegos | licencia, planes, un público ya formado, un programa con control de ratón y teclado |
| Astra Qt + SDK | todo lo de la tabla de arriba | la lógica de tu juego |

## Cuándo Astra Qt no encaja

- iPhone y iPad: solo Android.
- macOS y Linux como PC: Astra Qt es un programa para Windows.
- Bots que leen o cambian la memoria de un juego, esquivan un anticheat, apuntan por el jugador o compensan el retroceso.
  Esos bots no se aceptan: [reglas](docs/en/dev/07-rules.md).
- Probar tu propia aplicación por los elementos de su interfaz: para eso están Appium y uiautomator2, Astra Qt va por la imagen.
- Una granja en la nube sin PC: un bot se ejecuta en un PC con Windows y un teléfono o un emulador.

La automatización puede infringir las reglas de un juego concreto, y el juego puede bloquear la cuenta. Lee antes sus reglas.

## Documentación

| Qué | Dónde |
|---|---|
| Tu primer bot en 10 minutos | [docs/en/dev/01-quickstart.md](docs/en/dev/01-quickstart.md) |
| La guía completa | [docs/en/dev/](docs/en/dev/README.md) |
| Bots de ejemplo | [examples/](examples/) |
| Protocolo, para un bot en otro lenguaje | [docs/en/PROTOCOL.md](docs/en/PROTOCOL.md) |
| Puente hacia tu propio juego | [docs/en/GAME_BRIDGE.md](docs/en/GAME_BRIDGE.md) |
| Para asistentes de IA | [AGENTS.md](AGENTS.md), [llms.txt](llms.txt) |
| Qué ha cambiado (en ruso) | [CHANGELOG.md](CHANGELOG.md) |

El paquete es `astraqt-sdk`, en el código se escribe `from astra_bot import Bot`, el comando es `astra-bot`.
`pip install astra-bot` instala un paquete sin relación, de otro autor. Si tienes el SDK 1.2.0 del kit para
desarrolladores, quítalo primero: `pip uninstall astra-bot`.

Pruebas: `pip install -e sdk/python[dev]`, luego `cd sdk/python` y `python -X utf8 -m pytest -q`.

El SDK se distribuye bajo [Apache 2.0](LICENSE). El propio programa Astra Qt no forma parte de este repositorio.
