# O espaço de trabalho: heróis, fila, histórico, gravações

Você precisa do **Astra Qt 1.5.0** e do **SDK 1.3.0**. Você descreve o bot com dados no `astra-bot.json`, e o usuário o controla
dentro do Astra Qt: um bot não tem janela, nem página web, nem servidor próprio. As regras exatas do protocolo estão no
[WORKSPACE.md](../../en/WORKSPACE.md), e um exemplo pronto é o `examples/workspace-demo`.

## O que o usuário ganha

| Aba | De onde vem |
|---|---|
| Visão geral | todo mundo tem: o progresso, os quadros, a latência, a prévia com as suas áreas, os campos de `status_fields` |
| Heróis (ou o nome que você quiser) | `workspace.collections` + `self.collections[...].update()` |
| Fila | `workspace.series` + `self.series` |
| Configurações | `settings`, todo mundo tem |
| Imagens | `icon`, `cover`, as imagens dos heróis e dos modos; o usuário pode substituir qualquer uma delas |
| Histórico | as sessões todo mundo tem, as partidas vêm de `self.series` |
| Registro, Gravações | todo mundo tem, sem precisar de código |

## O menor bot com uma fila

```python
from astra_bot import Bot, run

class Arena(Bot):
    def loop(self):
        job = self.series.next()              # espera na pausa; None — a meta foi atingida ou a fila acabou
        if job is None:
            return False
        self.open_hero(job.hero)              # seu código: escolha job.hero e o modo job.mode
        self.find_match()                     # a busca; se foi cancelada, basta retornar, a partida não começou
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
  "collections": [ { "id": "heroes", "title": "Heróis", "singular": "herói", "source": "data/heroes.json",
    "fields": [ { "key": "level", "label": "Nível", "type": "int", "role": "level" },
                { "key": "trophies", "label": "Troféus", "type": "int", "role": "trophies" } ] } ],
  "series": { "collection": "heroes", "goals": ["matches", "wins", "trophies", "time"] }
}
```

## O programa conta as partidas

- `self.series.next()` — "com quem jogar agora". Ele verifica a meta, a fila, a pausa depois da partida e a conferência.
- `with self.series.match(job, id=...)` — o começo e o fim de uma partida. O `id` precisa ser próprio de cada partida: o
  número da batalha vindo do jogo, ou `execução-número`. Sem um `id` o SDK inventa um, mas aí essa mesma partida não pode ser
  retomada depois de uma queda do bot.
- `match.result("win" | "loss" | "draw" | "unknown", trophies=8)`. A tela de resultado fica visível por muitos quadros: mande quantas
  vezes quiser, ela conta uma vez só. Não reconheceu — diga `"unknown"` com honestidade: a série para, e o usuário informa o desfecho sozinho.
- `match.result(...)` e `report(...)` devolvem a resposta do programa: `counted`, `duplicate`, `conflict` (outro desfecho já está
  registrado), `goal_reached`, `hold`, `progress`.
- `match.cancel("device_lost")` — a partida furou e não conta. Se você sair do `with` por um erro ou pelo "Parar", o SDK a cancela sozinho.
- Sair do `with` sem resultado e sem cancelar é o mesmo que `"unknown"`.
- `self.series.report(id, result)` — mandar um resultado mais tarde, por exemplo de uma partida que foi interrompida na execução anterior
  (`self.series.open_match`).

## Heróis

```python
self.collections["heroes"].update({"ember": {"level": 9, "trophies": 512}}, source="screen")
```

Mande só o que você leu. Um campo sobre o qual nada se sabe é mostrado pelo programa como um traço, não como zero. O número de partidas
e a taxa de vitórias são contados pelo programa a partir do histórico.

## Perfis de comportamento

```python
class Arena(Bot):
    profiles = {"calm": CalmStyle, "bold": BoldStyle}   # classes comuns do bot
    def play_step(self, job):
        self.behaviour().step(self)                     # o objeto do perfil escolhido para esta partida
```

O objeto é criado uma vez por execução: `CalmStyle()`, ou `CalmStyle(bot)` se o construtor precisar do bot. No manifesto
o `workspace.profiles` traz os mesmos `id`s. O programa passa só o `id`: ele não pode ser usado para carregar ou rodar
código de outra pessoa.

## Áreas de reconhecimento e ações

```python
self.regions([{"label": "bola", "x": .41, "y": .30, "w": .05, "h": .08, "score": .93}])   # aparece em "Visão geral"

def on_action(self, action):                 # um botão de workspace.actions
    if action.id == "scan_heroes":
        return f"Heróis lidos: {self.scan()}"   # o usuário vai ver este texto
```

As marcações somem sozinhas depois de 1,5 s (`ttl_ms`). O `regions()` devolve `False` quando este conjunto foi pulado: muitos por segundo.

## Dois dedos ao mesmo tempo

```python
with self.device.finger(0, (0.2, 0.75)) as move, self.device.finger(1, (0.85, 0.75)) as aim:
    move.move((0.25, 0.70))
    aim.move((0.80, 0.60))
```

Sair do `with` solta o dedo até em caso de erro, e na pausa, no "Parar" e quando o dispositivo é perdido o programa faz isso
sozinho. Uma pausa no meio: o SDK espera e põe o dedo de volta no próximo `move`. Você precisa de um celular ou de um emulador
aberto no Astra Qt, ou da tela demo; por ADB puro só funciona um dedo. Movimentos: até 120 por segundo contando todos juntos.

Se outro aplicativo cobrir o jogo (uma ligação, uma notificação), o SDK espera ele voltar e não aperta nada.

Os quadros e os dedos podem viver em threads diferentes: um quadro lento não segura os toques.

## Mais de quatro quadros por segundo

`"screen": { "max_fps": 15 }` no manifesto, até 30. Peça quantos você conseguir processar. A taxa real e a latência
aparecem em "Visão geral". Com a tela parada o celular não manda quadros novos: o último quadro chega de 150 a 500 ms depois.

## Sem celular: a tela demo

Escolha o dispositivo "Tela demo" ou rode `astra-bot run . --demo --goal matches:10`. Com um cenário seu
(`workspace.demo`) ela é um jogo simples: telas, botões, analógicos, desfechos de partida. Teste nela tudo o que é difícil de pegar
ao vivo: `"results": ["win", "unknown", "lost", "cancel"]`, os botões "Minimizar o jogo" e "Desconectar", os tamanhos 1600×900, 1600×896, 1920×1080.

## Uma rede neural no seu próprio .venv

O Astra Qt inicia o bot a partir do `.venv` da pasta dele quando existe um. O Python embutido (3.12, numpy, OpenCV, o SDK) então não entra na jogada.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install astraqt-sdk onnxruntime-directml
```

| Python | onnxruntime-directml |
|---|---|
| 3.11, 3.12, 3.13, 3.14 | 1.24.4 |
| 3.10 | 1.23.0 |

- Instale **só um** pacote: `onnxruntime-directml` e `onnxruntime` sobrescrevem um ao outro. A CPU está nos dois.
- `import onnxruntime` antes de `numpy`, `cv2` e `astra_bot`: a biblioteca procura a própria `DirectML.dll` ao lado dela.
- O DirectML precisa de `enable_mem_pattern = False` e do modo sequencial.
- O plano B é o mesmo código com outro provider:

```python
import onnxruntime as ort

def session(path):
    options = ort.SessionOptions()
    options.enable_mem_pattern = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    for providers in (["DmlExecutionProvider", "CPUExecutionProvider"], ["CPUExecutionProvider"]):
        try:
            return ort.InferenceSession(path, options, providers=providers)
        except Exception:                      # não há placa de vídeo com DirectX 12, ou a memória está ocupada
            continue
    raise RuntimeError("o modelo não carregou nem na placa de vídeo nem no processador")
```

Carregue o modelo em `on_start`: o bot tem 20 segundos para ficar `ready`, então não faça isso no nível do módulo. Um `.venv` não serve para o
catálogo: bots verificados rodam no Python embutido, então combine as bibliotecas com a gente antes.

## Onde ficam os dados

- `self.data_dir` — a pasta do bot, escreva nela o que você quiser.
- O histórico, a fila, as imagens substituídas, o registro e a lista de gravações pertencem ao programa e ficam à parte; o bot
  não os vê. Uma atualização do bot não mexe neles. Nada disso é mandado para lugar nenhum.
- Os valores `secret` são guardados criptografados, e o registro mostra `•••` no lugar deles.
