# Publicación en el catálogo

## 1. Preparación

```powershell
astra-bot check --strict        # no debe haber errores; explica las advertencias en la solicitud
astra-bot pack                  # dist\<id>-<version>.astrabot
```

Lo que tiene que haber en la carpeta:

- todo el código fuente (no aceptamos un exe o una dll sin fuentes: el exe lo compilamos nosotros);
- `README.md`: qué hace el bot, en qué juego, desde qué pantalla hay que arrancarlo, qué significan los ajustes;
- las plantillas y todos los archivos que el bot lee;
- `requirements.txt`, si necesitas bibliotecas aparte de numpy, opencv y cryptography.

## 2. Qué ha cambiado: historial de versiones

El campo `changelog` de `astra-bot.json`: una entrada por versión, la más nueva primero. El campo es
opcional: sin él el bot se ejecuta, se comprueba y se empaqueta igual.

```json
"changelog": [
  { "version": "1.2.0", "date": "2026-12-26",
    "ru": ["Бот сам забирает награды", "Меньше промахов на 2400×1080"],
    "en": ["The bot collects rewards by itself", "Fewer misses at 2400×1080"] },
  { "version": "1.1.0", "date": "2026-12-10",
    "ru": ["Новый режим «Ежедневки»"],
    "en": ["New mode: dailies"] }
]
```

Una entrada lleva `version` igual que en el manifiesto, `date` con la forma `2026-12-26` (puedes omitirla) y las líneas por
idioma: `ru`, `en`, `de`, `es`, `pt_BR`. Basta con el ruso o el inglés: un jugador con otro idioma verá ese.
Hasta 20 líneas, cada una de hasta 300 caracteres.

El jugador lee estas líneas antes de actualizar el bot, y en la ficha del bot, bajo «Novedades».
Si mantienes un `changelog`, `astra-bot check` te recuerda la entrada de la versión actual y
`astra-bot pack` la pone en la ficha del catálogo. Conserva las entradas antiguas en la lista: un jugador que
lleva tiempo sin actualizar ve los cambios de todas las versiones posteriores a la suya.

Cómo escribirlas:

- qué ha cambiado para el jugador, no los nombres de archivos, funciones y bibliotecas;
- una línea por cambio, una frase corta;
- nombra una corrección de forma que quede claro qué ha dejado de molestar.

## 3. La solicitud en el sitio web

Rellena la [solicitud](https://astraqt.tech/en/developers/submit) en el sitio web de Astra Qt (hace falta una cuenta). Puedes enviar las fuentes:

- como enlace a un repositorio público de GitHub, con una rama o una etiqueta;
- como enlace a un archivo comprimido en la nube: Google Drive, Yandex Disk y otros (acceso «por enlace»), también si el proyecto es privado.

En la solicitud: la descripción para el catálogo, de 2 a 5 capturas de pantalla, las condiciones (gratis o de pago), un contacto para localizarte.

## 4. La revisión

Descargamos las fuentes en un entorno aislado, ejecutamos `astra-bot check --strict`, leemos el código, comprobamos cómo
funciona en dispositivos y compilamos el exe. La respuesta llega a la página
de soporte del sitio web y también a Telegram, si está vinculado a tu cuenta: qué cambiar, que el bot está aprobado o por
qué se ha rechazado.

## 5. Actualizaciones

Una versión nueva es una solicitud nueva con el mismo `id`, una `version` mayor y, si quieres, una nueva entrada en el `changelog`.
Una vez pasada la revisión, el jugador recibe la actualización solo: las actualizaciones automáticas están activadas por defecto.
También puede lanzarla a mano, con el botón «Actualizar» del catálogo o en la pregunta previa al arranque,
donde ve qué cambió en cada versión entre la suya y la nueva.

## Qué acelera la revisión

- solo los permisos que de verdad necesitas;
- código claro, sin ofuscación y sin descargar código de internet;
- un README con los pasos para arrancar el bot;
- una grabación (`astra-bot record`) de las pantallas en las que trabaja el bot: la usaremos para ejecutarlo.
