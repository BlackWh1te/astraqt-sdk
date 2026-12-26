# Publicação no catálogo

## 1. Preparação

```powershell
astra-bot check --strict        # não pode haver erros; explique os avisos na solicitação
astra-bot pack                  # dist\<id>-<version>.astrabot
```

O que a pasta precisa conter:

- todo o código-fonte (não aceitamos um exe ou uma dll sem os fontes — nós mesmos montamos o exe);
- o `README.md`: o que o bot faz, em qual jogo, de qual tela ele deve ser iniciado, o que cada configuração significa;
- os templates e todos os arquivos que o bot lê;
- o `requirements.txt`, se você precisar de bibliotecas além de numpy, opencv e cryptography.

## 2. O que mudou: histórico de versões

O campo `changelog` do `astra-bot.json`: uma entrada por versão, a mais nova primeiro. O campo é
opcional: sem ele o bot roda, é verificado e é empacotado do mesmo jeito.

```json
"changelog": [
  { "version": "1.2.0", "date": "2026-12-26",
    "ru": ["Бот сам забирает награды", "Меньше промахов на 2400×1080"],
    "en": ["The bot collects rewards by itself", "Fewer misses at 2400×1080"] },
  { "version": "1.1.0", "date": "2026-12-10",
    "ru": ["Новый режим «Ежедневки»"],
    "en": ["New mode: dailies"] }
]
```

Uma entrada tem `version` igual à do manifesto, `date` no formato `2026-12-26` (você pode deixar de fora) e as linhas
por idioma: `ru`, `en`, `de`, `es`, `pt_BR`. Só russo ou só inglês já basta: um jogador com outro idioma vê esse mesmo.
Até 20 linhas, cada uma com até 300 caracteres.

O jogador lê essas linhas antes de atualizar o bot, e no cartão do bot, em "Novidades".
Se você mantém um `changelog`, o `astra-bot check` te lembra da entrada da versão atual e o
`astra-bot pack` a coloca no cartão do catálogo. Deixe as entradas antigas na lista: um jogador que
não atualiza há um tempo vê as mudanças de todas as versões depois da dele.

Como escrevê-las:

- o que mudou para o jogador, não os nomes de arquivos, funções e bibliotecas;
- uma linha por mudança, uma frase curta;
- descreva uma correção de um jeito que fique claro o que parou de atrapalhar.

## 3. A solicitação no site

Preencha a [solicitação](https://astraqt.tech/en/developers/submit) no site do Astra Qt (é preciso ter uma conta). Você pode mandar os fontes:

- como um link para um repositório público do GitHub, com um branch ou uma tag;
- como um link para um arquivo compactado na nuvem: Google Drive, Yandex Disk e outros (acesso "por link"), também para um projeto privado.

Na solicitação: a descrição para o catálogo, de 2 a 5 capturas de tela, as condições (grátis ou pago), um contato para falar com você.

## 4. A revisão

Nós baixamos os fontes em um ambiente isolado, rodamos `astra-bot check --strict`, lemos o código, verificamos como
ele funciona em dispositivos e montamos o exe. A resposta chega à página
de suporte do site e também ao Telegram, se ele estiver vinculado à sua conta: o que ajustar, que o bot foi aprovado ou por
que foi rejeitado.

## 5. Atualizações

Uma versão nova é uma solicitação nova com o mesmo `id`, uma `version` maior e, se você quiser, uma entrada nova no `changelog`.
Depois que ela passa pela revisão, o jogador recebe a atualização sozinho: as atualizações automáticas vêm ligadas.
Ele também pode fazer isso à mão, com o botão "Atualizar" no catálogo ou na pergunta antes de uma execução,
onde ele vê o que mudou em cada versão entre a dele e a nova.

## O que acelera a revisão

- só as permissões de que você realmente precisa;
- um código claro, sem ofuscação e sem baixar código da internet;
- um README com os passos para iniciar o bot;
- uma gravação (`astra-bot record`) das telas em que o bot trabalha: é contra ela que vamos rodá-lo.
