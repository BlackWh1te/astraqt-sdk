# Regras

Estas regras são verificadas na hora de publicar. Um bot de teste é o seu próprio código no seu próprio PC, mas é
melhor seguir as regras desde o começo: senão o bot não vai ser aceito no catálogo.

## Não pode

- Ler ou alterar a memória de processos, injetar código em jogos e aplicativos (injection, hooks), burlar
  anticheats e proteções de jogos.
- Dar vantagem injusta sobre outros jogadores em um modo competitivo: aimbots, destacar adversários,
  anti-recuo e coisas do tipo. Um bot que joga o jogo inteiro pelo usuário contra outras pessoas (cartas, jogos de tabuleiro) é
  aceito: o cartão dele avisa que o jogo pode banir a conta.
- Fazer compras com dinheiro de verdade, confirmar pagamentos, gastar moeda premium sem o usuário ligar
  isso explicitamente.
- Escrever para outros jogadores em nome do usuário, mandar spam.
- Ler senhas, cookies ou arquivos do usuário fora da pasta do bot; mandar os dados do usuário para qualquer lugar
  sem ele saber.
- Baixar e rodar código da internet, esconder código (ofuscação, trechos criptografados).
- Interceptar o teclado e o mouse do PC (o bot tem um celular — trabalhe com ele).

## Obrigatório

- Fazer só o que a descrição e o README dizem.
- Pedir só as permissões necessárias; explicar o `adb` e o `network` na solicitação.
- Parar direito: `self.sleep` no lugar de `time.sleep`, nada de laços infinitos sem pausas.
- Lembrar que a automação pode violar as regras de um jogo específico. A responsabilidade por usar um bot é
  de quem o usa, mas nós não publicamos bots que prejudicam outros jogadores.
