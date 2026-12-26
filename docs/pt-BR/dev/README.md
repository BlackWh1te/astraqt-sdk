# Bots para o Astra Qt — guia do desenvolvedor

English: [English version](../../en/dev/README.md)

O Astra Qt é um programa para jogar jogos de celular no PC, e também é uma **ferramenta para desenvolvedores de bots**.
Tudo o que o programa sabe fazer (transmissão rápida da tela, toques, perfis de teclas, gravação, painéis seus)
fica aberto ao seu bot através do motor. Você escreve só a lógica: o que procurar na tela e onde tocar.

## Por onde começar

1. [Início rápido](01-quickstart.md) — seu primeiro bot em 10 minutos.
2. [O manifesto astra-bot.json](02-manifest.md) — nome, configurações, modos, permissões.
3. [API do bot](03-api.md) — `self.device`, `vision`, `self.app`, status, eventos, parada.
4. [Ferramentas](04-tools.md) — capturas de tela, templates, gravações, rodar sem celular, MCP para modelos de IA.
5. [Bots de teste e verificados](05-test-and-verified.md) — licenças, limites dos planos.
6. [Publicação](06-publishing.md) — como entrar no catálogo e ganhar dinheiro.
7. [Regras](07-rules.md) — o que pode e o que não pode.
8. [Erros das ferramentas](08-errors.md) — códigos de erro do MCP: o que significam e o que fazer.
9. [Painéis do bot](09-ui.md) — sua própria janela com interruptores e um log dentro do Astra Qt, mais formas de depuração.
10. [A assinatura do jogador](10-plan-and-hours.md) — plano, horas e níveis: o que dar no Basic, no Plus, no Pro e no Max.
11. [O espaço de trabalho](11-workspace.md) — heróis, a fila, metas, histórico, dois dedos, a tela demo, uma rede neural em um `.venv`.
12. [Migrar para o SDK 1.3.0](12-migration-1.3.md) — do SDK antigo e do seu próprio controlador.
13. [Um bot para todas as telas](13-any-screen.md) — `self.screen`: as coordenadas do seu celular na tela de qualquer jogador.

Se você faz o seu próprio jogo, existe o [Astra Game Bridge](../../en/GAME_BRIDGE.md): o bot recebe o estado do mundo
direto do jogo. O protocolo para bots escritos em outras linguagens é o [PROTOCOL.md](../../en/PROTOCOL.md) e o
[WORKSPACE.md](../../en/WORKSPACE.md).

## Como funciona

```
 Seu bot (Python + SDK)  ⇄  Astra Qt (ou astra-bot run)  ⇄  celular / emulador
        lógica             quadros, toques, licença,            jogo
                           configurações, log, status
```

Um bot é um processo separado. O Astra Qt o inicia, entrega os quadros da tela e executa os toques, mostra o
formulário de configurações, o log e o status, e para o bot quando o botão é apertado. O bot nunca vê as suas
senhas nem os seus tokens da Astra.

## Estado atual

| Parte | Pronto |
|---|---|
| SDK `astra_bot`, CLI `astra-bot`, execução por ADB, gravações, MCP | sim |
| A página "Bots" no Astra Qt (bots de teste e verificados) | sim, Astra Qt 1.3.0 e mais novos; painéis de bots — 1.3.1 e mais novos; o espaço de trabalho — 1.5.0 |
| O catálogo dentro do Astra Qt | sim, Astra Qt 1.4.2 e mais novos |
| [As solicitações no site](https://astraqt.tech/en/developers/submit) | sim |

Você também pode desenvolver e testar um bot sem o Astra Qt, com `astra-bot run`: ele se comporta exatamente como
o Astra Qt (mesmo protocolo, mesma licença de teste, mesmas verificações nos toques).
