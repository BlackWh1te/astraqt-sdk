# Bots para Astra Qt — guía del desarrollador

English: [English version](../../en/dev/README.md)

Astra Qt es un programa para jugar en el PC a los juegos del teléfono, y también es un **kit de herramientas para
desarrolladores de bots**. Todo lo que el programa sabe hacer (vídeo rápido de la pantalla, toques, perfiles de teclas,
grabación, tus propios paneles) está abierto a tu bot a través del motor. Tú solo escribes la lógica: qué buscar en la
pantalla y dónde tocar.

## Por dónde empezar

1. [Inicio rápido](01-quickstart.md) — tu primer bot en 10 minutos.
2. [El manifiesto astra-bot.json](02-manifest.md) — nombre, ajustes, modos, permisos.
3. [API del bot](03-api.md) — `self.device`, `vision`, `self.app`, estado, eventos, parada.
4. [Herramientas](04-tools.md) — capturas, plantillas, grabaciones, ejecución sin teléfono, MCP para modelos de IA.
5. [Bots de prueba y verificados](05-test-and-verified.md) — licencias, límites del plan.
6. [Publicación](06-publishing.md) — cómo entrar en el catálogo y ganar dinero.
7. [Reglas](07-rules.md) — qué se permite y qué no.
8. [Errores de las herramientas](08-errors.md) — códigos de error de MCP: qué significan y qué hacer.
9. [Paneles del bot](09-ui.md) — tu propia ventana con interruptores y un registro dentro de Astra Qt, y figuras de depuración.
10. [La suscripción del jugador](10-plan-and-hours.md) — plan, horas y niveles: qué dar en Basic, Plus, Pro y Max.
11. [El espacio de trabajo](11-workspace.md) — héroes, la cola, objetivos, historial, dos dedos, la pantalla demo, una red neuronal en un `.venv`.
12. [Pasar al SDK 1.3.0](12-migration-1.3.md) — desde el SDK antiguo y desde tu propio controlador.
13. [Un bot para cualquier pantalla](13-any-screen.md) — `self.screen`: las coordenadas de tu teléfono en la pantalla de cualquier jugador.

Si haces tu propio juego, existe [Astra Game Bridge](../../en/GAME_BRIDGE.md): el bot recibe el estado del mundo
directamente desde el juego. El protocolo para bots escritos en otros lenguajes es [PROTOCOL.md](../../en/PROTOCOL.md) y
[WORKSPACE.md](../../en/WORKSPACE.md).

## Cómo funciona

```
 Tu bot (Python + SDK)  ⇄  Astra Qt (o astra-bot run)  ⇄  teléfono / emulador
       lógica              fotogramas, toques, licencia,     juego
                           ajustes, registro, estado
```

Un bot es un proceso aparte. Astra Qt lo arranca, le da los fotogramas de la pantalla y ejecuta los toques, muestra el
formulario de ajustes, el registro y el estado, y para el bot cuando se pulsa el botón. El bot nunca ve tus
contraseñas ni tus tokens de Astra.

## Estado actual

| Parte | Listo |
|---|---|
| SDK `astra_bot`, CLI `astra-bot`, ejecución a través de ADB, grabaciones, MCP | sí |
| La página «Bots» en Astra Qt (bots de prueba y verificados) | sí, Astra Qt 1.3.0 y posteriores; los paneles del bot, 1.3.1 y posteriores; el espacio de trabajo, 1.5.0 |
| El catálogo dentro de Astra Qt | sí, Astra Qt 1.4.2 y posteriores |
| [Las solicitudes en el sitio web](https://astraqt.tech/en/developers/submit) | sí |

También puedes desarrollar y comprobar un bot sin Astra Qt, con `astra-bot run`: se comporta exactamente como
Astra Qt (el mismo protocolo, la misma licencia de prueba, las mismas comprobaciones de los toques).
