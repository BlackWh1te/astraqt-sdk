# Pasar al SDK 1.3.0

## Desde el SDK 1.2.0

No tienes que cambiar el código: un bot sin el campo `workspace` funciona como antes. Comprueba estos puntos.

| Antes | Ahora |
|---|---|
| `device.touch` respondía `unsupported` | funciona: 10 dedos en un teléfono en Astra Qt y en la pantalla demo, 1 por ADB |
| hasta 40 ajustes | hasta 120; por encima de 40, pon `"min_host": "1.5.0"` |
| las plantillas crecían con el lado largo de la pantalla | crecen con el lado corto, como la interfaz del propio juego; si no se encuentra nada, también se prueba la forma antigua |
| los toques funcionaban en `on_stop` | siguen funcionando mientras el bot no tenga `workspace`. Con `workspace`, «Detener» cierra la entrada al momento y `on_stop` se queda para guardar los datos |

El paquete ahora se llama `astraqt-sdk`; en el código se sigue escribiendo `from astra_bot import ...` y el comando sigue siendo `astra-bot`.
Quita primero el antiguo: los dos ponen sus archivos en la misma carpeta, y quitar el antiguo después rompe el nuevo.

```powershell
pip uninstall astra-bot
pip install astraqt-sdk
```

El orden del cambio: el SDK nuevo → `astra-bot check .` → añadir `workspace` → comprobarlo
en la pantalla demo → comprobarlo en un teléfono. Pon `"min_host": "1.5.0"` si el bot no tiene sentido sin las pestañas nuevas.

Astra Qt 1.4.2 y anteriores no conocen ni `workspace` ni `min_host`: arrancan el bot. Así que compruébalo también en el bot (un ejemplo para un bot con cola, `workspace.series`):

```python
def on_start(self):
    if not self.series.available:
        self.log.error("Hace falta Astra Qt 1.5.0 o posterior")
        self.stop()
```

## Desde un controlador externo (tu propia ventana o un panel web)

| En el controlador | En Astra Qt |
|---|---|
| una página web con los botones «Iniciar» y «Detener» | la cabecera del espacio de trabajo, no hace falta código |
| una lista de personajes y sus retratos | `workspace.collections`, las imágenes en el paquete; el usuario puede reemplazarlas por las suyas |
| contadores de victorias y derrotas | quítalos: con `self.series` el programa lleva la cuenta |
| un archivo con las estadísticas | «Historial» → «Importar…»: un JSON con una lista de `matches` (`id`, `result`, `hero`, `started_at`); volver a importarlo no crea duplicados |
| ajustes en un archivo propio | `settings` con `group`, `unit`, `depends_on`, `scopes` |
| una elección de estrategia | `workspace.profiles` + `profiles = {...}` en la clase del bot |
| tu propio ADB y `minitouch` | `self.device.finger()`, el permiso `adb` no hace falta |
| grabación de pantalla | la pestaña «Grabaciones», no hace falta código |
| captura de ventana o scrcpy | `self.device.frame()`, `screen.max_fps` hasta 30 |
| un registro en un archivo | `self.log` |

Lo que todavía no hay:

- pestañas propias con la disposición que quieras: solo las colecciones, los campos, las imágenes y los botones del esquema;
- más de 30 fotogramas por segundo, y fotogramas directamente en la memoria de la tarjeta gráfica;
- el sonido del juego, el portapapeles, las macros y las preguntas a la IA desde el bot;
- varios dispositivos para un mismo bot de prueba;
- una grabación con una precisión mejor que 2 segundos: si otra aplicación tapa el juego y se va antes de 2 s, esos fotogramas pueden acabar en el vídeo;
- varios dedos por ADB a secas;
- trabajar en segundo plano con Astra Qt cerrada.
