# Um bot para todas as telas

Você tem um celular e os jogadores têm muitos: 19.5:9, 20:9, 16:9, tablets, emuladores. O `self.screen` converte as suas
coordenadas e os seus templates para a tela do jogador. Ele é opcional: `self.device` e `vision` funcionam como antes.

Você precisa do SDK 1.3.0. Ele também funciona no Astra Qt 1.4.2 publicado, mas esse traz o SDK 1.2.0 dentro: instale o novo
na pasta do bot, com `py -m venv .venv` e `.venv\Scripts\pip install astraqt-sdk`.

## Por que um bot quebra

Um jogo não estica a imagem. Um botão mantém o tamanho e se agarra à borda dele: o "Jogar" no canto inferior
direito, a mesa no centro. Em uma tela mais comprida a distância entre eles é outra, e as coordenadas do seu
celular erram o alvo.

## Como usar

1. Anote o tamanho da **sua** captura de tela (o `astra-bot shot` mostra isso):

```json
"screen": { "base_width": 1440, "base_height": 3120, "orientation": "portrait" }
```

2. Recorte os templates. O `crop` guarda ao lado deles, em `templates/places.json`, de onde veio cada um:

```powershell
astra-bot crop shots\game.png 1040 2800 340 220 -o templates\play.png
```

3. No código, use o `self.screen` no lugar de `vision` e `self.device`:

```python
def loop(self):
    if self.screen.tap_template("templates/play.png"):       # o SDK sabe a escala e o lugar
        self.status("Jogando")
    self.screen.tap(1290, 2950, anchor="bottom right")       # pixels da sua captura de tela
    self.screen.swipe((200, 2900), (720, 1560))              # uma carta da mão para a mesa
    self.sleep(0.5)
```

| Chamada | O que faz |
|---|---|
| `find(template, threshold=0.85, region=None)` | encontra um template: primeiro onde ele foi recortado, depois na tela inteira; `Match` ou `None` |
| `wait_for(template, timeout=10)`, `tap_template(template, timeout=0)` | espera por ele; encontra e toca |
| `tap(x, y)`, `hold(x, y, ms=600)`, `swipe(de, para, ms=300)` | os números são pixels da sua captura de tela, `Match` e `Point` são lugares já encontrados |
| `frame()` | o quadro em pixels da sua captura de tela: 1080×2400 com uma base de 1440×3120 parece 1440×3200 |
| `region(x, y, w, h)`, `point(x, y)` | onde essa área ou esse ponto fica na tela do jogador, para `frame().crop(...)` |
| `to_device(x, y)` | frações para `self.device`, por exemplo `with self.device.finger(0, self.screen.to_device(300, 2700)):` |
| `size` | o tamanho da tela do jogador nos seus pixels |

No que o `self.screen` encontrou, toque com `self.screen.tap`; no que o `vision` encontrou em um quadro comum, com `self.device.tap`.

## Âncoras

O `anchor` diz a qual borda o botão se agarra: `left`, `right`, `top`, `bottom`, `center` e `stretch` (um lugar em
porcentagem), por exemplo `"bottom right"`. Sem ele o SDK pega a borda mais próxima e conta o terço do meio da
tela a partir do centro. Isso é um palpite, em geral certo. Se um botão sai do lugar em outra tela, escreva o `anchor`
você mesmo: na chamada, ou na hora de recortar, `astra-bot crop ... --anchor "bottom right"`.

## A escala do jogo: screen.scale

| Valor | Quando |
|---|---|
| `"short"` (o mesmo que não ter o campo) | o tamanho dos botões segue o lado curto; serve para a maioria dos jogos |
| `"width"`, `"height"` | ele segue a largura ou a altura: dá para ver em tablets |
| um número de 0 a 1 | um meio-termo, como o Match no Unity: 0 é a largura, 1 é a altura |
| `"auto"` | o SDK mede a escala pelo primeiro template que encontra e a guarda para esta tela |

## Como testar outras telas

**No seu próprio celular.** O celular mostra uma tela de outro tamanho por um tempo, e o jogo distribui os botões do
jeito que o jogador os vê:

```powershell
astra-bot shot --screen 1080x2400 -o shots\20x9.png
astra-bot run . --screen 720x1600
```

O `astra-bot` pergunta antes de mudar qualquer coisa e devolve a tela antiga no fim. Se o cabo saiu antes disso, a
próxima execução com `--screen` ou o `astra-bot screen reset` a devolve. As telas mais comuns são `1080x2400`,
`1080x2340`, `720x1600`, `1440x3120`, os emuladores `1080x1920` e `720x1280`, o tablet `1600x2560`.

Em realme, OPPO e OnePlus ligue antes "Desativar monitoramento de permissões" nas opções do desenvolvedor, na Xiaomi
"Depuração USB (configurações de segurança)".

**Com capturas de tela.** Junte em uma pasta capturas de celulares diferentes, por exemplo de jogadores:

```powershell
astra-bot screens shots .
```

O comando mostra qual template foi encontrado em qual captura, e onde. Uma captura esticada para outro tamanho em um
editor de imagens não serve: o jogo de verdade distribuiria os botões de outro jeito.

## Se uma tela não serve de jeito nenhum

Escreva quais proporções o bot aguenta, o lado comprido em relação ao curto:

```json
"screen": { "base_width": 1440, "base_height": 3120, "aspect": [1.77, 2.4] }
```

Em outra tela o bot não inicia e diz o motivo na hora, em vez de parar no meio de uma partida.

## Migrar um bot que foi escrito para um celular só

1. Escreva o `base_width` e o `base_height` do seu celular.
2. No código que lê pixels por conta própria: use `frame = self.screen.frame()`. No seu celular o quadro continua o mesmo.
3. Toques por números: `self.device.tap(x, y)` → `self.screen.tap(x, y)`. Áreas: `self.screen.region(x, y, w, h)`.
4. Teste com `--screen 1080x2400` e `--screen 720x1600`, e defina o `anchor` onde ele errou.
5. O seu próprio `wm size` dentro do bot não é mais necessário: a tela do jogador fica como está.

## O que o self.screen não consegue fazer

- Outro layout: se o jogo mostra outros botões em um tablet, você precisa de templates próprios para eles.
- Imagens minúsculas: em 720×1600 um dígito tem metade do tamanho que tem em 1440×3120 e pode ficar ilegível. Teste em `720x1600`.
- Rotação: um bot para uma tela em retrato não funciona em uma em paisagem.

Exemplo: [examples/any-screen](../../../examples/any-screen/).
