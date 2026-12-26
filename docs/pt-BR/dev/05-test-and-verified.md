# Bots de teste e verificados

| | Teste | Verificado |
|---|---|---|
| Como ele aparece | "Bots → Meus bots → + Adicionar bot" | do catálogo da Astra, depois da revisão |
| Quem pode rodar | só quem o adicionou, neste PC | todo mundo que tem acesso ao bot no catálogo |
| Licença | uma de teste, feita no seu PC, sem o servidor da Astra | do servidor da Astra |
| Dispositivos ao mesmo tempo | 1 | quantos as condições do bot permitirem |
| No programa | o selo "TESTE", um aviso antes da primeira execução | a marca "Verificado pela Astra" |
| Pode ser vendido | não | sim |

## Quantos bots de teste

| Plano | Bots de teste |
|---|---|
| sem assinatura | os bots de teste não rodam |
| Basic | 1 |
| Plus | 2 |
| Pro | 3 |
| Max | 5 |

Um bot de teste fica preso à sua conta e ao seu PC. Em outro PC você tem que adicioná-lo de novo, e lá ele vai
ocupar uma vaga do limite. O `astra-bot run` não olha o plano: ele é uma ferramenta de desenvolvimento.

## A licença no código

Não há nada a fazer: o SDK recebe e confere a licença sozinho. Sem uma licença válida o bot para
com o código de saída 2 (`no_licence`). Para testar esse comportamento: `astra-bot run --no-ticket`.

A build verificada nós montamos a partir dos seus fontes. Ela aceita só as licenças do servidor da Astra, então
não dá para iniciá-la como bot de teste para fugir das condições do catálogo.
