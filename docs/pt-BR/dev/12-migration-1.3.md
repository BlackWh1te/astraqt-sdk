# Migrar para o SDK 1.3.0

## Vindo do SDK 1.2.0

Você não precisa mudar o código: um bot sem o campo `workspace` funciona como antes. Confira estes pontos.

| Antes | Agora |
|---|---|
| o `device.touch` respondia `unsupported` | ele funciona: 10 dedos em um celular no Astra Qt e na tela demo, 1 por ADB |
| até 40 configurações | até 120; acima de 40 — defina `"min_host": "1.5.0"` |
| os templates cresciam com o lado maior da tela | crescem com o lado menor, como a interface do próprio jogo; se nada for encontrado, a forma antiga também é tentada |
| os toques funcionavam em `on_stop` | eles ainda funcionam enquanto o bot não tem `workspace`. Com `workspace`, o "Parar" fecha a entrada na hora, e o `on_stop` fica para salvar os dados |

O pacote agora se chama `astraqt-sdk`; no código ainda se escreve `from astra_bot import ...` e o comando ainda é `astra-bot`.
Remova o antigo antes: os dois colocam os arquivos na mesma pasta, e remover o antigo depois quebra o novo.

```powershell
pip uninstall astra-bot
pip install astraqt-sdk
```

A ordem da migração: o SDK novo → `astra-bot check .` → adicionar o `workspace` → testar
na tela demo → testar em um celular. Defina `"min_host": "1.5.0"` se o bot não fizer sentido sem as abas novas.

O Astra Qt 1.4.2 e os mais antigos não conhecem nem `workspace` nem `min_host`: eles iniciam o bot. Então confira isso no bot também (um exemplo para um bot com fila, `workspace.series`):

```python
def on_start(self):
    if not self.series.available:
        self.log.error("É preciso o Astra Qt 1.5.0 ou mais novo")
        self.stop()
```

## Vindo de um controlador externo (uma janela sua ou um painel web)

| No controlador | No Astra Qt |
|---|---|
| uma página web com os botões "Iniciar" e "Parar" | o cabeçalho do espaço de trabalho, sem precisar de código |
| uma lista de personagens e os retratos deles | `workspace.collections`, as imagens dentro do pacote; o usuário pode trocá-las pelas dele |
| contadores de vitórias e derrotas | jogue fora: com `self.series` quem faz a conta é o programa |
| um arquivo com as estatísticas | "Histórico" → "Importar…": um JSON com uma lista de `matches` (`id`, `result`, `hero`, `started_at`); importar de novo não cria duplicatas |
| configurações em um arquivo seu | `settings` com `group`, `unit`, `depends_on`, `scopes` |
| uma escolha de estratégia | `workspace.profiles` + `profiles = {...}` na classe do bot |
| seu próprio ADB e `minitouch` | `self.device.finger()`, a permissão `adb` não é necessária |
| gravação de tela | a aba "Gravações", sem precisar de código |
| captura de janela ou scrcpy | `self.device.frame()`, `screen.max_fps` até 30 |
| um log em um arquivo | `self.log` |

O que ainda não existe:

- abas suas com o layout que você quiser: só as coleções, os campos, as imagens e os botões do esquema;
- mais de 30 quadros por segundo, e quadros direto na memória da placa de vídeo;
- o som do jogo, a área de transferência, as macros e as perguntas à IA a partir do bot;
- vários dispositivos para um mesmo bot de teste;
- uma gravação com precisão melhor que 2 segundos: se outro aplicativo cobrir o jogo e sumir dentro de 2 s, esses quadros podem entrar no vídeo;
- vários dedos por ADB puro;
- trabalhar em segundo plano com o Astra Qt fechado.
