# O que o site do casamento sabe de quem entra nele

**A pergunta (30/11/2026):** eu tenho mania de pensar no que eu entrego só de abrir um site. Aí lembrei que eu mesmo fiz um site que grava tudo o que o visitante faz: o site de casamento de um casal de amigos, com confirmação de presença e lista de presentes. Então resolvi olhar do outro lado do balcão: o que dá pra saber das pessoas com o que um site pequeno, sem Google Analytics, já coleta?

**A página com tudo, em gráficos:** [`pagina.html`](pagina.html) (abre direto no navegador). Os números em texto: [`resumo.md`](resumo.md).

**Análises específicas:** o botão "🏆 análises específicas", embaixo do claro/escuro da `pagina.html`, mostra os 3 primeiros dos rankings de quem abriu e de quem respondeu mais rápido depois do envio, com o celular de cada um (modelo provável, navegador e tela), e os celulares dos 10 mais rápidos: metade é Android, sendo que no total só 21% dos convidados usam Android. Sem nomes: cada convite aparece pelo tamanho e pela onda de envio, e o meu aparece como "o meu convite" (o nome dele fica em `dados/meu-convite.txt`, fora do git).

**Convite a convite:** [`por-convite.html`](por-convite.html) mostra, para cada convite, os aparelhos, as visitas, a linha do tempo de cada visita (inclusive as de antes de a pessoa abrir o link pessoal) e quem abriu e não respondeu. Ela tem nomes, então só funciona no meu PC: lê o `dados/por-convite.js`, que o script grava junto e que fica fora do git. Aqui no GitHub ela aparece vazia.

## O que eu descobri

- **Só 31% dos eventos eram de convidados.** Dos 3.429 eventos da planilha, 2.370 eram meus (construindo e testando desde outubro) e dos noivos conferindo. A parte mais trabalhosa foi separar isso.
- **85 convidados, em 197 visitas, de 05 a 29/11.** 89% entraram pelo celular e 68% por iPhone.
- **O link pessoal funciona:** 35 dos 45 convites responderam pelo site, e a mediana entre abrir o link e responder é de 2,3 minutos. 22 responderam em até 5 minutos e 9 deixaram pra depois (mais de um dia).
- **Dá para saber quando cada convite foi mandado:** os noivos abriam cada link no notebook antes de mandar pelo WhatsApp Web. Foram 3 ondas, a maior em 08/11 (domingo), das 12h47 às 13h58, com 25 convites. Do envio até abrir, a mediana é de 1h38; do envio até responder, 2h21. A pessoa demora pra abrir, mas quando abre, responde em 2 minutos.
- **Sobram 10 convites sem resposta:** 6 abriram o link e não responderam, e 4 nunca abriram.
- **A lista de presentes é muito vista e pouco aberta:** 89 visitas viram a lista, 18 abriram algum presente.
- **As pessoas entram no almoço e no começo da noite** (das 9h às 14h e das 18h às 20h), e o pico foi um domingo, 08/11.
- **No iPhone, a largura da tela entrega o modelo provável.** O mais comum entre os convidados é o iPhone 12/13/14 (17 visitantes), e 18 usam um Pro Max ou Plus. Quem mais volta ao site é o Android (61%), mas isso pode ser o navegador do WhatsApp no iPhone apagando o código a cada visita. Na página pública, grupo de aparelho com menos de 3 pessoas vira "outros".
- **81% dos visitantes ficaram ligados a um nome**, pelo link pessoal do convite. E vale para trás: 11% dos cliques dessas pessoas aconteceram antes de elas abrirem o link, e já têm dono na planilha. É o que acontece quando você faz login num site.

## De onde vêm os dados

Da planilha do site (Google Sheets), que o Apps Script preenche:

| Aba | O que tem |
|---|---|
| `eventos` | cada página vista, clique e etapa: visitante, visita, página, botão, tempo desde a ação anterior, convite, aparelho e tela |
| `convites` | um convidado por linha, com a resposta |
| `confirmacao` | cada resposta enviada pelo site |
| `presentes` | cada presente registrado |

## Como rodar

1. Na planilha: Arquivo → Fazer download → Microsoft Excel (.xlsx). Salvar como `dados/planilha.xlsx`.
2. Rodar:

```bash
python3 analise.py      # grava numeros.js (que a pagina.html desenha) e resumo.md
```

Só Python 3, com a biblioteca padrão: o .xlsx é lido com `zipfile` e `xml`.

## Privacidade

A planilha tem nome, WhatsApp, e-mail e recado dos convidados. Por isso:

- a pasta `dados/` fica fora do git;
- o script só escreve números somados nos arquivos do git: nenhum nome, código de convite, código de visitante ou texto digitado. A parte com nomes vai só para `dados/por-convite.js`, e nem lá entra o que a pessoa digitou (busca, recado), o WhatsApp ou o e-mail;
- botões cujo texto tem o nome de alguém (o botão do convite mostra o nome da família) saem da lista de cliques;
- não ponho aqui o endereço do site nem o nome do casal.

Antes do commit, conferi `numeros.js`, `resumo.md` e `pagina.html` contra todos os nomes, contatos e códigos da planilha.

## Cuidados

- **Quem é equipe é decidido por regra:** o meu PC (Linux), todo aparelho que apareceu antes de 05/11 (a primeira confirmação de um convidado), quem veio da planilha ou do ambiente de teste e as "rajadas" (3 ou mais visitantes novos no mesmo aparelho no mesmo minuto, cada um abrindo um convite diferente). Se um dos noivos trocou de celular depois de 05/11, ele entrou como convidado.
- **Conferido em 30/11:** os meus aparelhos são o iPhone 14 e o PC Linux, os dois presentes desde outubro e fora da conta inteiros. O notebook Windows que abriu dezenas de links em sequência (03, 04, 06 e 08/11) é dos noivos mandando os convites, e também está fora desde 13/10. As sequências de vários links diferentes em poucos minutos foram eu e os noivos testando. As visitas de iPhone perto dos meus horários de teste que sobraram na conta são de convidados abrindo o próprio convite.
- **Visitante não é pessoa:** o código fica no navegador. A mesma pessoa no celular e no computador conta duas vezes, e o navegador de dentro do WhatsApp às vezes não guarda nada entre uma visita e outra.
- **"Sem origem"** é o navegador não contando de onde veio. Os links foram mandados por WhatsApp, então é quase certo que a maior parte veio de lá, mas o dado não diz.
- O tempo até responder vai do primeiro evento com o código do convite até a primeira resposta gravada. Quem respondeu pela busca de nome, sem o link, entra a partir do momento em que o convite apareceu na tela.
- Os dados vão até 29/11/2026.
