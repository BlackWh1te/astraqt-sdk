# Início rápido

## 1. Instalação

Você precisa do Python 3.10 ou mais novo e de um celular com a depuração USB ligada (ou de um emulador: BlueStacks, LDPlayer, MuMu…).

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install astraqt-sdk          # offline: o arquivo .whl do kit para desenvolvedores (pasta sdk)
astra-bot info                   # versão, se o adb foi encontrado
astra-bot devices                # seu celular precisa estar no estado device
```

O SDK encontra o `adb` sozinho: ao lado do Astra Qt, no Android SDK, no PATH. Se ele não achar nenhum,
aponte o caminho com `--adb caminho\para\adb.exe`.

## 2. Um bot novo

```powershell
astra-bot new nick.coin-farm --game com.example.game
```

Você ganha uma pasta `coin-farm`:

```
coin-farm/
  astra-bot.json   manifesto: nome, configurações, modos, permissões
  main.py          o código do bot
  README.md        descrição para os usuários
  templates/       imagens dos botões a procurar na tela
```

O `id` (`nick.coin-farm`) é o nome único do bot: `autor.nome`, letras latinas, dígitos, `. - _`.
Você vê o pacote do jogo (`com.example.game`) no endereço da página do jogo no Google Play.

## 3. Um template de botão

```powershell
astra-bot shot -o shots\game.png                                   # captura de tela
astra-bot crop shots\game.png 840 1630 400 120 -o coin-farm\templates\button.png
```

`X Y W H` é o canto superior esquerdo, a largura e a altura do botão em pixels da captura de tela.
O Paint ajuda a ler esses números: ponha o mouse em um canto e as coordenadas aparecem embaixo na janela.
O `crop` vai te dizer o tamanho base da captura: escreva-o em `screen` no manifesto e os templates
passam a se ajustar sozinhos a celulares com outra resolução.

## 4. O código

```python
from astra_bot import Bot, run, vision

class CoinFarm(Bot):
    def loop(self):
        frame = self.device.frame()                       # um quadro novo
        button = vision.find(frame, "templates/button.png")
        if button:
            self.device.tap(button)                       # toca no centro do que foi encontrado
            self.status("Tocando", done=self.counter("done", 1))
        self.sleep(self.settings["delay"])                # uma pausa; "Parar" a interrompe na hora

if __name__ == "__main__":
    run(CoinFarm)
```

## 5. Rodar

```powershell
astra-bot run coin-farm                         # Ctrl+C para parar
astra-bot run coin-farm --set delay=0.5 -v      # uma configuração e um log detalhado (print() também aparece)
```

## 6. Dentro do Astra Qt

"Bots" → "Meus bots" → "+ Adicionar bot" → escolha a pasta `coin-farm`. O bot ganha o selo "TESTE", o formulário de
configurações do manifesto, o log e o status. Bots de teste por plano: Basic 1, Plus 2, Pro 3, Max 5.

## Em seguida

- Deixe o celular em paz e rode o bot contra uma gravação: [ferramentas](04-tools.md).
- Depure junto com um modelo de IA por MCP: [ferramentas → MCP](04-tools.md#mcp).
- Publique-o: [publicação](06-publishing.md).
