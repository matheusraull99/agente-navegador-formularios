# agente-navegador-formularios

Um agente que preenche formulários que nunca viu — e depois confere se o que ele
enviou é o que o portal realmente gravou.

## O problema

O mesmo cadastro precisa ser lançado em cinco portais diferentes. É o mesmo CNPJ,
a mesma razão social, o mesmo valor e a mesma data — mas cada portal tem o seu
formulário. Um chama o campo de "CNPJ", outro de "CNPJ do emitente", o terceiro
de "Documento" e nem coloca `<label>` (só `aria-label`). Um pede a UF num
`select`, outro num campo de texto de 2 caracteres. Um só mostra o CNPJ do
tomador depois que você escolhe "prestação de serviço".

A saída óbvia é escrever um robô por portal. Ela não escala: são cinco bases de
seletores para manter, e cada vez que um portal mexe no HTML alguém perde a
manhã. Pior: os cinco robôs erram do mesmo jeito. O clássico é jogar
`12.345.678/0001-90` num campo com `maxlength="14"` — o navegador aceita, corta
em 14 caracteres e grava `12.345.678/000`. HTTP 200, tela verde, dado errado.

E existe um segundo erro, mais silencioso ainda: tratar "enviei" como "deu
certo". O portal responde 200, mostra "Protocolo registrado", e mesmo assim
truncou a razão social em 20 caracteres. Se ninguém abre a tela de confirmação e
compara campo a campo, esse lançamento entra como sucesso no relatório do robô.

## Como funciona

Não existe roteiro por portal. O ciclo é sempre o mesmo:

1. **Ler a página como evidência.** Cada campo do formulário vira um objeto com
   tudo o que a página diz sobre ele: rótulo, `name`, `placeholder`, `aria-label`
   e o texto vizinho, mais as restrições declaradas (`maxlength`, `type`,
   máscara, opções de `select`).
2. **Casar dado com campo por pontuação.** Cada dado do cadastro carrega os
   termos pelos quais os portais costumam chamá-lo. A pontuação é a sobreposição
   de tokens (sem acento, sem pontuação, sem preposições) multiplicada pelo peso
   da fonte — rótulo vale mais que `placeholder`. Cada campo fica com um dado, e
   cada dado com um campo.
3. **Não chutar.** Campo visível cuja melhor evidência ficou abaixo do limiar
   (0.55) não é preenchido: volta como pendência para um humano decidir.
4. **Respeitar o formato antes de digitar.** O valor é adaptado ao campo:
   pontuação removida quando o `maxlength` não cabe, máscara aplicada quando o
   campo declara uma, opção de `select` escolhida por `value` ou por rótulo. Se
   não dá para adaptar sem mentir, o agente recusa em vez de truncar calado.
5. **Reavaliar depois de preencher.** Preencher um campo pode fazer outro
   aparecer. Em vez de seguir uma lista fixa, o agente relê a página e, se
   surgiu campo novo, roda o casamento de novo só para ele.
6. **Conferir depois de enviar.** O agente lê a tela de confirmação e compara o
   que mandou com o que o portal diz que gravou, por essência (dois CNPJs com
   pontuação diferente são o mesmo CNPJ; uma razão social truncada não é a mesma
   razão social). Divergiu, é falha — mesmo com HTTP 200.
7. **Aprender o portal.** Só o mapeamento que passou na conferência é salvo,
   junto com uma impressão digital do formulário. Na próxima execução o agente
   aplica o mapa direto: determinístico, zero pontuação. Se o portal mexeu no
   formulário, a impressão muda e ele volta a pensar.

Os quatro portais-mock (`portais/servidor.py`) sobem em `http.server` da
biblioteca padrão e existem para ser diferentes de propósito: `alfa` com rótulos
diretos, `beta` com a ordem trocada e CNPJ de 14 dígitos, `gama` sem `<label>` e
com campo condicional, `delta` com máscara, um campo que não corresponde a nada
do cadastro e um servidor que trunca a razão social devolvendo 200.

## Como rodar

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m playwright install chromium

python demo.py               # Playwright headless (padrão, nenhuma janela)
python demo.py --simulado    # sem navegador: urllib + html.parser
python -m unittest discover -s tests -v
```

## Números da execução real

- 20 campos preenchidos em 4 formulários diferentes, 0 seletor escrito à mão.
- 42 pares (dado, campo) pontuados na 1ª passada; 10 na 2ª — os 3 portais
  aprovados usam o mapa aprendido e não pontuam nada.
- 3 portais de 4 aprovados na conferência pós-envio. O 4º devolveu HTTP 200 e
  "Protocolo registrado" tendo truncado a razão social: marcado como falha.
- 1 campo devolvido para decisão humana (melhor evidência 0.33, limiar 0.55).
- 47 testes, todos sem browser.

## Decisões de projeto

- **O casamento é explicável, não mágico.** Cada decisão carrega score, fonte e a
  evidência que a produziu. Numa auditoria dá para dizer por que o CNPJ foi
  parar naquele campo.
- **O limiar é uma escolha de risco, não um detalhe.** Preferi um agente que
  pede ajuda em 1 campo a um que preenche os 5 e erra 1 em silêncio.
- **Envio errado não vira aprendizado.** O mapa só é salvo depois da conferência
  pós-envio passar; o portal que reprovou continua sendo repensado toda vez.
- **A impressão digital do formulário invalida o mapa.** É o que impede o agente
  de aplicar um mapa velho num formulário que mudou.
- **O núcleo não conhece navegador.** Casamento, formato, verificação e memória
  trabalham sobre HTML em texto — por isso os 47 testes rodam sem abrir nada.

## Limitações

- O casamento é heurístico e depende de a página nomear os campos em algum lugar.
  Formulário em `canvas`, ou com rótulo em imagem, não é resolvido aqui.
- O dicionário de termos é escrito à mão; um portal com jargão muito próprio vai
  gerar pendência até alguém confirmar o mapeamento uma vez.
- A conferência pós-envio depende de o portal mostrar o valor gravado. Portal que
  só devolve "OK" sem repetir o dado é tratado como envio não comprovado.
- Os portais-mock são simplificações: não há login, captcha, iframe nem upload.

## Por que isso importa numa vaga de RPA

Manter cinco robôs quase iguais é a dívida mais comum de um time de automação, e
ela cresce sozinha. O que se pede na prática é um agente que leia a tela, decida
com critério declarado, admita quando não sabe e prove que o dado chegou inteiro
do outro lado. É exatamente essa a diferença entre um robô que "roda" e um robô
em que alguém confia para lançar dado fiscal.

---

MIT. Todos os dados, empresas e portais deste repositório são fictícios.
