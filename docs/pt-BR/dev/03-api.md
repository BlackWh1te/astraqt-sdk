# API do bot

```python
from astra_bot import Bot, run, vision, Frame, Match, Point, CallError, Stopped
```

## Ciclo de vida

```python
class MyBot(Bot):
    def on_start(self): ...            # uma vez, antes do primeiro loop()
    def loop(self): ...                # de novo e de novo; devolva False para terminar a execução
    def on_stop(self, reason): ...     # uma vez no fim; aqui os toques funcionam enquanto o bot não tem workspace
    def on_series(self, state): ...    # a fila, a meta ou a pausa mudou (o espaço de trabalho)
    def on_action(self, action): ...   # o usuário apertou um botão de workspace.actions
    def on_clip(self, clip): ...       # uma gravação começou ou foi salva
    def on_settings(self, changed): ...# o usuário mudou as configurações com o bot rodando
    def on_ui(self, event): ...        # o usuário mexeu em algo no seu painel (self.ui)
    def on_pause(self): ...            # o usuário pegou o celular na mão
    def on_resume(self): ...           # e devolveu

if __name__ == "__main__":
    run(MyBot)
```

`reason` em `on_stop`:

| `reason` | Quando |
|---|---|
| `finished` | `loop()` devolveu False, ou `self.stop()` sem um motivo próprio |
| `user` | o usuário apertou "Parar" |
| `licence` | a licença acabou ou o programa a retirou |
| `no_hours` / `refused` / `offline` | as horas do plano acabaram / o servidor recusou / o servidor não respondeu (`NoHours`) |
| `device_lost` | o celular ou o emulador foi desconectado |
| `app_exit` | o Astra Qt está fechando |
| `host_gone` | o programa sumiu: o `stdin` do bot foi fechado |
| `stop` | o host fechou a entrada (`stopping`): um bot com `workspace` já está parando |
| `replay_end` | a gravação acabou (`astra-bot replay`) |
| `call_failed:<code>` | uma chamada ao host falhou (`CallError`), por exemplo `call_failed:timeout` |
| `error:<Exception>` | o bot quebrou |

Quando a execução nem chega a começar, `on_stop` não é chamado: `bad_manifest`, `no_hello`, `bad_protocol`,
`wrong_bot`, `bad_run_kind`, `no_licence`. Esses casos aparecem no log e no código de saída (`stopped.reason`
em docs/en/PROTOCOL.md).

`on_stop` tem 15 segundos, e `self.sleep()` ali espera no máximo 2 segundos por vez. Os toques só funcionam em bots
sem `workspace`: com um, a entrada é fechada no primeiro segundo da parada e o SDK os ignora.
Uma exceção em `on_stop` (incluindo `self.stop()`) já não quebra mais o fim da execução: o SDK escreve uma linha
no log e termina direito.

Enquanto o usuário está com o celular na mão (em pausa), os toques esperam e `self.sleep()` não termina — o bot vai
continuar do mesmo ponto. Você não precisa fazer nada a respeito.

## O que o self te dá

| | |
|---|---|
| `self.device` | a tela e a entrada |
| `self.screen` | as coordenadas e os templates do seu celular em qualquer tela ([telas](13-any-screen.md)) |
| `self.app` | as ferramentas do Astra Qt: perfis, macros, gravação, IA, HUD |
| `self.ui` | seus próprios painéis na janela do Astra Qt ([painéis](09-ui.md)) |
| `self.bridge` | a ponte para o seu jogo ([GAME_BRIDGE](../../en/GAME_BRIDGE.md)) |
| `self.settings` | as configurações (somente leitura), `self.settings["rounds"]` |
| `self.mode` | o id do modo de execução |
| `self.log` | o log: `self.log.info(...)`, `.warning`, `.error`; visível no Astra Qt |
| `self.data_dir` | uma pasta para os arquivos do bot (estado, cache), mantida entre as execuções |
| `self.manifest` | o manifesto já lido |
| `self.run_kind` | `"test"` ou `"verified"` |
| `self.stopping`, `self.paused` | flags |

## Esperar e parar

| | |
|---|---|
| `self.sleep(segundos)` | uma pausa. Use no lugar de `time.sleep`: "Parar" a interrompe na hora |
| `self.wait_until(função, timeout, interval=0.25)` | esperar até a função devolver algo verdadeiro; `True`/`False` |
| `self.wait_for(template, timeout=10, threshold=0.85, region=None)` | esperar uma imagem aparecer; `Match` ou `None` |
| `self.tap_template(template, timeout=0)` | encontrar e tocar; `True` se tocou |
| `self.stop(reason="finished")` | terminar a execução pelo código |
| `self.thread(função, *args, name=None)` | um trabalho seu em uma thread separada; devolve um `Thread` |

A parada é feita com a exceção `Stopped`: ela sai de `sleep` e dos toques quando o usuário aperta
"Parar". Como o `KeyboardInterrupt`, ela não herda de `Exception`, então um `try/except Exception` no seu
código não vai pegá-la. Não escreva um `except:` pelado, e pegue os erros do dispositivo com `except CallError`.

### Suas próprias threads

`self.thread(self.watch_chat)` inicia uma thread em segundo plano: o "Parar" passa por ela em silêncio (um `Stopped`
dentro simplesmente termina a thread), e qualquer outro erro é escrito no log com o traceback sem terminar a execução.
Os hooks (`on_settings`, `on_ui`, `on_series`, `on_action`, ...) sempre rodam na thread do `loop()`, então você não
precisa travar nada por conta própria; em uma thread de segundo plano `self.sleep()` e a entrada funcionam como sempre e
são interrompidos pelo "Parar" do mesmo jeito. `Connection.call` (qualquer chamada ao host) pode esperar até dois
timeouts seguidos: primeiro a fila de chamadas, depois a resposta em si — com `timeout=15` isso dá até 30 segundos.

## Status e histórico

```python
self.status("Rodando", coins=120, runs=3)    # a linha de estado + os campos do cartão
self.event("drop", "Caiu uma espada", rarity="epic")   # uma linha no histórico
self.counter("coins", 5)                  # um contador simples: +5, devolve o total
self.preview(image)                       # uma imagem no cartão (um quadro com as suas marcações)
```

Você pode chamar `status` com frequência: o SDK o envia no máximo 5 vezes por segundo. O `preview` não custa nada
enquanto ninguém está olhando o cartão do bot.

## O dispositivo: self.device

### Quadros

```python
frame = self.device.frame()          # Frame: frame.image (numpy BGR), frame.width, frame.height
frame = self.device.frame(max_side=960)   # menor — mais rápido de procurar
frame.pixel(100, 200)                # (B, G, R)
piece = frame.crop((x, y, w, h))     # um pedaço do quadro: as coordenadas dele começam no canto da região
frame.save("debug.png")
```

Um quadro recortado guarda `piece.origin` — o canto superior esquerdo dele em pixels do quadro inteiro — e
`piece.to_full(hit)` transforma o que foi encontrado no pedaço de volta em coordenadas do quadro inteiro. O
`vision.find` em um pedaço continua devolvendo as coordenadas daquele pedaço: `self.device.tap(piece.to_full(hit))`.

No Astra Qt um quadro chega em 1–10 ms (a transmissão da tela). Em `astra-bot run` (ADB) ele leva de 0,3 a 1,5 s
dependendo da resolução da tela: em telas grandes o SDK escolhe sozinho uma captura JPEG rápida
(`ASTRA_ADB_CAPTURE=raw` dá os pixels exatos, mas é mais lento). Para depurar a visão as gravações são mais
práticas (`astra-bot record` / `replay`).

### Coordenadas

Em todo lugar você pode passar **pixels do quadro** (números inteiros), **frações da tela** (números fracionários,
de 0 a 1), um `Point` ou um `Match`:

```python
self.device.tap(540, 1650)       # pixels do último quadro
self.device.tap(0.5, 0.85)       # frações: o meio na largura, 85% na altura
self.device.tap(match)           # o centro do template encontrado
```

### Entrada

| | |
|---|---|
| `tap(ponto)` | um toque |
| `hold(ponto, ms=600)` | um toque longo |
| `swipe(de, para, ms=300)` | um deslize |
| `touch("down"/"move"/"up", ponto, pointer=0)` | multitoque, dedos 0–9: um celular no Astra Qt e a tela demo; por ADB só o dedo 0 |
| `with finger(0, ponto) as f: f.move(ponto)` | um dedo que se solta sozinho, até em caso de erro ([dois dedos](11-workspace.md#dois-dedos-ao-mesmo-tempo)) |
| `release()` | soltar todos os dedos |
| `key("back")` / `back()` / `home()` | botões do Android: back, home, recents, enter, del, volume_up/down, power |
| `text("hello")` | digitar texto (por ADB, só letras latinas) |

### Aplicativos e o resto

| | |
|---|---|
| `foreground()` | o pacote do aplicativo que está na tela |
| `game_open()` | se o jogo do manifesto está na tela |
| `start_app()` / `stop_app()` | abrir/fechar o jogo (só os pacotes de `game.packages`) |
| `clipboard(text=None)` | a área de transferência (Astra Qt) |
| `push_file("data/save.json")` | um arquivo da pasta do bot para `/sdcard/Download` (permissão `files`) |

## Visão: vision

```python
hit = vision.find(frame, "templates/play.png", threshold=0.85, region=(0, 0.5, 1, 0.5))
hits = vision.find_all(frame, "templates/coin.png", 0.9, max_results=20)
best = vision.find_any(frame, ["templates/ok.png", "templates/ok_pressed.png"])
```

- `Match`: `x, y, w, h, score, name`, `match.center`.
- `region` é `(x, y, w, h)` em pixels ou em frações: procura só ali (mais rápido e sem falsos positivos).
  Frações são uma região em que os quatro números estão dentro de 0..1 e pelo menos um deles é fracionário:
  `(0, 0.5, 1, 0.5)` é a metade de baixo do quadro. Os quatro como inteiros são pixels: `(0, 0, 1, 1)` é uma
  área de 1×1 px. Misturar os dois é recusado (`(0, 0.5, 1920, 0.5)` é um erro).
- Um PNG transparente é comparado pela parte opaca: recorte o fundo em um editor de imagens.
- Os templates se ajustam sozinhos quando o manifesto tem `screen.base_width/base_height`. Sem isso, use `scale=0.5`.
  A escala segue o lado **curto** (o tamanho da interface do jogo segue a altura da tela): uma captura de 2400×1080
  em um quadro de 1920×1080 dá 1.0, e em 2560×1440 dá 1.333. Quando o quadro tem outra proporção
  e nada foi encontrado nessa escala, o SDK faz uma última passada com a antiga escala pelo lado comprido.
- `gray=True` procura em tons de cinza (mais rápido, não liga para a cor).

| Cor e tela | |
|---|---|
| `find_color(frame, (B,G,R), tolerance=20, region=None)` | o centro dos pixels daquela cor, ou `None` |
| `count_color(...)` | quantos pixels desses existem |
| `color_near(frame, ponto, (B,G,R), tolerance)` | a cor naquele ponto é parecida o bastante? |
| `bar_fill(frame, region, (B,G,R))` | o quanto uma barra de HP/MP está cheia: 0..1 |
| `diff(a, b, region)` / `changed(a, b)` | se a tela mudou |

No OpenCV as cores são **B, G, R**, não RGB.

Para texto, conecte qualquer biblioteca de OCR (a `rapidocr`, por exemplo).

## Ferramentas do Astra Qt: self.app

| | Permissão |
|---|---|
| `profile_keys()` | `app.profile` — os botões do perfil de controle do jogo |
| `press_key("Q")` | `app.profile` — aperta como se viesse do teclado |
| `macros()`, `run_macro(id)` | `app.macros`; ainda não disponível: o Astra Qt 1.3.1 responde `unsupported` |
| `record("save_replay", seconds=30)` | `app.record` — salva os últimos segundos de vídeo |
| `ai_ask("O que tem na tela?")` | `app.ai`; ainda não disponível: o Astra Qt 1.3.1 responde `unsupported` |
| `hud([{"kind": "box", "x":.., "y":.., "w":.., "h":.., "text": "mob"}])` | `app.ui` — formas por cima da janela do celular |
| `notify("Pronto", "100 coletadas")` | — uma notificação na bandeja |

Em `astra-bot run` todos eles (menos `notify` e `hud`) respondem `CallError("unsupported")`: teste-os no Astra Qt.

## Teclas e mouse: self.keys, self.mouse

Um bot pode jogar com os mesmos botões que uma pessoa: com teclas e movimento do mouse no lugar de coordenadas. Onde fica
cada botão na tela está escrito em um **layout**. Ele é um perfil de controle comum do Astra Qt: coloque os botões no
editor (Ctrl+Shift+K) e ponha o arquivo do perfil na pasta do bot.

```json
"permissions": ["app.profile"],
"layout": "layout.json"
```

```python
self.keys.press("Q")                    # aperta e solta
self.keys.hold("W", 1.5)                # segura por um segundo e meio
with self.keys.held("W", "Shift"):      # segura enquanto o bloco roda
    self.mouse.move(400, 0)             # e gira a câmera para a direita ao mesmo tempo
    self.mouse.click("left")            # botões do mouse: left, right, middle, back, forward
self.mouse.move(0, -150, ms=300)        # suavemente para cima em 0,3 s
```

- Sem `layout` é usado o perfil que o usuário escolheu na página “Controles”, mas só no dispositivo “Celular no Astra
  Qt”. Com um layout próprio o bot não depende do que o usuário atribuiu às teclas e funciona em qualquer dispositivo.
- `self.keys.names` — as teclas do layout e os rótulos delas, `self.keys.source` — `"bot"` ou `"user"`, `self.keys.reload()`
  lê tudo de novo.
- `mouse.move(dx, dy)`: `dx` para a direita, `dy` para baixo. A unidade é um pixel de movimento do mouse em uma janela de
  celular com 1920 pixels de largura e sensibilidade 1.0. A sensibilidade, o DPI, o tamanho da janela e se ela está ativa não
  importam: um comando é sempre o mesmo giro. Sem `ms` a velocidade é de 3750 unidades por segundo.
- Teclas e mouse são toques, então valem as mesmas regras: pausa, “Parar”, outro aplicativo na tela, o limite de 120
  movimentos por segundo. Tudo o que está segurado é solto no fim do bloco, depois de um erro e quando o bot para.
- Têm suporte: um botão simples, um toque duplo e múltiplo, um deslize, um joystick, a mira pelo mouse e uma tecla do Android (no
  celular no Astra Qt só Back e Home). A mira (`KMT_AIM`) e as macros só funcionam no perfil do usuário.
- Em um emulador por ADB existe um dedo só: uma tecla e o giro ao mesmo tempo dão `CallError("busy")`.
- Um layout não é permissão para jogar sujo: mira automática e anti-recuo em modos competitivos são proibidos pelas
  [regras](07-rules.md), e um bot desses não vai ser aceito no catálogo.

Um bot pronto é o `examples/keys-demo`, ele não precisa de celular. O antigo `self.app.press_key()` continua igual.

## Painéis: self.ui

```python
self.panel = (self.ui.panel("main", "Clicker")
              .toggle("farm", "Farm", True)
              .slider("speed", "Pausa, s", 1.0, min=0.2, max=5.0, step=0.1)
              .button("reset", "Zerar")
              .log("log", 6))
self.panel.show()                       # False — este host não desenha painéis, o bot segue em frente
self.panel.append("log", "volta 12")    # uma linha no log do painel
self.sleep(self.panel["speed"])         # o valor do controle deslizante
```

Os cliques e as mudanças chegam em `on_ui(event)`: `event.panel`, `event.id`, `event.event` (`change` ou
`click`), `event.value`. É preciso a permissão `app.ui`. Os detalhes: [painéis do bot](09-ui.md).

## Erros

`CallError.code`: `bad_params`, `not_permitted`, `not_foreground`, `rate_limited` (mais de 30 ações por
segundo), `paused`, `device_lost`, `timeout`, `unsupported`, `internal`. `DeviceLost` quer dizer que o celular foi
desconectado. Uma exceção não tratada para o bot com o código de saída 1 e o traceback completo no log.
