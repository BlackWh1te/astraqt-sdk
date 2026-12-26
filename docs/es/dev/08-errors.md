# Errores de las herramientas (MCP)

Toda llamada fallida a una herramienta de `astra-bot mcp` responde igual: `isError: true`, y el mismísimo JSON en
`structuredContent` y en el texto.

```json
{
  "code": "edit_not_unique",
  "message": "Ese fragmento aparece 3 veces en main.py.",
  "hint": "Toma un fragmento más grande para que sea el único, o pasa replace_all: true.",
  "next": "bot_read"
}
```

- `code` — para el programa y el modelo de IA, siempre en letras latinas;
- `message` — qué ha pasado, en palabras llanas;
- `hint` — qué hacer;
- `next` — qué herramienta llamar después (vacío cuando es una persona quien decide lo que viene luego).

A veces hay campos extra junto a ellos, por ejemplo `problems`: la lista de problemas del manifiesto.

Los códigos vienen del protocolo de bots (`docs/en/PROTOCOL.md`) más los códigos de las propias herramientas. La tabla
en el código es `sdk/python/astra_bot/mcp_errors.py` (`CODES`).

## Códigos del protocolo

| `code` | Qué significa | Qué hacer | `next` |
|---|---|---|---|
| `bad_params` | los parámetros de la llamada son incorrectos | comprueba los nombres y los valores: las coordenadas son fracciones de 0 a 1, una región es `[x, y, w, h]`, el tiempo va en ms | `docs_read` |
| `unknown_method` | no existe esa herramienta | toma el nombre de la lista de herramientas | — |
| `unsupported` | esta entrada no puede hacer eso | haz lo mismo con otra herramienta, o a mano en Astra Qt | `astra_status` |
| `not_permitted` | no hay permiso para la acción | añade el permiso a `astra-bot.json`, una persona lo confirmará en Astra Qt | `bot_read` |
| `paused` | el teléfono está en manos de la persona | espera y vuelve a intentarlo | `astra_status` |
| `not_foreground` | el juego del bot no está en la pantalla | abre el juego en el teléfono | `phone_screenshot` |
| `rate_limited` | demasiadas acciones seguidas | haz una pausa, llámala con menos frecuencia | — |
| `device_lost` | el teléfono se desconectó | comprueba el cable y la depuración por USB | `astra_status` |
| `timeout` | el dispositivo (o Astra Qt) no respondió a tiempo | repite la llamada | `astra_status` |
| `internal` | un error dentro de Astra | repítelo; si sigue pasando, enséñale el texto al propietario | — |

## Códigos de las herramientas

| `code` | Qué significa | Qué hacer | `next` |
|---|---|---|---|
| `needs_plan` | hace falta otro plan de Astra: el MCP de Astra Qt necesita una suscripción Basic, y los toques en el teléfono hechos por la IA necesitan Pro | el plan lo cambia una persona, no la IA; sin Pro deja que sea el bot quien maneje el teléfono (`bot_start`) | `astra_status` |
| `needs_consent` | una persona tiene que permitirlo en la ventana de Astra Qt | pide a la persona que pulse «Permitir» y vuelve a intentarlo | `astra_status` |
| `phone_busy` | el teléfono ya lo maneja Astra Qt o un bot | trabaja a través de Astra Qt; un bot se puede parar con `bot_stop` | `astra_status` |
| `no_python` | no se encontró un Python adecuado para el bot | hace falta Python 3.10+; Astra Qt lleva uno incorporado | `astra_status` |
| `sdk_missing` | este Python no tiene la biblioteca `astra_bot` | `pip install astraqt-sdk`, o arráncalo desde Astra Qt | `astra_status` |
| `bot_not_found` | no hay ningún bot con ese `id` | toma el `id` de la lista de bots | `bot_list` |
| `bad_manifest` | `astra-bot.json` tiene errores | corrige los problemas que se listan en el campo `problems` | `bot_read` |
| `limit_reached` | al plan no le quedan sitios para bots de prueba | para o quita otro bot en Astra Qt | `bot_list` |
| `not_running` | el bot no está en marcha | arráncalo con `bot_start` | `bot_start` |
| `no_device` | el teléfono no está conectado | conecta un teléfono con la depuración por USB, o arranca Astra Qt | `astra_status` |
| `no_screenshot` | todavía no hay ninguna captura de pantalla | toma una captura de pantalla | `phone_screenshot` |
| `file_not_allowed` | este archivo no se debe tocar | solo archivos dentro de la carpeta del bot: `.py .json .md .txt .toml .yaml .yml .ini .cfg`, hasta 256 KB | `bot_files` |
| `edit_not_found` | no hay ese fragmento de texto en el archivo | lee el archivo y copia el fragmento palabra por palabra, con la indentación | `bot_read` |
| `edit_not_unique` | el fragmento aparece varias veces | toma un fragmento más grande, o `replace_all: true` | `bot_read` |

## Casos habituales

| Qué ves | Por qué | Qué hacer |
|---|---|---|
| `bot_logs` muestra `ModuleNotFoundError: cv2` | el bot tiene su propio Python sin OpenCV | `pip install astraqt-sdk` en su `.venv`, o arráncalo desde Astra Qt (el Python incorporado) |
| `phone_tap` responde `bad_params` sobre las fracciones | la coordenada lleva píxeles en lugar de fracciones | fracciones de 0 a 1 o `"units": "px"` |
| `phone_text` responde `phone_busy` mientras Astra Qt está en marcha | el texto no se puede enviar por ADB a un teléfono que está abierto en Astra Qt (rompe los toques) | escribe el texto a mano en Astra Qt |
| `cv_find` no encontró nada y la puntuación es 0.7 | la plantilla se cortó de un fotograma de otro tamaño | comprueba `screen.base_width/base_height`, o vuelve a cortar la plantilla con `cv_crop` |
| `bot_start` responde `needs_consent` | la primera ejecución de un bot de prueba la confirma una persona | pulsa «Permitir» en Astra Qt |
