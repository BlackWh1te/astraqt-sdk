# Ferramentas do desenvolvedor

Tudo é um comando do `astra-bot`. Escolha o dispositivo com `--device <serial>` quando houver mais de um conectado.

| Comando | Para quê |
|---|---|
| `astra-bot devices` | a lista de celulares e emuladores |
| `astra-bot shot [-o file.png]` | uma captura de tela para os templates |
| `astra-bot crop <captura> X Y W H -o templates/nome.png` | recorta um template; avisa se ele se parecer com vários lugares |
| `astra-bot record --seconds 30 --fps 2` | grava quadros em `recordings/<hora>` |
| `astra-bot replay recordings/<pasta> <bot>` | roda o bot contra uma gravação, sem celular |
| `astra-bot run <bot> [--mode m] [--set k=v] [-v]` | roda no dispositivo |
| `astra-bot run <bot> --screen 1080x2400` | roda (ou faz `shot`) com uma tela de outro tamanho no seu celular; `astra-bot screen reset` devolve a tela ao normal depois de uma interrupção |
| `astra-bot screens <capturas> <bot>` | quais templates são encontrados em capturas de telefones diferentes ([telas](13-any-screen.md)) |
| `astra-bot run <bot> --no-ticket` | verifica se o bot para sozinho sem licença |
| `astra-bot bench` | a velocidade das capturas de tela |
| `astra-bot check [--strict]` | o manifesto; com `--strict`, as verificações de código usadas no catálogo |
| `astra-bot pack` | monta o `.astrabot` para uma solicitação |
| `astra-bot mcp [--bot pasta]` | o servidor MCP para modelos de IA |
| `astra-bot info` | versão, adb, a chave de teste |

## Gravações e rodar sem celular

Uma gravação é uma pasta com quadros PNG e um `frames.jsonl`. O `replay` entrega ao bot um quadro depois do outro e
escreve os toques em `actions-<hora>.jsonl` ao lado dos quadros (qual ação, em qual quadro). Isso facilita:

- depurar a visão sempre no mesmo conjunto de telas;
- verificar se uma mudança não quebrou o bot (compare os `actions-*.jsonl` antes e depois);
- trabalhar sem um celular na mão.

O `--loop` toca a gravação em círculo. Quando os quadros acabam, o bot para normalmente (`replay_end`).

## MCP

O MCP deixa um modelo de IA (Claude Desktop, Claude Code, Codex, Cursor e outros) trabalhar no celular e no bot
junto com você: olhar a tela, recortar templates, escrever e corrigir o código do bot, rodá-lo e ler o log.

```powershell
claude mcp add astra-bot -- astra-bot mcp --bot D:\bots\coin-farm
```

Claude Desktop e outros clientes stdio: o comando `astra-bot mcp` sem argumentos. Se o **Astra Qt estiver
rodando**, o servidor o encontra sozinho (o arquivo `%LOCALAPPDATA%\AstraQt\mcp.json`) e trabalha através dele:
quadros rápidos, o celular daquela sessão, a licença dela e as janelas de confirmação dela. Se não estiver — por ADB,
como antes. Enquanto a ligação com o Astra Qt estiver viva, o SDK não manda `adb input` para o celular dele (entrada
dupla quebra os toques).

### Ferramentas

| Grupo | Ferramentas | O que fazem |
|---|---|---|
| Geral | `astra_status` | Python, bibliotecas, adb, celulares, Astra Qt, a pasta do bot, o bot que está rodando, uma dica |
| | `docs_read(topic)` | um documento do guia: quickstart, manifest, api, tools, rules, errors, protocol, … |
| Celular | `phone_screenshot` | uma captura de tela (JPEG 1024 px + o tamanho do quadro inteiro no texto) |
| | `phone_tap`, `phone_swipe`, `phone_key`, `phone_text` | toques, deslizes, botões do sistema, digitar texto |
| Visão | `cv_crop` | recorta um template, verifica se ele é único, anota o tamanho base do quadro |
| | `cv_find` | encontra um template: as coincidências, a melhor pontuação, uma imagem com as marcações |
| | `cv_color` | a cor de um ponto (B, G, R e hex) |
| Projeto | `bot_create`, `bot_add`, `bot_list` | cria um bot na pasta de bots, adiciona uma pasta, lista os bots |
| | `bot_files`, `bot_read`, `bot_write`, `bot_edit`, `bot_undo` | os arquivos do bot (o histórico das edições fica em `.astra-history/`) |
| | `bot_check` | o manifesto e o código |
| Execução | `bot_start`, `bot_stop`, `bot_reload` | iniciar, parar, reiniciar depois de uma edição |
| | `bot_status`, `bot_logs`, `bot_frame` | o estado (com o fim do stderr depois de uma queda), o log pelo cursor `since`, o quadro do bot |
| | `bot_settings` | sem `values` — os valores e o esquema, com `values` — muda-os (o resto é mantido) |

Os nomes antigos `screenshot`, `tap`, `swipe`, `key`, `crop_template`, `find_template`, `devices` continuam
funcionando como apelidos dos novos.

### Regras para as chamadas

- **As coordenadas são frações de 0 a 1** da largura e da altura da tela (o meio é `0.5, 0.5`); os números
  inteiros `0` e `1` também são frações. Pixels só com `"units": "px"`. As regiões são `[x, y, w, h]` em frações.
- **Um bot é chamado pelo seu `id`** do manifesto; a pasta só é necessária em `bot_create` e `bot_add`.
- **Os erros** chegam como `{code, message, hint, next}` — veja [08-errors.md](08-errors.md).
- Os arquivos do bot só podem ser editados dentro da pasta dele e só com as extensões
  `.py .json .md .txt .toml .yaml .yml .ini .cfg`, até 256 KB; antes de cada escrita a versão anterior vai
  para `.astra-history/` (o `bot_undo` a traz de volta).

A ordem de trabalho que o próprio servidor sugere ao modelo (`instructions`, os prompts `new_bot` e `fix_bot`):

```
astra_status → bot_create → phone_screenshot → cv_crop → cv_find → bot_write/bot_edit
             → bot_start  → bot_logs(since)  → bot_edit → bot_reload
```

A documentação e os exemplos moram dentro do servidor: os recursos `astra://docs/<topic>` e
`astra://examples/<name>/<file>` (e o mesmo texto através de `docs_read`).
O guia em inglês também está lá: `docs_read(topic, lang="en")` ou os recursos `astra://docs/en/<topic>`
(os prompts `new_bot` e `fix_bot` aceitam o mesmo `lang`).

Um exemplo de tarefa para o modelo: "Faça um bot que pega a recompensa diária: tire uma captura de tela, recorte o
botão, termine o main.py, rode o bot e confira o log."

No Astra Qt essas mesmas ferramentas vão morar no servidor MCP dele (Configurações → MCP); os conjuntos ainda são diferentes.

## O log detalhado

`astra-bot run -v` mostra o `print()` e tudo o que o bot escreve no stderr. A variável `ASTRA_BOT_DEBUG=1`
liga o nível `debug` do `self.log`.
