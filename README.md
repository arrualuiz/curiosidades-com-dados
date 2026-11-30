# 📊 Curiosidades com dados

Perguntas que me deram vontade de responder com dados. Vale de tudo: futebol, contas, tempo, o que aparecer. Cada pergunta tem a sua pasta com o script que busca os dados, o resultado e o que eu concluí.

A regra é a mesma em todas: o dado vem de uma fonte pública que dá pra conferir, o script roda de novo do zero e os cuidados ficam escritos junto com a conclusão.

## As perguntas

| Quando | Pergunta | Fonte | Pasta |
|---|---|---|---|
| 30/11/2026 | O árbitro Ramon Abatti Abel aparece demais nos jogos do Grêmio, do Inter e nos Grenais? E como foram esses jogos? | CBF (súmulas) | [`arbitro-ramon-abatti/`](arbitro-ramon-abatti/) |
| 30/11/2026 | O que um site pequeno, feito por mim, fica sabendo de quem entra nele? Os convidados no site de casamento que eu fiz | a planilha do próprio site | [`convidados-no-site-do-casamento/`](convidados-no-site-do-casamento/) |

## Como rodar

Cada pasta tem o seu README com o comando. Até aqui, tudo é Python 3 com a biblioteca padrão, sem instalar nada. O que é baixado fica em `cache/` e os dados com informação pessoal ficam em `dados/`, os dois fora do git.
