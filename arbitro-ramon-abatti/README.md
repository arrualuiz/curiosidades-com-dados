# O Ramon Abatti Abel e a dupla Gre-Nal

**A pergunta (30/11/2026):** o árbitro Ramon Abatti Abel (FIFA, Santa Catarina) apitou Santos 0 x 2 Grêmio em 23/11, com o Grêmio brigando pra não cair. Fiquei com a sensação de que esse cara aparece toda hora nos jogos do Grêmio, do Inter e nos Grenais. Aparece mesmo? E como foram esses jogos, nos resultados e nos cartões?

## O que eu descobri

- **Aparece, sim.** De 2019 a 2026 ele trabalhou em 254 jogos da CBF, 215 deles como árbitro de campo. Foram **18 jogos do Grêmio e 18 do Inter** com ele no apito, e **2 Grenais**: Grêmio 0 x 1 Inter em 22/06/2024, no Couto Pereira, por causa da enchente, e Inter 0 x 0 Grêmio em 27/08/2026, nas quartas da Copa do Brasil. Em 2019 e 2020 ainda esteve em outros 6 jogos da dupla, no VAR ou como quarto árbitro.
- **Com o Grêmio ele não é carrasco.** Em 18 jogos não expulsou ninguém do Grêmio, deu menos amarelos ao Grêmio (1,94 por jogo) do que aos adversários (2,28), e os jogos do Grêmio têm menos cartões (4,2 por jogo) do que a média dele (5,1). O Grêmio fez 8 vitórias, 4 empates e 6 derrotas, 52% de aproveitamento.
- **No Inter ele pesa mais a mão:** 2,94 amarelos por jogo pro Inter contra 2,33 pros adversários. O pior foi Cuiabá 1 x 1 Inter (2022), com 8 amarelos pro Inter. Mesmo assim, o Inter vai melhor com ele: 9 vitórias, 6 empates e 3 derrotas, 61%.
- 2024 e 2025 foram os anos em que ele mais deu cartão, quase 6 amarelos por jogo. Em 2026 caiu pra 4,9.

Tabelas completas, jogo a jogo: [`resumo.md`](resumo.md). Os dados de cada jogo: [`jogos.csv`](jogos.csv).

## De onde vêm os dados

Das páginas oficiais da CBF, sem login:

| Página | O que traz |
|---|---|
| `cbf.com.br/a-cbf/arbitragem/arbitros/16181/AAAA` | os jogos do árbitro no ano, com a função dele (árbitro, AVAR, quarto árbitro) e o placar |
| a página de cada jogo ("Documentos do jogo") | os registros da súmula: gols e cartões, cada um com o clube |

Conferi os totais por ano com o número que a própria CBF mostra no topo da página: 32, 30, 27, 44, 34, 28, 27 e 32 jogos, 254 no total.

## Como rodar

```bash
python3 arbitro.py              # baixa (ou usa o cache/), grava jogos.csv e resumo.md
python3 arbitro.py --atualizar  # baixa tudo de novo
python3 arbitro.py --arbitro 16181 --anos 2019-2026 --clubes 20013,20011
```

Só Python 3, com a biblioteca padrão. Na primeira vez baixa umas 220 páginas, uns 2 minutos. O código do árbitro e dos clubes está no endereço das páginas da CBF, então dá pra trocar de árbitro ou de time.

## Cuidados

- **Clube que virou SAF mudou de código na CBF** (Atlético-MG, Vasco, Coritiba), e a súmula às vezes traz o código antigo. Sem tratar isso, os cartões desses clubes sumiam da conta. O script devolve o código antigo ao time certo.
- A CBF só registra **pênalti convertido**. Pênalti perdido, ou marcado e desmarcado pelo VAR, não aparece.
- Todas as expulsões vêm marcadas como "vermelho por segundo amarelo", então não dá pra separar o vermelho direto.
- Lance polêmico, VAR chamando ou pênalti não marcado não estão nos dados. Aqui só tem o que foi pra súmula.
- Cartões só contam nos jogos em que ele foi o árbitro de campo. No VAR, o cartão não é dele.
- Os dados vão até 30/11/2026.
