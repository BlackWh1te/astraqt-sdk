# O manifesto astra-bot.json

Um arquivo na raiz da pasta do bot. A partir dele o Astra Qt mostra o cartão do bot, desenha o formulário de
configurações, pede as permissões e inicia o processo. Verifique-o com `astra-bot check`.

```json
{
  "format": "astra-bot",
  "format_version": 1,
  "id": "nick.coin-farm",
  "name": "Coin Farm",
  "version": "1.2.0",
  "author": { "name": "nick", "contact": "@nick" },
  "description": "Coleta moedas no modo corrida.",
  "game": { "title": "Example Game", "packages": ["com.example.game"], "require_foreground": true },
  "entry": { "python": "main.py" },
  "sdk": ">=1.0",
  "permissions": ["app.macros"],
  "screen": { "base_width": 2340, "base_height": 1080, "orientation": "landscape" },
  "modes": [
    { "id": "run", "title": "Corrida", "sub": "Corre e coleta moedas" },
    { "id": "daily", "title": "Diárias", "sub": "Pega as recompensas e sai" }
  ],
  "settings": [
    { "key": "rounds", "type": "int", "label": "Corridas", "default": 10, "min": 1, "max": 500 },
    { "key": "delay", "type": "float", "label": "Pausa, s", "default": 0.8, "min": 0.1, "max": 10 },
    { "key": "boost", "type": "bool", "label": "Pegar o impulso", "default": false },
    { "key": "route", "type": "choice", "label": "Rota", "default": "left",
      "options": [{ "value": "left", "label": "Esquerda" }, { "value": "right", "label": "Direita" }] },
    { "key": "note", "type": "text", "label": "Anotação", "default": "", "max_length": 40 }
  ],
  "status_fields": [ { "key": "coins", "label": "Moedas" }, { "key": "runs", "label": "Corridas" } ],
  "changelog": [
    { "version": "1.2.0", "date": "2026-12-26", "ru": ["Бот сам забирает награды"],
      "en": ["The bot collects rewards by itself"] }
  ]
}
```

## Campos

| Campo | Obrigatório | Descrição |
|---|---|---|
| `format`, `format_version` | sim | `"astra-bot"` e `1` |
| `id` | sim | de 3 a 64 caracteres de `a-z 0-9 . - _`, melhor como `autor.nome`. Ele nunca pode mudar: o catálogo, as atualizações e as licenças vão todos por ele |
| `name` | sim | até 60 caracteres |
| `version` | sim | `1.0.0`; cada nova build para o catálogo precisa de uma versão nova |
| `author` | sim | `{"name", "contact"}` ou uma string |
| `description` | não | até 500 caracteres |
| `game.packages` | não | os pacotes Android em que o bot funciona |
| `game.require_foreground` | não | `true` por padrão quando há `packages`: o Astra Qt não deixa o bot tocar enquanto outro aplicativo estiver na tela |
| `entry` | sim | `{"python": "main.py"}`; para o catálogo nós mesmos montamos o exe |
| `sdk` | não | a versão do SDK com que o bot foi testado |
| `permissions` | não | veja abaixo |
| `screen` | não | o tamanho da captura de tela de onde os templates foram recortados, a orientação e `max_fps` — de quantos quadros por segundo o bot precisa (1–30, 4 por padrão). Opcionais, `scale` e `aspect`: [um bot para todas as telas](13-any-screen.md) |
| `icon`, `cover` | não | as imagens do bot: um arquivo PNG, JPEG ou WebP na pasta do bot |
| `min_host` | não | o Astra Qt mais antigo em que o bot funciona, `"1.5.0"` por exemplo. O Astra Qt a partir do 1.5.0 verifica esse campo; o 1.4.2 e os mais antigos não o conhecem e iniciam o bot |
| `access` | não | quem recebe o bot no catálogo: `"paid"` — por plano (o mesmo que não ter o campo), `"all"` — grátis para todos, sem horas: [planos e horas](10-plan-and-hours.md#pago-ou-gratuito-para-todos) |
| `layout` | não | o layout de botões para `self.keys` e `self.mouse`, precisa da permissão `app.profile`: [teclas e mouse](03-api.md) |
| `workspace` | não | heróis, a fila, perfis, ações, a tela demo: [o espaço de trabalho](11-workspace.md) |
| `i18n` | não | as traduções dos rótulos: `{"en": {"Герои": "Heroes"}}` |
| `modes` | não | modos de execução; o primeiro é o padrão; no código é `self.mode` |
| `settings` | não | até 120 configurações (o Astra Qt antes do 1.5.0 — 40), o formulário no Astra Qt; no código é `self.settings["key"]` |
| `status_fields` | não | rótulos para os campos de `self.status(...)` no cartão |
| `changelog` | não | o que mudou em cada versão, a mais nova primeiro: `{"version", "date", "ru": [...], "en": [...]}`. Opcional: [histórico de versões](06-publishing.md#2-o-que-mudou-histórico-de-versões) |

## Configurações

| `type` | Campos | No código |
|---|---|---|
| `bool` | `default` | `True` / `False` |
| `int` | `default`, `min`, `max`, `step` | `int`, sempre dentro de `min..max` |
| `float` | `default`, `min`, `max`, `step` | `float` |
| `choice` | `options` (`[{value, label}]` ou uma lista de valores), `default` | o `value` |
| `text` | `default`, `max_length` (até 2000) | `str` |

Todas aceitam `key` (letras latinas, dígitos, `_`), `label` (até 60 caracteres) e `help` (uma dica, até
300 caracteres). Todas também aceitam `group` (o grupo no formulário), `unit` (a unidade), `depends_on` (quando a
configuração fica disponível), `scopes` (`hero`, `device`), `restart` (é preciso reiniciar), `secret` em `text` e `image`
nas opções de `choice`. Os detalhes: [WORKSPACE.md](../../en/WORKSPACE.md#settings-the-new-fields).
O esquema completo do arquivo para o seu editor: `docs/astra-bot.schema.json` (`"$schema"` no topo do manifesto).

Os valores chegam já verificados: o SDK converte o tipo e mantém os números dentro da faixa.
O usuário pode mudar as configurações com o bot rodando: `self.settings` é atualizado e `on_settings(changed)` é chamado.

## Permissões

| Permissão | O que dá | O que o usuário vê |
|---|---|---|
| `app.profile` | teclas e mouse por um layout de botões (`self.keys`, `self.mouse`, `self.app.press_key`) | a lista antes da primeira execução |
| `app.macros` | rodar as macros do usuário | — " — |
| `app.record` | gravação de vídeo e repetição dos últimos segundos | — " — |
| `app.ai` | perguntas sobre o quadro para a IA do próprio usuário (ainda não disponível) | que a pergunta é paga da conta dele no provedor |
| `app.ui` | painéis próprios e formas de depuração na janela do Astra Qt ([painéis](09-ui.md)) | — " — |
| `files` | enviar arquivos da pasta do bot para o celular | — " — |
| `bridge` | conectar à ponte do seu jogo | — " — |
| `adb` | o caminho do adb e o serial do dispositivo: o bot controla o celular sozinho | **um aviso** |
| `network` | acesso à internet (explique onde e por quê na revisão) | — " — |

Sem a permissão o método devolve um erro `not_permitted`. Peça só o que você precisa: cada permissão a mais
atrasa a revisão para o catálogo.
