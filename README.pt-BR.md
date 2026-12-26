# Astra Qt SDK: bots para jogos e aplicativos Android

[English](README.md) · [Русский](README.ru.md) · [Español](README.es.md) · **Português** · [Français](README.fr.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [Bahasa Indonesia](README.id.md)

[**Site**](https://astraqt.tech) · [**Telegram**](https://t.me/astra_qt_bot) · [**Discord**](https://discord.gg/nHQWwSe5Fy) · [**Fórum**](https://forum.astraqt.tech) · [**Baixar o Astra Qt**](https://astraqt.tech/get) · [**PyPI**](https://pypi.org/project/astraqt-sdk/)

**Astra Qt** é um programa para Windows que mostra um celular ou um emulador Android no PC e o controla. Ele também é uma
plataforma para bots: um bot é um programa pequeno em Python, e o Astra Qt dá a ele a imagem, os toques, uma janela com
configurações, a licença, as atualizações e os jogadores. O SDK é de código aberto (Apache 2.0) e gratuito.

## Em resumo

| Pergunta | Resposta |
|---|---|
| Para que serve | bots para jogos Android e automação de aplicativos Android |
| Funciona com | celulares reais (USB, Wi-Fi) e os emuladores LDPlayer, BlueStacks, MuMu, MEmu, Nox |
| Root no celular | não é preciso, basta a depuração USB |
| Linguagem | Python 3.10+; qualquer outra por um protocolo documentado de linhas JSON |
| Instalar o SDK | `pip install astraqt-sdk` |
| Preço do SDK | gratuito. Desenvolver via ADB com `astra-bot run` não precisa de assinatura |
| Preço do Astra Qt | uma assinatura com período de teste gratuito, veja os [preços](https://astraqt.tech/pricing) ou o [JSON](https://astraqt.tech/v1/catalog) ao vivo |
| Funciona com assistentes de IA | sim: um servidor MCP com 26 ferramentas, documentação dentro do pacote |
| Sistema do PC | Windows 10/11 x64 |
| Celular | Android 7 ou mais novo |

## O menor bot possível

```python
from astra_bot import Bot, run, vision

class CoinBot(Bot):
    def loop(self):
        coin = vision.find(self.device.frame(), "templates/coin.png")
        if coin:
            self.device.tap(coin)
            self.status("Coletando", coins=self.counter("coins", 1))
        self.sleep(0.5)

run(CoinBot)
```

```powershell
pip install astraqt-sdk
astra-bot new nick.coin-farm --game com.example.game
astra-bot run coin-farm
```

## O que já está pronto, para você não escrever

| O que você teria que construir | No Astra Qt e no SDK | Desde |
|---|---|---|
| Captura de tela | `self.device.frame()`: quadros do vídeo do scrcpy por memória compartilhada, ou ADB sem o Astra Qt | agora |
| Toques | `tap`, `hold`, `swipe`, teclas do Android, digitação de texto | agora |
| Vários dedos ao mesmo tempo | `with self.device.finger(...)`, até 10 | Astra Qt 1.5.0 |
| Encontrar botões e imagens | `vision.find`, templates transparentes, regiões, cores, barras de HP, escala para outra resolução | agora |
| Qualquer tamanho de tela | `self.screen`: pixels do seu próprio telefone, ancoragem nas bordas, teste de outras resoluções em um só telefone | agora |
| Uma janela com configurações | descreva as configurações como dados em `astra-bot.json` e o formulário é desenhado sozinho | agora |
| Seus próprios painéis e formas sobre o jogo | painéis do Dear ImGui a partir do Python: `self.ui`, `self.app.hud` | agora |
| Painéis sobre a janela de um emulador | o mesmo código, quem liga é o jogador | Astra Qt 1.5.0 |
| Teclas e mouse de um esquema de controle | `self.keys`, `self.mouse` | Astra Qt 1.5.0 |
| Fila de heróis, objetivos, histórico de partidas | o bloco `workspace` do manifesto e `self.series` | Astra Qt 1.5.0 |
| Parada, pausa, celular perdido, falha | o programa anfitrião cuida disso, `self.sleep` é interrompido na hora | agora |
| Logs, status, contadores, notificações | `self.log`, `self.status`, `self.counter`, `self.app.notify` | agora |
| Testes sem celular | `record` e `replay` de quadros reais; `run --demo`, uma tela de demonstração | agora |
| Licença e proteção contra cópia | licenças e pacotes assinados, nada para escrever | agora |
| Planos de assinatura e horas | `limits` no manifesto: horas por semana para Basic, Plus, Pro, Max; o servidor conta | agora |
| Um bot gratuito | `"access": "all"` | agora |
| Entrega e atualizações | catálogo dentro do Astra Qt, pacotes `.astrabot` assinados, atualizações automáticas | agora |

"Agora" é o Astra Qt 1.4.2 publicado. O Astra Qt 1.5.0 está em preparação; o SDK já tem as funções dele e você pode
testá-las na tela de demonstração. Tudo, menos a licença, é opcional: pegue só o que o seu bot precisa.

## Criar um bot com um assistente de IA

`astra-bot mcp` inicia um servidor MCP. Um assistente como Claude Code, Claude Desktop, Codex ou Cursor pode então tirar
uma captura de tela do celular, recortar um botão dela, verificar que ele é encontrado, escrever o código, iniciar o bot,
ler o log e corrigi-lo: o ciclo inteiro sem copiar nada à mão.

```powershell
pip install astraqt-sdk
claude mcp add astra-bot -- astra-bot mcp
```

O guia, o protocolo e os exemplos estão dentro do pacote, e o assistente os lê com `docs_read`.
Ferramentas: [04-tools.md](docs/pt-BR/dev/04-tools.md). Uma página escrita para assistentes: [AGENTS.md](AGENTS.md).

## Como um bot chega aos jogadores

1. **Bot de teste.** Roda da sua pasta no Astra Qt com a sua assinatura, só para você: 1 bot no Basic, 2 no Plus, 3 no
   Pro, 5 no Max. Via ADB, sem o Astra Qt, quantos você quiser.
2. **Revisão.** Você envia os fontes, a Astra lê o código, testa o bot em dispositivos e monta um pacote assinado.
3. **Catálogo.** Os jogadores instalam com um botão e recebem as atualizações sozinhos. Por plano com horas, por plano sem
   horas ou de graça para todos: você escolhe.

Detalhes: [bots de teste e verificados](docs/pt-BR/dev/05-test-and-verified.md), [planos e horas](docs/pt-BR/dev/10-plan-and-hours.md),
[publicação](docs/pt-BR/dev/06-publishing.md).

## Comparado com montar tudo sozinho

Esses projetos são bons, e alguns fazem a parte deles melhor. A diferença é quanto sobra para você escrever.

| | O que dá | O que sobra para você |
|---|---|---|
| Scripts com ADB + OpenCV | liberdade total | velocidade de captura, janela, configurações, parada, licença, atualizações, entrega |
| scrcpy e seus clientes em Python | a imagem e os toques | busca por imagem, janela, configurações, licença, atualizações, entrega |
| Airtest, uiautomator2, Appium | testes de aplicativos, busca por imagem ou por elementos da interface | o lado do jogador: janela, licença, planos, atualizações, entrega |
| MaaFramework, ok-script | frameworks maduros para bots de jogos | licença, planos, um público pronto, um programa com controle por mouse e teclado |
| Astra Qt + SDK | tudo o que está na tabela acima | a lógica do seu jogo |

## Quando o Astra Qt não serve

- iPhone e iPad: só Android.
- macOS e Linux como PC: o Astra Qt é um programa para Windows.
- Bots que leem ou alteram a memória de um jogo, burlam um anticheat, miram pelo jogador ou compensam o recuo. Esses bots
  não são aceitos: [regras](docs/pt-BR/dev/07-rules.md).
- Testar o seu próprio aplicativo pelos elementos da interface: Appium e uiautomator2 foram feitos para isso, o Astra Qt vai pela imagem.
- Uma fazenda na nuvem sem PC: um bot roda em um PC com Windows e um celular ou um emulador.

A automação pode violar as regras de um jogo específico, e o jogo pode banir a conta. Leia antes as regras dele.

## Documentação

| O quê | Onde |
|---|---|
| Seu primeiro bot em 10 minutos | [docs/pt-BR/dev/01-quickstart.md](docs/pt-BR/dev/01-quickstart.md) |
| O guia completo | [docs/pt-BR/dev/](docs/pt-BR/dev/README.md) |
| Bots de exemplo | [examples/](examples/) |
| Protocolo, para um bot em outra linguagem | [docs/en/PROTOCOL.md](docs/en/PROTOCOL.md) |
| Ponte para o seu próprio jogo | [docs/en/GAME_BRIDGE.md](docs/en/GAME_BRIDGE.md) |
| Para assistentes de IA | [AGENTS.md](AGENTS.md), [llms.txt](llms.txt) |
| O que mudou (em russo) | [CHANGELOG.md](CHANGELOG.md) |

O pacote é `astraqt-sdk`, no código se escreve `from astra_bot import Bot`, o comando é `astra-bot`.
`pip install astra-bot` instala um pacote sem relação, de outro autor. Se você tem o SDK 1.2.0 do kit para
desenvolvedores, remova-o antes: `pip uninstall astra-bot`.

Testes: `pip install -e sdk/python[dev]`, depois `cd sdk/python` e `python -X utf8 -m pytest -q`.

O SDK é distribuído sob a [Apache 2.0](LICENSE). O próprio programa Astra Qt não faz parte deste repositório.
