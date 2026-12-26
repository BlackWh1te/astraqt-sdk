# Erros das ferramentas (MCP)

Toda chamada que falha em uma ferramenta do `astra-bot mcp` responde do mesmo jeito: `isError: true`, e o mesmo JSON
em `structuredContent` e no texto.

```json
{
  "code": "edit_not_unique",
  "message": "Esse trecho aparece 3 vez(es) no main.py.",
  "hint": "Pegue um trecho maior para ele ser o único, ou passe replace_all: true.",
  "next": "bot_read"
}
```

- `code` — para o programa e para o modelo de IA, sempre em letras latinas;
- `message` — o que aconteceu, em palavras simples;
- `hint` — o que fazer;
- `next` — qual ferramenta chamar em seguida (vazio quando é uma pessoa que decide o que vem depois).

Às vezes há campos extras junto com eles, por exemplo `problems` — a lista de problemas do manifesto.

Os códigos vêm do protocolo dos bots (`docs/en/PROTOCOL.md`) mais os códigos das próprias ferramentas. A tabela
no código é o `sdk/python/astra_bot/mcp_errors.py` (`CODES`).

## Códigos do protocolo

| `code` | O que significa | O que fazer | `next` |
|---|---|---|---|
| `bad_params` | parâmetros de chamada errados | conferir os nomes e os valores: coordenadas são frações de 0 a 1, uma região é `[x, y, w, h]`, o tempo é em ms | `docs_read` |
| `unknown_method` | essa ferramenta não existe | pegar o nome na lista de ferramentas | — |
| `unsupported` | essa entrada não sabe fazer isso | fazer o mesmo com outra ferramenta, ou à mão no Astra Qt | `astra_status` |
| `not_permitted` | não há permissão para a ação | adicionar a permissão no `astra-bot.json`, uma pessoa vai confirmá-la no Astra Qt | `bot_read` |
| `paused` | o celular está na mão da pessoa | esperar e repetir | `astra_status` |
| `not_foreground` | o jogo do bot não está na tela | abrir o jogo no celular | `phone_screenshot` |
| `rate_limited` | ações demais seguidas | fazer uma pausa, chamar com menos frequência | — |
| `device_lost` | o celular foi desconectado | conferir o cabo e a depuração USB | `astra_status` |
| `timeout` | o dispositivo (ou o Astra Qt) não respondeu a tempo | repetir a chamada | `astra_status` |
| `internal` | um erro dentro da Astra | repetir; se continuar acontecendo, mostrar o texto ao dono | — |

## Códigos das ferramentas

| `code` | O que significa | O que fazer | `next` |
|---|---|---|---|
| `needs_plan` | é preciso outro plano da Astra: o MCP do Astra Qt pede a assinatura Basic, os toques no celular feitos pela IA pedem o Pro | quem muda o plano é uma pessoa, não a IA; sem o Pro, que o bot controle o celular (`bot_start`) | `astra_status` |
| `needs_consent` | é preciso a permissão de uma pessoa na janela do Astra Qt | pedir para a pessoa apertar "Permitir" e repetir | `astra_status` |
| `phone_busy` | o celular já está sendo controlado pelo Astra Qt ou por um bot | trabalhar através do Astra Qt; um bot pode ser parado com `bot_stop` | `astra_status` |
| `no_python` | não foi encontrado um Python adequado para o bot | é preciso Python 3.10+; o Astra Qt tem um embutido | `astra_status` |
| `sdk_missing` | esse Python não tem a biblioteca `astra_bot` | `pip install astraqt-sdk`, ou iniciar pelo Astra Qt | `astra_status` |
| `bot_not_found` | não existe bot com esse `id` | pegar o `id` na lista de bots | `bot_list` |
| `bad_manifest` | o `astra-bot.json` tem erros | corrigir os problemas listados no campo `problems` | `bot_read` |
| `limit_reached` | o plano não tem mais vagas para bots de teste | parar ou remover outro bot no Astra Qt | `bot_list` |
| `not_running` | o bot não está rodando | iniciar com `bot_start` | `bot_start` |
| `no_device` | o celular não está conectado | conectar um celular com a depuração USB, ou iniciar o Astra Qt | `astra_status` |
| `no_screenshot` | ainda não há captura de tela | tirar uma captura de tela | `phone_screenshot` |
| `file_not_allowed` | não se pode mexer nesse arquivo | só arquivos dentro da pasta do bot: `.py .json .md .txt .toml .yaml .yml .ini .cfg`, até 256 KB | `bot_files` |
| `edit_not_found` | não existe esse trecho de texto no arquivo | ler o arquivo e copiar o trecho ao pé da letra, com a indentação | `bot_read` |
| `edit_not_unique` | o trecho aparece várias vezes | pegar um trecho maior, ou `replace_all: true` | `bot_read` |

## Casos comuns

| O que aparece | Por quê | O que fazer |
|---|---|---|
| o `bot_logs` mostra `ModuleNotFoundError: cv2` | o bot tem o próprio Python sem o OpenCV | `pip install astraqt-sdk` no `.venv` dele, ou iniciar pelo Astra Qt (o Python embutido) |
| o `phone_tap` responde `bad_params` sobre as frações | a coordenada traz pixels em vez de frações | frações de 0 a 1 ou `"units": "px"` |
| o `phone_text` responde `phone_busy` com o Astra Qt rodando | não dá para mandar texto por ADB para um celular que está aberto no Astra Qt (isso quebra os toques) | digitar o texto no Astra Qt à mão |
| o `cv_find` não achou nada e a pontuação é 0,7 | o template foi recortado de um quadro de outro tamanho | conferir `screen.base_width/base_height`, ou recortar o template de novo com `cv_crop` |
| o `bot_start` responde `needs_consent` | a primeira execução de um bot de teste é confirmada por uma pessoa | apertar "Permitir" no Astra Qt |
