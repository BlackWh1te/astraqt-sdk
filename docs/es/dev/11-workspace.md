# El espacio de trabajo: héroes, la cola, historial, grabaciones

Necesitas **Astra Qt 1.5.0** y el **SDK 1.3.0**. Tú describes el bot con datos en `astra-bot.json`, y el usuario lo maneja
dentro de Astra Qt: un bot no tiene ventana propia, ni página web, ni servidor. Las reglas exactas del protocolo están en
[WORKSPACE.md](../../en/WORKSPACE.md), y un ejemplo listo es `examples/workspace-demo`.

## Qué recibe el usuario

| Pestaña | De dónde sale |
|---|---|
| Resumen | la tiene todo el mundo: el progreso, los fotogramas, la latencia, la vista previa con tus áreas, los campos de `status_fields` |
| Héroes (o el nombre que tú le pongas) | `workspace.collections` + `self.collections[...].update()` |
| Cola | `workspace.series` + `self.series` |
| Ajustes | `settings`, la tiene todo el mundo |
| Imágenes | `icon`, `cover`, las imágenes de los héroes y de los modos; el usuario puede reemplazar cualquiera de ellas |
| Historial | las sesiones las tiene todo el mundo, las partidas salen de `self.series` |
| Registro, Grabaciones | las tiene todo el mundo, no hace falta código |

## El bot más corto con una cola

```python
from astra_bot import Bot, run

class Arena(Bot):
    def loop(self):
        job = self.series.next()              # espera mientras está en pausa; None — el objetivo está cumplido o la cola se acabó
        if job is None:
            return False
        self.open_hero(job.hero)              # tu código: elige job.hero y el modo job.mode
        self.find_match()                     # la búsqueda; si se canceló, basta con volver, la partida no ha empezado
        with self.series.match(job, id=self.read_match_id()) as match:
            while (result := self.see_result()) is None:
                self.play_step(job)
            match.result(result, trophies=self.see_trophies())

if __name__ == "__main__":
    run(Arena)
```

```json
"workspace": {
  "version": 1,
  "collections": [ { "id": "heroes", "title": "Héroes", "singular": "héroe", "source": "data/heroes.json",
    "fields": [ { "key": "level", "label": "Nivel", "type": "int", "role": "level" },
                { "key": "trophies", "label": "Trofeos", "type": "int", "role": "trophies" } ] } ],
  "series": { "collection": "heroes", "goals": ["matches", "wins", "trophies", "time"] }
}
```

## El programa cuenta las partidas

- `self.series.next()` — «a quién le toca jugar». Comprueba el objetivo, la cola, la pausa tras la partida y la revisión.
- `with self.series.match(job, id=...)` — el principio y el final de una partida. El `id` tiene que ser propio de cada partida: el
  número del combate que da el juego, o `ejecución-número`. Sin un `id` el SDK se inventa uno, pero entonces esa partida concreta no se
  puede continuar después de que el bot se caiga.
- `match.result("win" | "loss" | "draw" | "unknown", trophies=8)`. La pantalla de resultado se ve durante muchos fotogramas: envíalo tantas
  veces como quieras, cuenta una sola vez. Si no lo reconociste, di `"unknown"` con honestidad: la serie se para y el usuario fija el resultado él mismo.
- `match.result(...)` y `report(...)` devuelven la respuesta del programa: `counted`, `duplicate`, `conflict` (ya hay otro resultado
  registrado), `goal_reached`, `hold`, `progress`.
- `match.cancel("device_lost")` — la partida se fue al traste y no cuenta. Si sales del `with` por un error o por «Detener», el SDK la cancela por su cuenta.
- Salir del `with` sin resultado y sin cancelar es lo mismo que `"unknown"`.
- `self.series.report(id, result)` — enviar un resultado más tarde, para una partida que se interrumpió en la ejecución anterior, por ejemplo
  (`self.series.open_match`).

## Héroes

```python
self.collections["heroes"].update({"ember": {"level": 9, "trophies": 512}}, source="screen")
```

Envía solo lo que hayas leído. Un campo del que no se sabe nada el programa lo muestra como una raya, no como un cero. El número de partidas
y el porcentaje de victorias los cuenta el programa a partir del historial.

## Perfiles de comportamiento

```python
class Arena(Bot):
    profiles = {"calm": CalmStyle, "bold": BoldStyle}   # clases normales del bot
    def play_step(self, job):
        self.behaviour().step(self)                     # el objeto del perfil elegido para esta partida
```

El objeto se crea una vez por ejecución: `CalmStyle()`, o `CalmStyle(bot)` si el constructor necesita el bot. En el manifiesto
`workspace.profiles` lleva los mismos `id`. El programa solo pasa el `id`: no se puede usar para cargar o ejecutar
código ajeno.

## Áreas de reconocimiento y acciones

```python
self.regions([{"label": "pelota", "x": .41, "y": .30, "w": .05, "h": .08, "score": .93}])   # se ve en «Resumen»

def on_action(self, action):                 # un botón de workspace.actions
    if action.id == "scan_heroes":
        return f"Héroes leídos: {self.scan()}"   # el usuario verá este texto
```

Los recuadros desaparecen solos al cabo de 1,5 s (`ttl_ms`). `regions()` devuelve `False` cuando este conjunto se omitió: demasiados por segundo.

## Dos dedos a la vez

```python
with self.device.finger(0, (0.2, 0.75)) as move, self.device.finger(1, (0.85, 0.75)) as aim:
    move.move((0.25, 0.70))
    aim.move((0.80, 0.60))
```

Salir del `with` suelta el dedo incluso si hay un error, y en una pausa, con «Detener» y cuando se pierde el dispositivo lo hace el propio
programa. Una pausa en medio: el SDK espera y vuelve a poner el dedo con el siguiente `move`. Necesitas un teléfono o un emulador
abierto en Astra Qt, o la pantalla demo; por ADB a secas solo funciona un dedo. Movimientos: hasta 120 por segundo entre todos.

Si otra aplicación tapa el juego (una llamada, una notificación), el SDK espera a que vuelva y no pulsa nada.

Los fotogramas y los dedos pueden vivir en hilos distintos: un fotograma lento no retiene los toques.

## Más de cuatro fotogramas por segundo

`"screen": { "max_fps": 15 }` en el manifiesto, hasta 30. Pide tantos como puedas procesar. La velocidad real y la latencia se
ven en «Resumen». Con la pantalla quieta el teléfono no envía fotogramas nuevos: el último fotograma llega de 150 a 500 ms más tarde.

## Sin teléfono: la pantalla demo

Elige el dispositivo «Pantalla demo» o ejecuta `astra-bot run . --demo --goal matches:10`. Con un escenario propio
(`workspace.demo`) es un juego sencillo: pantallas, botones, sticks, resultados de partida. Comprueba en él todo lo que es difícil de pillar
en vivo: `"results": ["win", "unknown", "lost", "cancel"]`, los botones «Minimizar el juego» y «Desconectar», los tamaños 1600×900, 1600×896, 1920×1080.

## Una red neuronal en tu propio .venv

Astra Qt arranca el bot desde el `.venv` de su carpeta cuando lo hay. El Python incorporado (3.12, numpy, OpenCV, el SDK) entonces no participa.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install astraqt-sdk onnxruntime-directml
```

| Python | onnxruntime-directml |
|---|---|
| 3.11, 3.12, 3.13, 3.14 | 1.24.4 |
| 3.10 | 1.23.0 |

- Instala **solo un** paquete: `onnxruntime-directml` y `onnxruntime` se sobrescriben entre sí. La CPU está en los dos.
- `import onnxruntime` antes que `numpy`, `cv2` y `astra_bot`: la biblioteca busca su propia `DirectML.dll` junto a ella.
- DirectML necesita `enable_mem_pattern = False` y el modo secuencial.
- La alternativa es el mismo código con otro proveedor:

```python
import onnxruntime as ort

def session(path):
    options = ort.SessionOptions()
    options.enable_mem_pattern = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    for providers in (["DmlExecutionProvider", "CPUExecutionProvider"], ["CPUExecutionProvider"]):
        try:
            return ort.InferenceSession(path, options, providers=providers)
        except Exception:                      # no hay tarjeta gráfica con DirectX 12, o la memoria está ocupada
            continue
    raise RuntimeError("el modelo no se cargó ni en la tarjeta gráfica ni en el procesador")
```

Carga el modelo en `on_start`: el bot tiene 20 segundos para el `ready`, así que no a nivel de módulo. Un `.venv` no vale para el
catálogo: los bots verificados se ejecutan con el Python incorporado, así que acuerda las bibliotecas con nosotros de antemano.

## Dónde viven los datos

- `self.data_dir` — la carpeta del bot, escribe en ella lo que quieras.
- El historial, la cola, las imágenes reemplazadas, el registro y la lista de grabaciones pertenecen al programa y viven aparte; el bot
  no los ve. Una actualización del bot no los toca. Nada de eso se envía a ningún sitio.
- Los valores `secret` se guardan cifrados, y el registro muestra `•••` en su lugar.
