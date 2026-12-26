# Reglas

Estas reglas se comprueban al publicar. Un bot de prueba es tu propio código en tu propio PC, pero es mejor
seguir las reglas desde el principio: si no, el bot no se aceptará en el catálogo.

## No se permite

- Leer o cambiar la memoria de procesos, inyectarse en juegos y aplicaciones (inyección, hooks), saltarse
  los anticheats y las protecciones de los juegos.
- Dar una ventaja injusta sobre otros jugadores en un modo competitivo: apuntado automático, resaltado de rivales,
  antirretroceso y cosas así. Un bot que juega toda la partida por el usuario contra otras personas (cartas, juegos de mesa) sí se
  acepta: su ficha avisa de que el juego puede bloquear la cuenta.
- Hacer compras con dinero real, confirmar pagos, gastar moneda premium sin que el usuario lo haya
  activado de forma explícita.
- Escribir a otros jugadores en nombre del usuario, enviar spam.
- Leer contraseñas, cookies o archivos del usuario fuera de la carpeta del bot; enviar los datos del usuario a ningún sitio
  sin que lo sepa.
- Descargar y ejecutar código de internet, ocultar el código (ofuscación, fragmentos cifrados).
- Interceptar el teclado y el ratón del PC (el bot tiene un teléfono: trabaja con eso).

## Hace falta

- Hacer solo lo que dicen la descripción y el README.
- Tomar solo los permisos que necesitas; explicar `adb` y `network` en la solicitud.
- Pararse como es debido: `self.sleep` en lugar de `time.sleep`, nada de bucles infinitos sin pausas.
- Recordar que la automatización puede infringir las reglas de un juego concreto. La responsabilidad por usar un bot es
  de la persona que lo usa, pero no publicamos bots que perjudiquen a otros jugadores.
