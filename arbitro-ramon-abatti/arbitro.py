"""Um árbitro nos jogos de alguns clubes: quantas vezes apitou, resultados e cartões.

Fonte: as páginas oficiais da CBF.
- Página do árbitro por ano: lista todos os jogos e a função dele (árbitro, VAR, quarto árbitro...).
- Página de cada jogo: os registros da súmula (gols e cartões, com o clube de cada um).

Uso:
    python3 arbitro.py                       # Ramon Abatti Abel, Grêmio e Inter, 2019 a 2026
    python3 arbitro.py --atualizar           # baixa tudo de novo (senão usa o cache/)
    python3 arbitro.py --arbitro 16181 --anos 2019-2026 --clubes 20013,20011
"""

import argparse
import csv
import json
import re
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

CBF = "https://www.cbf.com.br"
PASTA = Path(__file__).parent
CACHE = PASTA / "cache"
NOMES = {"20013": "Grêmio", "20011": "Internacional"}


def baixar(caminho, arquivo, atualizar):
    destino = CACHE / arquivo
    if destino.exists() and destino.stat().st_size > 20000 and not atualizar:
        return destino.read_text(encoding="utf-8")
    pedido = urllib.request.Request(CBF + caminho, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(pedido, timeout=60) as resposta:
        html = resposta.read().decode("utf-8")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(html, encoding="utf-8")
    time.sleep(0.3)
    return html


def jogos_do_ano(arbitro, ano, atualizar):
    """Cada card da página do árbitro vira um jogo."""
    html = baixar(f"/a-cbf/arbitragem/arbitros/{arbitro}/{ano}", f"arbitro-{arbitro}-{ano}.html", atualizar)
    jogos = []
    for card in html.split("styles_card-container")[1:]:
        funcao = re.search(r"</div>([^<]+)</div><div class=\"styles_gameCard", card)
        times = [t.strip() for t in re.findall(r'<strong title="([^"]+)">', card)]
        ids = re.findall(r'/times/[^"]*/(\d+)"', card)
        gols = re.findall(r'styles_gol__A_t_q">([^<]*)<', card)
        data = re.search(r"(\d\d)/(\d\d)/(\d{4})", card)
        link = re.search(r'href="(/futebol-brasileiro/jogos/[^"]+)"', card)
        if len(times) < 2 or not data:
            continue
        jogos.append({
            "ano": ano,
            "data": f"{data.group(3)}-{data.group(2)}-{data.group(1)}",
            "competicao": link.group(1).split("/")[3] if link else "",
            "funcao": funcao.group(1).strip() if funcao else "",
            "mandante": times[0], "visitante": times[1],
            "id_mandante": ids[0], "id_visitante": ids[1],
            "gols_mandante": gols[0] if gols else "", "gols_visitante": gols[1] if len(gols) > 1 else "",
            "link": link.group(1) if link else "",
        })
    return jogos


def registros_do_jogo(jogo, atualizar):
    """Cartões e gols da súmula, sem repetir (a página traz os dados mais de uma vez)."""
    arquivo = "jogo-" + jogo["link"].rstrip("/").split("/")[-1] + ".html"
    html = baixar(jogo["link"], arquivo, atualizar).replace('\\"', '"')
    vistos = {}
    for rid, tipo, resultado, clube in re.findall(
        r'\{"id":"(\d+)","tipo":"([A-Z_]+)","resultado":"([^"]*)"[^{}]*?"clube_id":"(\d+)"', html
    ):
        vistos[rid] = (tipo, resultado, clube)
    regs = list(vistos.values())
    # Clube que virou SAF ganhou código novo, mas a súmula às vezes traz o antigo
    # (Atlético-MG 20003 → 62194, Vasco 20012 → 60646, Coritiba 20025 → 61590).
    # O código que não é de nenhum dos dois times vai pro time que não aparece na súmula.
    times = {jogo["id_mandante"], jogo["id_visitante"]}
    estranhos = {c for _, _, c in regs} - times
    faltando = times - {c for _, _, c in regs}
    if len(estranhos) == 1 and len(faltando) == 1:
        antigo, novo = estranhos.pop(), faltando.pop()
        regs = [(t, r, novo if c == antigo else c) for t, r, c in regs]
    return regs


def contar(registros, clube, tipo, resultado):
    return sum(1 for t, r, c in registros if t == tipo and r == resultado and c == clube)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--arbitro", default="16181", help="código do árbitro na CBF (16181 = Ramon Abatti Abel)")
    p.add_argument("--anos", default="2019-2026")
    p.add_argument("--clubes", default="20013,20011", help="códigos dos clubes na CBF (20013 Grêmio, 20011 Inter)")
    p.add_argument("--atualizar", action="store_true")
    a = p.parse_args()
    inicio, fim = (int(x) for x in a.anos.split("-"))
    clubes = a.clubes.split(",")

    jogos = []
    for ano in range(inicio, fim + 1):
        do_ano = jogos_do_ano(a.arbitro, ano, a.atualizar)
        print(f"{ano}: {len(do_ano)} jogos")
        jogos += do_ano

    # Cartões só nos jogos em que ele foi o árbitro de campo (no VAR, o cartão não é dele).
    for j in jogos:
        if j["funcao"] != "Arbitro" or not j["link"]:
            continue
        regs = registros_do_jogo(j, a.atualizar)
        for lado in ("mandante", "visitante"):
            c = j["id_" + lado]
            j["amarelos_" + lado] = contar(regs, c, "PENALIDADE", "AMARELO")
            j["vermelhos_" + lado] = contar(regs, c, "PENALIDADE", "VERMELHO2AMARELO") + contar(regs, c, "PENALIDADE", "VERMELHO")
            j["penaltis_" + lado] = contar(regs, c, "GOL", "PN")
    jogos.sort(key=lambda j: j["data"])

    colunas = ["ano", "data", "competicao", "funcao", "mandante", "gols_mandante", "gols_visitante", "visitante",
               "amarelos_mandante", "amarelos_visitante", "vermelhos_mandante", "vermelhos_visitante",
               "penaltis_mandante", "penaltis_visitante", "id_mandante", "id_visitante", "link"]
    with open(PASTA / "jogos.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, colunas, extrasaction="ignore")
        w.writeheader()
        w.writerows(jogos)

    escrever_resumo(jogos, clubes, inicio, fim)
    print(f"{len(jogos)} jogos em jogos.csv; resumo em resumo.md")


def br(data):
    return "/".join(reversed(data.split("-")))


def escrever_resumo(jogos, clubes, inicio, fim):
    campo = [j for j in jogos if "amarelos_mandante" in j]
    linhas = [f"# Resumo gerado pelo `arbitro.py` ({inicio}–{fim})", "",
              "Gerado a partir das páginas da CBF. Amarelos e expulsões só nos jogos em que ele foi o árbitro de campo.", ""]

    linhas += ["## Por ano", "", "| Ano | Jogos (todas as funções) | Como árbitro | Amarelos por jogo | Expulsões por jogo |",
               "|---|--:|--:|--:|--:|"]
    por_ano = defaultdict(lambda: [0, 0, 0, 0])
    for j in jogos:
        por_ano[j["ano"]][0] += 1
    for j in campo:
        x = por_ano[j["ano"]]
        x[1] += 1
        x[2] += j["amarelos_mandante"] + j["amarelos_visitante"]
        x[3] += j["vermelhos_mandante"] + j["vermelhos_visitante"]
    for ano in sorted(por_ano):
        t, n, am, vm = por_ano[ano]
        linhas.append(f"| {ano} | {t} | {n} | {am / n:.2f} | {vm / n:.2f} |" if n else f"| {ano} | {t} | 0 | – | – |")
    n = len(campo)
    am = sum(j["amarelos_mandante"] + j["amarelos_visitante"] for j in campo)
    vm = sum(j["vermelhos_mandante"] + j["vermelhos_visitante"] for j in campo)
    linhas += [f"| **Tudo** | **{len(jogos)}** | **{n}** | **{am / n:.2f}** | **{vm / n:.2f}** |", ""]

    if len(clubes) == 2:
        classicos = [j for j in jogos if {j["id_mandante"], j["id_visitante"]} == set(clubes)]
        if classicos:
            linhas += ["## Clássicos entre os dois", "", "| Data | Competição | Jogo | Amarelos | Expulsões |", "|---|---|---|---|---|"]
            for j in classicos:
                linhas.append(f"| {br(j['data'])} | {j['competicao']} | {j['mandante']} {j['gols_mandante']} x {j['gols_visitante']} {j['visitante']} "
                              f"| {j.get('amarelos_mandante', '–')} x {j.get('amarelos_visitante', '–')} "
                              f"| {j.get('vermelhos_mandante', '–')} x {j.get('vermelhos_visitante', '–')} |")
            linhas.append("")

    quadro = []
    for clube in clubes:
        nome = NOMES.get(clube, clube)
        dele = [j for j in jogos if clube in (j["id_mandante"], j["id_visitante"])]
        outras = [j for j in dele if j["funcao"] != "Arbitro"]
        linhas += [f"## {nome}", "", "Colunas no formato time x adversário.", "",
                   "| Data | Competição | Jogo | Resultado | Amarelos | Expulsões | Pênaltis convertidos |", "|---|---|---|---|---|---|---|"]
        v = e = d = a_t = a_o = v_t = v_o = p_t = p_o = 0
        for j in dele:
            if j["funcao"] != "Arbitro":
                continue
            lado = "mandante" if j["id_mandante"] == clube else "visitante"
            outro = "visitante" if lado == "mandante" else "mandante"
            gt, go = int(j["gols_" + lado]), int(j["gols_" + outro])
            res = "V" if gt > go else "E" if gt == go else "D"
            v += res == "V"; e += res == "E"; d += res == "D"
            a_t += j["amarelos_" + lado]; a_o += j["amarelos_" + outro]
            v_t += j["vermelhos_" + lado]; v_o += j["vermelhos_" + outro]
            p_t += j["penaltis_" + lado]; p_o += j["penaltis_" + outro]
            linhas.append(f"| {br(j['data'])} | {j['competicao']} | {j['mandante']} {j['gols_mandante']} x {j['gols_visitante']} {j['visitante']} "
                          f"| {res} | {j['amarelos_' + lado]} x {j['amarelos_' + outro]} | {j['vermelhos_' + lado]} x {j['vermelhos_' + outro]} "
                          f"| {j['penaltis_' + lado]} x {j['penaltis_' + outro]} |")
        n = v + e + d
        if outras:
            linhas += ["", "Em outras funções (VAR, AVAR, quarto árbitro): " +
                       "; ".join(f"{br(j['data'])} {j['mandante']} {j['gols_mandante']} x {j['gols_visitante']} {j['visitante']} ({j['funcao']})" for j in outras) + "."]
        linhas.append("")
        if n:
            quadro.append((nome, n, v, e, d, (3 * v + e) / (3 * n), a_t / n, a_o / n, v_t, v_o, p_t, p_o))

    if quadro:
        linhas += ["## Cruzando os números (só como árbitro de campo)", "",
                   "| Clube | Jogos | V-E-D | Aproveitamento | Amarelos do time/jogo | Amarelos do adversário/jogo | Expulsões time x adv. | Pênaltis time x adv. |",
                   "|---|--:|---|--:|--:|--:|---|---|"]
        for nome, n, v, e, d, apr, at, ao, vt, vo, pt, po in quadro:
            linhas.append(f"| {nome} | {n} | {v}-{e}-{d} | {apr:.0%} | {at:.2f} | {ao:.2f} | {vt} x {vo} | {pt} x {po} |")
        linhas.append("")

    (PASTA / "resumo.md").write_text("\n".join(linhas), encoding="utf-8")


if __name__ == "__main__":
    main()
