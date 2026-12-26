# El manifiesto astra-bot.json

Un archivo en la raíz de la carpeta del bot. Con él Astra Qt muestra la ficha del bot, dibuja el formulario de ajustes,
pide los permisos y arranca el proceso. Compruébalo con `astra-bot check`.

```json
{
  "format": "astra-bot",
  "format_version": 1,
  "id": "nick.coin-farm",
  "name": "Coin Farm",
  "version": "1.2.0",
  "author": { "name": "nick", "contact": "@nick" },
  "description": "Recoge monedas en el modo carrera.",
  "game": { "title": "Juego de ejemplo", "packages": ["com.example.game"], "require_foreground": true },
  "entry": { "python": "main.py" },
  "sdk": ">=1.0",
  "permissions": ["app.macros"],
  "screen": { "base_width": 2340, "base_height": 1080, "orientation": "landscape" },
  "modes": [
    { "id": "run", "title": "Carrera", "sub": "Corre y recoge monedas" },
    { "id": "daily", "title": "Diarias", "sub": "Recoge las recompensas y sale" }
  ],
  "settings": [
    { "key": "rounds", "type": "int", "label": "Carreras", "default": 10, "min": 1, "max": 500 },
    { "key": "delay", "type": "float", "label": "Pausa, s", "default": 0.8, "min": 0.1, "max": 10 },
    { "key": "boost", "type": "bool", "label": "Usar el impulso", "default": false },
    { "key": "route", "type": "choice", "label": "Ruta", "default": "left",
      "options": [{ "value": "left", "label": "Izquierda" }, { "value": "right", "label": "Derecha" }] },
    { "key": "note", "type": "text", "label": "Nota", "default": "", "max_length": 40 }
  ],
  "status_fields": [ { "key": "coins", "label": "Monedas" }, { "key": "runs", "label": "Carreras" } ],
  "changelog": [
    { "version": "1.2.0", "date": "2026-12-26", "ru": ["Бот сам забирает награды"],
      "en": ["The bot collects rewards by itself"] }
  ]
}
```

## Campos

| Campo | Obligatorio | Descripción |
|---|---|---|
| `format`, `format_version` | sí | `"astra-bot"` y `1` |
| `id` | sí | de 3 a 64 caracteres de `a-z 0-9 . - _`, mejor con la forma `autor.nombre`. No debe cambiar nunca: el catálogo, las actualizaciones y las licencias van por él |
| `name` | sí | hasta 60 caracteres |
| `version` | sí | `1.0.0`; cada nueva compilación para el catálogo necesita una versión nueva |
| `author` | sí | `{"name", "contact"}` o una cadena |
| `description` | no | hasta 500 caracteres |
| `game.packages` | no | los paquetes de Android en los que trabaja el bot |
| `game.require_foreground` | no | `true` por defecto cuando hay `packages`: Astra Qt no dejará que el bot toque mientras haya otra aplicación en la pantalla |
| `entry` | sí | `{"python": "main.py"}`; para el catálogo nosotros compilamos el exe |
| `sdk` | no | la versión del SDK con la que se comprobó el bot |
| `permissions` | no | ver abajo |
| `screen` | no | el tamaño de la captura de la que se cortaron las plantillas, la orientación y `max_fps`: cuántos fotogramas por segundo necesita el bot (de 1 a 30, 4 por defecto). Opcionales `scale` y `aspect`: [un bot para cualquier pantalla](13-any-screen.md) |
| `icon`, `cover` | no | las imágenes del bot: un archivo PNG, JPEG o WebP en la carpeta del bot |
| `min_host` | no | la Astra Qt más antigua en la que funciona el bot, `"1.5.0"` por ejemplo. Astra Qt lo comprueba a partir de la 1.5.0; la 1.4.2 y anteriores no conocen el campo y arrancan el bot |
| `access` | no | quién recibe el bot en el catálogo: `"paid"` — por plan (lo mismo que sin el campo), `"all"` — gratis para todos, sin horas: [planes y horas](10-plan-and-hours.md#de-pago-o-gratis-para-todos) |
| `layout` | no | el esquema de botones para `self.keys` y `self.mouse`, necesita el permiso `app.profile`: [teclas y ratón](03-api.md) |
| `workspace` | no | héroes, la cola, perfiles, acciones, la pantalla demo: [el espacio de trabajo](11-workspace.md) |
| `i18n` | no | las traducciones de las etiquetas: `{"en": {"Герои": "Heroes"}}` |
| `modes` | no | modos de ejecución; el primero es el predeterminado; en el código es `self.mode` |
| `settings` | no | hasta 120 ajustes (Astra Qt anterior a la 1.5.0: 40), el formulario en Astra Qt; en el código es `self.settings["key"]` |
| `status_fields` | no | etiquetas para los campos de `self.status(...)` en la ficha |
| `changelog` | no | qué cambió en cada versión, la más nueva primero: `{"version", "date", "ru": [...], "en": [...]}`. Opcional: [historial de versiones](06-publishing.md#2-qué-ha-cambiado-historial-de-versiones) |

## Ajustes

| `type` | Campos | En el código |
|---|---|---|
| `bool` | `default` | `True` / `False` |
| `int` | `default`, `min`, `max`, `step` | `int`, siempre dentro de `min..max` |
| `float` | `default`, `min`, `max`, `step` | `float` |
| `choice` | `options` (`[{value, label}]` o una lista de valores), `default` | el `value` |
| `text` | `default`, `max_length` (hasta 2000) | `str` |

Todos admiten `key` (letras latinas, dígitos, `_`), `label` (hasta 60 caracteres) y `help` (una pista, hasta
300 caracteres). Todos admiten también `group` (el grupo en el formulario), `unit` (la unidad), `depends_on` (cuándo está
disponible el ajuste), `scopes` (`hero`, `device`), `restart` (hace falta reiniciar), `secret` en `text` e `image` en las
opciones de `choice`. Los detalles: [WORKSPACE.md](../../en/WORKSPACE.md#settings-the-new-fields).
El esquema completo del archivo para tu editor: `docs/astra-bot.schema.json` (`"$schema"` al principio del manifiesto).

Los valores llegan ya comprobados: el SDK convierte el tipo y mantiene los números dentro del rango.
El usuario puede cambiar los ajustes mientras el bot está en marcha: `self.settings` se actualiza y se llama a `on_settings(changed)`.

## Permisos

| Permiso | Qué da | Qué ve el usuario |
|---|---|---|
| `app.profile` | teclas y ratón según un esquema de botones (`self.keys`, `self.mouse`, `self.app.press_key`) | la lista antes de la primera ejecución |
| `app.macros` | ejecutar las macros del usuario | — " — |
| `app.record` | grabar vídeo y repetir los últimos segundos | — " — |
| `app.ai` | preguntas sobre el fotograma a la IA propia del usuario (todavía no disponible) | que la pregunta se paga de su cuenta con el proveedor |
| `app.ui` | sus propios paneles y figuras de depuración en la ventana de Astra Qt ([paneles](09-ui.md)) | — " — |
| `files` | enviar archivos de la carpeta del bot al teléfono | — " — |
| `bridge` | conectarse al puente de tu juego | — " — |
| `adb` | la ruta de adb y el número de serie del dispositivo: el bot maneja el teléfono por su cuenta | **una advertencia** |
| `network` | acceso a internet (explica dónde y para qué durante la revisión) | — " — |

Sin el permiso el método devuelve un error `not_permitted`. Toma solo lo que necesites: cada permiso de más
retrasa la revisión para el catálogo.
