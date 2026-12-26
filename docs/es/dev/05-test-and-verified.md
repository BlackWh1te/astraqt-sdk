# Bots de prueba y verificados

| | De prueba | Verificado |
|---|---|---|
| Cómo aparece | «Bots → Mis bots → + Añadir bot» | desde el catálogo de Astra, tras la revisión |
| Quién puede ejecutarlo | solo quien lo añadió, en este PC | todo el que tenga acceso al bot en el catálogo |
| Licencia | una de prueba, hecha en tu PC, sin el servidor de Astra | desde el servidor de Astra |
| Dispositivos a la vez | 1 | tantos como permitan las condiciones del bot |
| En el programa | el distintivo «PRUEBA», una advertencia antes de la primera ejecución | la marca «Verificado por Astra» |
| Se puede vender | no | sí |

## Cuántos bots de prueba

| Plan | Bots de prueba |
|---|---|
| sin suscripción | los bots de prueba no se ejecutan |
| Basic | 1 |
| Plus | 2 |
| Pro | 3 |
| Max | 5 |

Un bot de prueba está atado a tu cuenta y a tu PC. En otro PC tienes que añadirlo de nuevo, y allí ocupará un
sitio del límite. `astra-bot run` no comprueba el plan: es una herramienta de desarrollo.

## La licencia en el código

No hay nada que hacer: el SDK recibe y comprueba la licencia por su cuenta. Sin una licencia válida el bot se para
con el código de salida 2 (`no_licence`). Para comprobar ese comportamiento: `astra-bot run --no-ticket`.

La compilación verificada la hacemos nosotros a partir de tus fuentes. Solo acepta licencias del servidor de Astra, así que
no se puede arrancar como bot de prueba para saltarse las condiciones del catálogo.
