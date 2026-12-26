# Herramientas del desarrollador

Todo son comandos de `astra-bot`. Elige el dispositivo con `--device <serial>` cuando haya más de uno conectado.

| Comando | Para qué |
|---|---|
| `astra-bot devices` | la lista de teléfonos y emuladores |
| `astra-bot shot [-o file.png]` | una captura de pantalla para las plantillas |
| `astra-bot crop <screenshot> X Y W H -o templates/name.png` | cortar una plantilla; te avisa si parece que encaja en varios sitios |
| `astra-bot record --seconds 30 --fps 2` | grabar fotogramas en `recordings/<time>` |
| `astra-bot replay recordings/<folder> <bot>` | ejecutar el bot contra una grabación, sin teléfono |
| `astra-bot run <bot> [--mode m] [--set k=v] [-v]` | ejecutarlo en el dispositivo |
| `astra-bot run <bot> --screen 1080x2400` | ejecutarlo (o `shot`) con una pantalla de otro tamaño en tu teléfono; `astra-bot screen reset` devuelve la pantalla a su sitio después de una interrupción |
| `astra-bot screens <screenshots> <bot>` | qué plantillas se encuentran en capturas de distintos teléfonos ([pantallas](13-any-screen.md)) |
| `astra-bot run <bot> --no-ticket` | comprobar que el bot se para solo cuando no hay licencia |
| `astra-bot bench` | la velocidad de las capturas |
| `astra-bot check [--strict]` | el manifiesto; con `--strict`, las comprobaciones del código que se usan para el catálogo |
| `astra-bot pack` | compilar el `.astrabot` para una solicitud |
| `astra-bot mcp [--bot folder]` | el servidor MCP para modelos de IA |
| `astra-bot info` | versión, adb, la clave de prueba |

## Grabaciones y ejecución sin teléfono

Una grabación es una carpeta con fotogramas PNG y `frames.jsonl`. `replay` le da al bot un fotograma tras otro y
escribe los toques en `actions-<time>.jsonl` junto a los fotogramas (qué acción, en qué fotograma). Eso hace fácil:

- depurar la visión sobre un mismo conjunto de pantallas;
- comprobar que un cambio no ha roto el bot (compara `actions-*.jsonl` antes y después);
- trabajar sin tener un teléfono a mano.

`--loop` reproduce la grabación una y otra vez. Cuando se acaban los fotogramas, el bot se para con normalidad (`replay_end`).

## MCP

MCP permite que un modelo de IA (Claude Desktop, Claude Code, Codex, Cursor y otros) trabaje en el teléfono y en el bot
contigo: mirar la pantalla, cortar plantillas, escribir y arreglar el código del bot, ejecutarlo y leer el registro.

```powershell
claude mcp add astra-bot -- astra-bot mcp --bot D:\bots\coin-farm
```

Claude Desktop y otros clientes stdio: el comando `astra-bot mcp` sin argumentos. Si **Astra Qt está
en marcha**, el servidor la encuentra por su cuenta (el archivo `%LOCALAPPDATA%\AstraQt\mcp.json`) y trabaja a través de ella:
fotogramas rápidos, el teléfono de esa sesión, su licencia y sus ventanas de confirmación. Si no, a través de ADB,
como antes. Mientras el enlace con Astra Qt está vivo, el SDK no envía `adb input` a su teléfono (una entrada doble
rompe los toques).

### Herramientas

| Grupo | Herramientas | Qué hacen |
|---|---|---|
| Generales | `astra_status` | Python, bibliotecas, adb, teléfonos, Astra Qt, la carpeta del bot, el bot en marcha, una pista |
| | `docs_read(topic)` | un documento de la guía: quickstart, manifest, api, tools, rules, errors, protocol, … |
| Teléfono | `phone_screenshot` | una captura de pantalla (JPEG de 1024 px + el tamaño completo del fotograma en el texto) |
| | `phone_tap`, `phone_swipe`, `phone_key`, `phone_text` | toques, deslizamientos, botones del sistema, escritura de texto |
| Visión | `cv_crop` | cortar una plantilla, comprobar que es única, anotar el tamaño base del fotograma |
| | `cv_find` | buscar una plantilla: las coincidencias, la mejor puntuación, una imagen con recuadros |
| | `cv_color` | el color de un punto (B, G, R y hex) |
| Proyecto | `bot_create`, `bot_add`, `bot_list` | crear un bot en la carpeta de bots, añadir una carpeta, listar los bots |
| | `bot_files`, `bot_read`, `bot_write`, `bot_edit`, `bot_undo` | los archivos del bot (el historial de cambios está en `.astra-history/`) |
| | `bot_check` | el manifiesto y el código |
| Ejecución | `bot_start`, `bot_stop`, `bot_reload` | arrancar, parar, reiniciar tras un cambio |
| | `bot_status`, `bot_logs`, `bot_frame` | el estado (con el final de stderr tras una caída), el registro según el cursor `since`, el fotograma del bot |
| | `bot_settings` | sin `values` — los valores y el esquema, con `values` — cambiarlos (el resto se conserva) |

Los nombres antiguos `screenshot`, `tap`, `swipe`, `key`, `crop_template`, `find_template`, `devices` siguen funcionando como
alias de los nuevos.

### Reglas para las llamadas

- **Las coordenadas son fracciones de 0 a 1** del ancho y el alto de la pantalla (el centro es `0.5, 0.5`); los números
  enteros `0` y `1` también son fracciones. Píxeles solo con `"units": "px"`. Las regiones son `[x, y, w, h]` en fracciones.
- **Un bot se nombra por su `id`** del manifiesto; la carpeta solo hace falta en `bot_create` y `bot_add`.
- **Los errores** llegan como `{code, message, hint, next}`: ver [08-errors.md](08-errors.md).
- Los archivos del bot solo se pueden editar dentro de su propia carpeta y solo con las extensiones
  `.py .json .md .txt .toml .yaml .yml .ini .cfg`, hasta 256 KB; antes de cada escritura la versión anterior va
  a `.astra-history/` (`bot_undo` la devuelve).

El orden de trabajo que el servidor le propone al modelo por su cuenta (`instructions`, los prompts `new_bot` y `fix_bot`):

```
astra_status → bot_create → phone_screenshot → cv_crop → cv_find → bot_write/bot_edit
             → bot_start  → bot_logs(since)  → bot_edit → bot_reload
```

La documentación y los ejemplos viven dentro del servidor: los recursos `astra://docs/<topic>` y
`astra://examples/<name>/<file>` (y el mismo texto a través de `docs_read`).
La guía en inglés también está ahí: `docs_read(topic, lang="en")` o los recursos `astra://docs/en/<topic>`
(los prompts `new_bot` y `fix_bot` admiten el mismo `lang`).

Una tarea de ejemplo para el modelo: «Haz un bot que recoja la recompensa diaria: toma una captura de pantalla, corta el botón,
termina main.py, ejecútalo y comprueba el registro».

En Astra Qt estas mismas herramientas vivirán en su propio servidor MCP (Configuración → MCP); los conjuntos todavía difieren.

## El registro detallado

`astra-bot run -v` muestra `print()` y todo lo que el bot escribe en stderr. La variable `ASTRA_BOT_DEBUG=1`
activa el nivel `debug` de `self.log`.
