# A assinatura do jogador: plano e horas

O bot sabe qual assinatura do Astra Qt o jogador tem e decide o que dar nela. As horas de partida são contadas
pelo **servidor da Astra**, você não precisa escrever um contador.

## Pago ou gratuito para todos

Só a licença é obrigatória: um bot verificado inicia com a permissão do servidor da Astra, e o SDK cuida disso
sozinho. O resto é com você:

| Como | O que escrever no `astra-bot.json` | Quem pode iniciar |
|---|---|---|
| por plano, com horas | `limits`, veja abaixo | os planos de `limits.plans` enquanto houver horas |
| por plano, sem horas | nada | qualquer plano pago |
| grátis para todos | `"access": "all"` | todo mundo com o Astra Qt ativo, inclusive no período de teste |

O `access` é o que você pede no catálogo: quando o bot é publicado nós o copiamos para o servidor, assim como o `limits`.

## Valores diferentes para planos diferentes

```python
steps = self.plan.choose({"basic": 10, "plus": 25, "pro": 50, "max": 1000})
```

Os planos são `basic`, `plus`, `pro`, `max`. Se faltar algum, é usado o plano mais próximo abaixo. Quando o plano é
desconhecido ou ainda não existe (um Astra Qt mais antigo, uma execução de teste), é usado o **menor** dos valores
listados: o bot nunca promete mais do que pode dar.

## Horas e níveis

Os limites ficam no `astra-bot.json`. Quando o bot é publicado nós os copiamos para o servidor; depois disso eles podem ser
mudados sem uma atualização do bot.

```json
"limits": {
  "levels": [{"id": "high", "title": "High"}, {"id": "xhigh", "title": "X-High"}, {"id": "max", "title": "Max"}],
  "plans": {
    "basic": {"hours": 48, "level": "high", "extra_level": "xhigh", "extra_hours": 10},
    "plus":  {"hours": 84, "level": "xhigh", "extra_level": "max", "extra_hours": 10},
    "max":   {"hours": null, "level": "max"}
  }
}
```

| Campo | O que significa |
|---|---|
| `levels` | os níveis, do mais fraco ao mais forte. Deixe de fora se você não tem nenhum, aí o `level` também não é preciso |
| `hours` | horas por semana no `level` e abaixo dele, `null` quer dizer sem limite |
| `extra_level`, `extra_hours` | horas em um nível acima. Um contador separado, **além** das `hours` |
| `unit` | `match` (as horas só correm durante uma partida) ou `time` (todo o tempo em que o bot trabalha). Sem o campo, é `match` |

Um plano que não está em `plans` não recebe o bot. A semana conta desde o início da assinatura, e o que sobra não é
transferido.

## Uma partida

```python
from astra_bot import NoHours

def loop(self):
    table = self.find_table()               # a espera não é contada
    with self.play(self.settings["level"]) as game:
        self.play_match(table, game.level)  # o nível que o plano deu
```

- `self.play(nível)` pede ao servidor um passe e espera a resposta. As horas correm até o fim do bloco `with`.
- `game.level` pode ser mais baixo do que o jogador pediu: jogue nele.
- Se as horas acabarem no meio de uma partida, termine-a. O servidor não vai liberar a próxima.
- Peça o passe **antes** de sentar à mesa: senão o bot ocupa um lugar e não consegue jogar.

Quando não houver mais partida nova, `self.play()` levanta `NoHours`. Você pode ignorar: o bot para sozinho e mostra
o motivo ao jogador. Se for preciso terminar alguma coisa antes:

```python
try:
    game = self.play("max")
except NoHours as stop:
    self.log.info(stop.message)   # um texto para o jogador
    self.leave_lobby()
    raise
```

`stop.code`: `no_hours` quer dizer que as horas acabaram, `refused` quer dizer que o servidor fechou o acesso (a assinatura
acabou, por exemplo), `offline` quer dizer que o servidor não respondeu dentro de um minuto.

## Quanto sobrou

`self.plan.left` e `self.plan.extra_left` são os segundos das horas comuns e das do nível acima, `None` é sem limite.
`self.plan.week_ends` é quando chegam horas novas, `self.plan.until` é o fim da assinatura.

## Testar no seu próprio PC

Você não precisa de assinatura para isso, o SDK faz o papel do servidor:

```
astra-bot run --plan basic              como um jogador com Basic
astra-bot run --plan basic --left 5     sobraram 5 minutos: veja como o bot para
```

Uma build verificada não pode ser iniciada assim: ela escuta só o servidor da Astra.
