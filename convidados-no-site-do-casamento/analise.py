"""O que um site pequeno, feito por mim, fica sabendo de quem entra nele.

Fonte: a planilha do site de casamento que eu fiz (Google Sheets + Apps Script). O site grava cada página vista,
cada clique e cada etapa da confirmação de presença e dos presentes na aba `eventos`.

A planilha tem nome, WhatsApp, e-mail e recado dos convidados. Por isso ela fica em `dados/`, fora do git, e o
script só escreve números somados: nenhum nome, código de convite, código de visitante ou texto digitado sai daqui.

Uso:
    python3 analise.py                        # lê dados/planilha.xlsx, grava numeros.js e resumo.md
    python3 analise.py --planilha outra.xlsx
"""

import argparse
import json
import re
import statistics
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

PASTA = Path(__file__).parent
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
COLUNAS_DE_DATA = {"data_hora", "abriu_link_em", "respondido_em"}

# A primeira confirmação de um convidado foi em 05/11. Antes disso, só eu e os noivos testando.
ABERTURA = datetime(2026, 11, 5)
# Origens que só a equipe tem: a página de telas do projeto, o PC, o painel da Vercel e a própria planilha
ORIGENS_DA_EQUIPE = {"telas.html", "vercel.com", "docs.google.com"}
SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


# ---------- Ler o .xlsx só com a biblioteca padrão ----------

def ler_xlsx(caminho):
    """{aba: [dict por linha]}, com as colunas de data convertidas em datetime."""
    with zipfile.ZipFile(caminho) as z:
        textos = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
                textos.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
        livro = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        alvo = {r.get("Id"): r.get("Target") for r in rels}
        abas = {}
        for aba in livro.find("m:sheets", NS):
            arquivo = alvo[aba.get(REL)].lstrip("/")
            arquivo = arquivo if arquivo.startswith("xl/") else "xl/" + arquivo
            abas[aba.get("name")] = linhas(ET.fromstring(z.read(arquivo)), textos)
        return abas


def coluna(ref):
    n = 0
    for letra in re.match(r"[A-Z]+", ref).group():
        n = n * 26 + ord(letra) - 64
    return n - 1


def valor(c, textos):
    tipo, v = c.get("t"), c.find("m:v", NS)
    if tipo == "inlineStr":
        return "".join(t.text or "" for t in c.iter(f"{{{NS['m']}}}t"))
    if v is None:
        return None
    if tipo == "s":
        return textos[int(v.text)]
    if tipo == "b":
        return v.text == "1"
    if tipo in ("str", "e"):
        return v.text
    return float(v.text)


def linhas(folha, textos):
    grade = []
    for linha in folha.iter(f"{{{NS['m']}}}row"):
        celulas = {coluna(c.get("r")): valor(c, textos) for c in linha.findall("m:c", NS)}
        if celulas:
            grade.append([celulas.get(i) for i in range(max(celulas) + 1)])
    if not grade:
        return []
    cabecalho = [str(h) if h is not None else "" for h in grade[0]]
    saida = []
    for g in grade[1:]:
        if not any(x not in (None, "") for x in g):
            continue
        d = {h: (g[i] if i < len(g) else None) for i, h in enumerate(cabecalho) if h}
        for k in COLUNAS_DE_DATA & d.keys():
            if isinstance(d[k], float):
                d[k] = datetime(1899, 12, 30) + timedelta(days=d[k])
        saida.append(d)
    return saida


# ---------- Separar convidados da equipe ----------

def detalhes(e):
    try:
        return json.loads(e.get("detalhes") or "{}")
    except ValueError:
        return {}


def separar_equipe(eventos):
    """{visitante: motivo} de quem é equipe (eu e os noivos), não convidado."""
    por_visitante = defaultdict(list)
    for e in eventos:
        por_visitante[e["visitante"]].append(e)
    primeiro = {v: min(e["data_hora"] for e in es) for v, es in por_visitante.items()}
    equipe = {}
    for v, es in por_visitante.items():
        if any(str(e.get("aparelho", "")).startswith("Linux") for e in es):
            equipe[v] = "o meu PC (Linux)"
        elif primeiro[v] < ABERTURA:
            equipe[v] = "testes antes de abrir aos convidados"
        elif any(detalhes(e).get("teste") or "test" in str(e.get("alvo") or "").lower()
                 or detalhes(e).get("referencia") in ORIGENS_DA_EQUIPE
                 or str(detalhes(e).get("referencia", "")).startswith("localhost") for e in es):
            equipe[v] = "veio da planilha ou do ambiente de teste"
    # Rajada: 3 ou mais visitantes novos no mesmo aparelho em 1 minuto, cada um abrindo um convite diferente.
    # É alguém conferindo os links da planilha numa janela anônima, não 3 famílias ao mesmo tempo.
    novos = sorted((primeiro[v], por_visitante[v][0]["aparelho"], v) for v in por_visitante if v not in equipe)
    for i, (t, aparelho, _) in enumerate(novos):
        grupo = [w for (t2, a2, w) in novos if a2 == aparelho and timedelta(0) <= t2 - t <= timedelta(minutes=1)]
        if len(grupo) >= 3:
            for w in grupo:
                equipe.setdefault(w, "links conferidos em sequência")
    return equipe


# ---------- Modelo provável do iPhone pela largura da tela ----------

# No iPhone, a largura da página em pé (em px de CSS) é a mesma para toda a família de tela.
# Com o "Zoom de tela" ligado (Ajustes → Tela e Brilho), o iPhone finge ser um modelo menor.
MODELOS_IPHONE = {
    320: "iPhone SE 1ª geração (ou outro com zoom de tela)",
    375: "iPhone SE 2ª/3ª, 6 a 8, X, XS, 11 Pro ou mini",
    390: "iPhone 12, 13, 14 ou 16e",
    393: "iPhone 14 Pro, 15, 15 Pro ou 16",
    402: "iPhone 16 Pro, 17 ou 17 Pro",
    414: "iPhone XR, 11, XS Max, 11 Pro Max ou Plus antigo",
    420: "iPhone Air",
    428: "iPhone 12/13 Pro Max ou 14 Plus",
    430: "iPhone 14 Pro Max, 15 Plus, 15 Pro Max ou 16 Plus",
    440: "iPhone 16 Pro Max ou 17 Pro Max",
}
MINIMO_DO_GRUPO = 3  # na página pública, grupo com menos gente que isso vira "outros"


def tela_em_pe(es):
    """(largura, altura) mais usada com o aparelho em pé; se nunca ficou em pé, a mais usada."""
    telas = Counter(str(e.get("tela") or "") for e in es)
    medidas = []
    for t, _ in telas.most_common():
        try:
            w, h = (int(x) for x in t.split("x"))
            medidas.append((w, h))
        except ValueError:
            pass
    em_pe = [m for m in medidas if m[0] < m[1]]
    return (em_pe or medidas or [(0, 0)])[0]


def modelo(aparelho, largura):
    if str(aparelho).startswith("iPhone"):
        return MODELOS_IPHONE.get(largura, f"iPhone com largura {largura} px (zoom ou janela dividida)")
    return ""


def grupo_publico(aparelho, largura):
    sistema = str(aparelho).split(" · ")[0]
    if sistema == "iPhone":
        return MODELOS_IPHONE.get(largura, "iPhone de largura incomum")
    return {"Android": "celular Android", "Windows": "computador Windows", "Mac": "Mac"}.get(sistema, "outros")


# ---------- Envio dos convites ----------

# Os noivos mandaram os links pelo WhatsApp Web do notebook (Windows) e abriam cada link antes de mandar.
# Então o envio de um convite é a última vez que um aparelho Windows da equipe abriu aquele link
# antes de o convidado abrir pela primeira vez. Sequências antigas (testes) são superadas pelas mais novas.
FAIXAS_ENVIO = [("até 5 min", 5), ("5 a 30 min", 30), ("30 min a 2 h", 120), ("2 h a 1 dia", 1440),
                ("mais de 1 dia", float("inf"))]


def envios(eventos, equipe, convites_ids):
    """{convite: (envio, primeira abertura do convidado ou None)}"""
    primeira = {}
    for e in eventos:
        cid = str(e.get("convite_id") or "")
        if e["visitante"] not in equipe and cid in convites_ids:
            primeira.setdefault(cid, e["data_hora"])
    do_notebook = defaultdict(list)
    for e in eventos:
        cid = str(e.get("convite_id") or "")
        if e["visitante"] in equipe and str(e.get("aparelho", "")).startswith("Windows") and cid in convites_ids:
            do_notebook[cid].append(e["data_hora"])
    saida = {}
    for cid, ts in do_notebook.items():
        antes = [t for t in ts if cid not in primeira or t <= primeira[cid]]
        if antes:
            saida[cid] = (max(antes), primeira.get(cid))
    return saida, primeira


def por_faixa(minutos):
    c = Counter()
    for m in minutos:
        c[next(n for n, limite in FAIXAS_ENVIO if m <= limite)] += 1
    return [{"faixa": n, "convites": c[n]} for n, _ in FAIXAS_ENVIO]


def ondas(momentos, intervalo_min=60):
    """Agrupa os envios: um novo bloco começa depois de mais de 1 hora sem envio."""
    blocos = []
    for t in sorted(momentos):
        if blocos and (t - blocos[-1][-1]).total_seconds() / 60 <= intervalo_min:
            blocos[-1].append(t)
        else:
            blocos.append([t])
    return [{"dia": b[0].strftime("%d/%m"), "semana": SEMANA[b[0].weekday()], "de": b[0].strftime("%H:%M"),
             "ate": b[-1].strftime("%H:%M"), "convites": len(b)} for b in blocos]


def meu_convite():
    """O nome do meu convite fica em dados/meu-convite.txt (fora do git), para ele não aparecer no código."""
    arquivo = PASTA / "dados" / "meu-convite.txt"
    return arquivo.read_text(encoding="utf-8").strip() if arquivo.exists() else ""


def top3(enviados, por_convite, medida, detalhe, quantos=3):
    """Os primeiros de um ranking SEM NOMES: tamanho do convite, onda, celular e tempos. O meu aparece como 'o meu convite'."""
    meu = meu_convite()
    lista = []
    for cid, (t, p) in enviados.items():
        m = medida(cid, t, p)
        if m is None:
            continue
        ps = por_convite[cid]
        eh_meu = bool(meu) and str(ps[0].get("convite_nome") or "").strip() == meu
        n = len(ps)
        lista.append({"minutos": round(m, 1), "meu": eh_meu,
                      "quem": "o meu convite" if eh_meu else f"convite de {n} pessoa{'s' if n > 1 else ''}",
                      "onda": f"onda de {['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo'][t.weekday()]}",
                      **detalhe(cid)})
    return sorted(lista, key=lambda x: x["minutos"])[:quantos]


# ---------- As contas ----------

def pct(a, b):
    return round(100 * a / b) if b else 0


def mediana(xs):
    return round(statistics.median(xs), 1) if xs else None


def analisar(abas):
    eventos = sorted((e for e in abas["eventos"] if isinstance(e.get("data_hora"), datetime)),
                     key=lambda e: e["data_hora"])
    convites = abas["convites"]
    confirmacoes = [c for c in abas["confirmacao"] if isinstance(c.get("data_hora"), datetime)]
    presentes = [p for p in abas["presentes"] if isinstance(p.get("data_hora"), datetime) and p.get("presente_id")]

    equipe = separar_equipe(eventos)
    ev = [e for e in eventos if e["visitante"] not in equipe]
    ev_equipe = [e for e in eventos if e["visitante"] in equipe]
    motivos = Counter(equipe.values())
    eventos_por_motivo = Counter(equipe[e["visitante"]] for e in ev_equipe)

    visitantes = defaultdict(list)
    sessoes = defaultdict(list)
    for e in ev:
        visitantes[e["visitante"]].append(e)
        sessoes[e["sessao"]].append(e)

    # Nomes que não podem aparecer nem nos rótulos de clique (o botão do convite leva o nome da família)
    nomes = {str(c.get(k) or "").strip().lower() for c in convites for k in ("convite_nome", "pessoa")} - {""}
    partes = {p for n in nomes for p in re.split(r"\s+", n) if len(p) >= 4}

    def tem_nome(texto):
        t = str(texto or "").lower()
        return any(n in t for n in nomes) or any(re.search(rf"\b{re.escape(p)}\b", t) for p in partes)

    # --- Limpeza ---
    limpeza = {
        "eventos_total": len(eventos),
        "eventos_equipe": len(ev_equipe),
        "eventos_convidados": len(ev),
        "visitantes_total": len({e["visitante"] for e in eventos}),
        "visitantes_equipe": len(equipe),
        "visitantes_convidados": len(visitantes),
        "sessoes_convidados": len(sessoes),
        "motivos": [{"motivo": m, "visitantes": motivos[m], "eventos": eventos_por_motivo[m]}
                    for m in sorted(motivos, key=lambda m: -eventos_por_motivo[m])],
        "de": min(e["data_hora"] for e in ev).strftime("%d/%m/%Y"),
        "ate": max(e["data_hora"] for e in ev).strftime("%d/%m/%Y"),
    }

    # --- Convites (a lista real) ---
    por_convite = defaultdict(list)
    for c in convites:
        por_convite[str(c["convite_id"])].append(c)
    abertos = {str(e["convite_id"]) for e in ev if e.get("convite_id")} & por_convite.keys()
    pelo_site = {str(c["convite_id"]) for c in confirmacoes} & por_convite.keys()
    respondidos = {cid for cid, ps in por_convite.items() if any(p.get("vai") for p in ps)}
    pessoas_vai = Counter(str(c.get("vai") or "sem resposta") for c in convites)
    tamanhos = Counter(len(ps) for ps in por_convite.values())
    funil_convites = {
        "convites": len(por_convite),
        "pessoas": len(convites),
        "abriram_o_link": len(abertos),
        "responderam_pelo_site": len(pelo_site),
        "resposta_so_na_planilha": len(respondidos - pelo_site),
        "sem_resposta": len(set(por_convite) - respondidos),
        "pessoas_sim": pessoas_vai.get("SIM", 0),
        "pessoas_nao": pessoas_vai.get("NÃO", 0),
        "pessoas_sem_resposta": pessoas_vai.get("sem resposta", 0),
        "abriram_e_nao_responderam": len(abertos - respondidos),
        "tamanho_dos_convites": [{"pessoas": k, "convites": tamanhos[k]} for k in sorted(tamanhos)],
    }

    # Tempo entre abrir o convite (primeiro evento com o código) e a primeira resposta gravada
    primeira_abertura = {}
    for e in ev:
        cid = str(e.get("convite_id") or "")
        if cid in por_convite and cid not in primeira_abertura:
            primeira_abertura[cid] = e["data_hora"]
    primeira_resposta = {}
    for c in sorted(confirmacoes, key=lambda c: c["data_hora"]):
        primeira_resposta.setdefault(str(c["convite_id"]), c["data_hora"])
    esperas = [(primeira_resposta[c] - primeira_abertura[c]).total_seconds() / 60
               for c in primeira_resposta if c in primeira_abertura and primeira_resposta[c] >= primeira_abertura[c]]
    faixas = [("até 5 min", 5), ("5 a 30 min", 30), ("30 min a 1 dia", 1440), ("mais de 1 dia", float("inf"))]
    contagem, antes = Counter(), 0
    for m in esperas:
        for nome, limite in faixas:
            if m <= limite:
                contagem[nome] += 1
                break
    respostas_por_pessoa = Counter((str(c["convite_id"]), str(c.get("pessoa"))) for c in confirmacoes)
    tempo_resposta = {
        "convites_medidos": len(esperas),
        "mediana_min": mediana(esperas),
        "faixas": [{"faixa": n, "convites": contagem[n]} for n, _ in faixas],
        "linhas_de_resposta": len(confirmacoes),
        "pessoas_que_mudaram_ou_repetiram": sum(1 for n in respostas_por_pessoa.values() if n > 1),
        "voltaram_pra_ver_a_resposta": len({e["visitante"] for e in ev if e["evento"] == "rsvp_resposta_anterior_carregada"}),
    }

    # --- O caminho dentro do site (por sessão) ---
    def sessoes_com(cond):
        return len({e["sessao"] for e in ev if cond(e)})

    funil_rsvp = [
        {"etapa": "abriu a confirmação de presença", "sessoes": sessoes_com(lambda e: e["pagina"] == "confirmar-presenca" and e["evento"] == "pagina_vista")},
        {"etapa": "o convite apareceu na tela", "sessoes": sessoes_com(lambda e: e["evento"] == "rsvp_convite_aberto")},
        {"etapa": "concluiu a resposta", "sessoes": sessoes_com(lambda e: e["evento"] == "rsvp_concluido")},
    ]
    funil_presente = [
        {"etapa": "viu a lista de presentes", "sessoes": sessoes_com(lambda e: e["pagina"] == "lista-de-presentes" and e["evento"] == "pagina_vista")},
        {"etapa": "abriu um presente", "sessoes": sessoes_com(lambda e: e["evento"] == "presente_aberto")},
        {"etapa": "foi para o pagamento", "sessoes": sessoes_com(lambda e: e["evento"] == "presente_ir_pagamento")},
        {"etapa": "copiou o código Pix", "sessoes": sessoes_com(lambda e: e["evento"] == "pix_copiado")},
        {"etapa": "registrou o presente", "sessoes": sessoes_com(lambda e: e["evento"] == "presente_registrado")},
    ]
    concluidos = [detalhes(e) for e in ev if e["evento"] == "rsvp_concluido"]
    deixou = {k: pct(sum(1 for d in concluidos if d.get(k)), len(concluidos))
              for k in ("deixou_whatsapp", "deixou_email", "deixou_recado")}
    # Duração da visita em que a pessoa respondeu: do primeiro evento da sessão até o "concluiu"
    duracoes = []
    for s, es in sessoes.items():
        fim = next((e["data_hora"] for e in es if e["evento"] == "rsvp_concluido"), None)
        if fim:
            duracoes.append((fim - es[0]["data_hora"]).total_seconds())
    presentes_abertos = Counter(str(e.get("presente_id") or detalhes(e).get("presente_id") or "")
                                for e in ev if e["evento"] == "presente_aberto")
    presentes_abertos.pop("", None)

    # --- Do envio até abrir e responder ---
    enviados, _ = envios(eventos, equipe, set(por_convite))
    ate_abrir = [(p - t).total_seconds() / 60 for t, p in enviados.values() if p]
    ate_responder = [(primeira_resposta[c] - t).total_seconds() / 60 for c, (t, p) in enviados.items()
                     if c in primeira_resposta and primeira_resposta[c] >= t]
    def ate_abrir_de(c, t, p):
        return (p - t).total_seconds() / 60 if p else None

    def ate_responder_de(c, t, p):
        r = primeira_resposta.get(c)
        return (r - t).total_seconds() / 60 if r and r >= t else None

    vis_do_cid = defaultdict(set)
    for e in ev:
        if str(e.get("convite_id") or "") in por_convite:
            vis_do_cid[str(e["convite_id"])].add(e["visitante"])

    def detalhe_do_convite(cid):
        """O celular que abriu primeiro e o movimento do convite, sem nada que diga o nome."""
        t, p = enviados[cid]
        vs = vis_do_cid.get(cid, set())
        primeiro = next((e for e in ev if str(e.get("convite_id") or "") == cid), None)
        info = {"abriu_min": round(ate_abrir_de(cid, t, p), 1) if p else None,
                "respondeu_min": round(ate_responder_de(cid, t, p), 1) if ate_responder_de(cid, t, p) is not None else None,
                "aparelhos": len(vs), "visitas": len({e["sessao"] for v in vs for e in visitantes[v]})}
        if primeiro:
            w, h = tela_em_pe(visitantes[primeiro["visitante"]])
            sistema, _, navegador = str(primeiro["aparelho"]).partition(" · ")
            info.update({"sistema": sistema, "navegador": navegador, "tela": f"{w}x{h}",
                         "celular": w <= 600, "modelo": modelo(primeiro["aparelho"], w) or
                         ("celular Android" if sistema == "Android" else f"computador {sistema}")})
        return info

    top10 = top3(enviados, por_convite, ate_abrir_de, detalhe_do_convite, quantos=10)
    celulares_top10 = {
        "sistemas": [{"sistema": k, "convites": n} for k, n in Counter(x.get("sistema", "?") for x in top10).most_common()],
        "modelos": [{"modelo": k, "convites": n} for k, n in Counter(x.get("modelo", "?") for x in top10).most_common()],
        "navegadores": [{"navegador": k, "convites": n} for k, n in Counter(x.get("navegador", "?") for x in top10).most_common()],
        "no_celular": sum(1 for x in top10 if x.get("celular")),
        "total": len(top10),
    }

    envio = {
        "convites_com_envio": len(enviados),
        "ondas": ondas([t for t, _ in enviados.values()]),
        "abrir_mediana_min": mediana(ate_abrir),
        "abrir_faixas": por_faixa(ate_abrir),
        "responder_mediana_min": mediana(ate_responder),
        "responder_faixas": por_faixa(ate_responder),
        "nao_abriram": sum(1 for t, p in enviados.values() if not p),
        "top3_abrir": top3(enviados, por_convite, ate_abrir_de, detalhe_do_convite),
        "top3_responder": top3(enviados, por_convite, ate_responder_de, detalhe_do_convite),
        "celulares_top10": celulares_top10,
        "abertos_sem_envio_visto": len(abertos - set(enviados)),
    }

    # --- Quando ---
    inicio_sessao = {s: es[0]["data_hora"] for s, es in sessoes.items()}
    primeiro_visitante = {v: es[0]["data_hora"] for v, es in visitantes.items()}
    dias = sorted({d.date() for d in inicio_sessao.values()})
    dia0, dia1 = dias[0], dias[-1]
    por_dia = []
    d = dia0
    while d <= dia1:
        por_dia.append({
            "dia": d.strftime("%d/%m"),
            "sessoes": sum(1 for t in inicio_sessao.values() if t.date() == d),
            "visitantes_novos": sum(1 for t in primeiro_visitante.values() if t.date() == d),
            "respostas": sum(1 for t in primeira_resposta.values() if t.date() == d),
        })
        d += timedelta(days=1)
    por_hora = Counter(t.hour for t in inicio_sessao.values())
    por_semana = Counter(t.weekday() for t in inicio_sessao.values())
    pico = max(por_dia, key=lambda x: x["sessoes"])
    pico["semana"] = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"][
        next(t for t in inicio_sessao.values() if t.strftime("%d/%m") == pico["dia"]).weekday()]

    # --- De onde e com o quê ---
    origens = Counter()
    for s, es in sessoes.items():
        pv = next((e for e in es if e["evento"] == "pagina_vista"), None)
        ref = detalhes(pv).get("referencia", "") if pv else ""
        if ref in ("", None):
            origens["sem origem (WhatsApp, link colado ou app)"] += 1
        elif "google" in ref:
            origens["Google (app do Google ou busca)"] += 1
        elif ref.endswith(".html") or ref in ("index", "casamento", "presentear", "lista-de-presentes", "confirmar-presenca"):
            origens["outra página do próprio site"] += 1
        else:
            origens["outro site"] += 1
    aparelho_vis = Counter(Counter(e["aparelho"] for e in es).most_common(1)[0][0] for es in visitantes.values())
    sistema = Counter(a.split(" · ")[0] for a in aparelho_vis.elements())
    largura = Counter()
    for es in visitantes.values():
        try:
            w = int(str(es[0].get("tela") or "0x0").split("x")[0])
        except ValueError:
            w = 0
        largura["celular (até 600 px)" if 0 < w <= 600 else "tablet (601 a 1024 px)" if w <= 1024 and w else
                "computador (mais de 1024 px)" if w else "não informada"] += 1

    # --- O que fazem ---
    paginas = Counter(e["pagina"] for e in ev if e["evento"] == "pagina_vista")
    cliques = Counter(e["alvo"] for e in ev if e["evento"] == "clique" and e.get("alvo"))
    cliques_ok = [{"botao": a, "cliques": n} for a, n in cliques.most_common() if n >= 3 and not tem_nome(a)][:15]
    tema = Counter(detalhes(e).get("tema") for e in ev if e["evento"] == "tema_trocado")

    # --- Voltar e ser reconhecido ---
    sess_por_vis = Counter(len({e["sessao"] for e in es}) for es in visitantes.values())
    dias_por_vis = [len({e["data_hora"].date() for e in es}) for es in visitantes.values()]
    identificados = {v: next((i for i, e in enumerate(es) if e.get("convite_id")), None) for v, es in visitantes.items()}
    com_nome = {v: i for v, i in identificados.items() if i is not None}
    antes_do_nome = sum(i for i in com_nome.values())
    total_dos_identificados = sum(len(visitantes[v]) for v in com_nome)
    cid_por_vis = defaultdict(set)
    for e in ev:
        if e.get("convite_id"):
            cid_por_vis[str(e["convite_id"])].add(e["visitante"])
    aparelhos_por_convite = Counter(min(len(vs), 4) for vs in cid_por_vis.values())

    reconhecimento = {
        "visitantes": len(visitantes),
        "com_convite": len(com_nome),
        "pct_com_convite": pct(len(com_nome), len(visitantes)),
        "eventos_dos_identificados": total_dos_identificados,
        "eventos_antes_de_se_identificar": antes_do_nome,
        "voltaram_outra_vez": sum(n for k, n in sess_por_vis.items() if k >= 2),
        "voltaram_outro_dia": sum(1 for n in dias_por_vis if n >= 2),
        "max_dias_de_um_visitante": max(dias_por_vis),
        "sessoes_por_visitante": [{"sessoes": "1" if k == 1 else "2" if k == 2 else "3 a 5" if k <= 5 else "6 ou mais", "n": n}
                                  for k, n in sorted(sess_por_vis.items())],
        "aparelhos_por_convite": [{"aparelhos": "4 ou mais" if k == 4 else str(k), "convites": aparelhos_por_convite[k]}
                                  for k in sorted(aparelhos_por_convite)],
    }
    junta = defaultdict(int)
    for x in reconhecimento["sessoes_por_visitante"]:
        junta[x["sessoes"]] += x["n"]
    reconhecimento["sessoes_por_visitante"] = [{"sessoes": k, "visitantes": junta[k]} for k in ("1", "2", "3 a 5", "6 ou mais") if junta[k]]

    # Aparelhos mais recorrentes, em grupos de pelo menos MINIMO_DO_GRUPO visitantes
    grupos = defaultdict(list)
    for v, es in visitantes.items():
        grupos[grupo_publico(es[0]["aparelho"], tela_em_pe(es)[0])].append(es)
    pequenos = [g for g, lista in grupos.items() if len(lista) < MINIMO_DO_GRUPO or g == "outros"]
    for g in pequenos:
        grupos["outros (grupos com menos de 3 pessoas)"] += grupos.pop(g)
    recorrentes = []
    for g, lista in grupos.items():
        ses = [len({e["sessao"] for e in es}) for es in lista]
        recorrentes.append({"grupo": g, "visitantes": len(lista), "visitas": sum(ses),
                            "voltaram": pct(sum(1 for n in ses if n >= 2), len(lista)),
                            "visitas_por_visitante": round(sum(ses) / len(lista), 1)})
    recorrentes.sort(key=lambda r: (r["grupo"].startswith("outros"), -r["visitas"]))

    erros_rsvp = [e for e in ev if e["evento"] == "rsvp_erro_ao_salvar"]
    recuperados = sum(1 for e in erros_rsvp if any(x["evento"] == "rsvp_concluido" and x["data_hora"] > e["data_hora"]
                                                   for x in visitantes[e["visitante"]]))
    validos = [p for p in presentes if not p.get("cancelado")]

    return {
        "gerado_em": datetime.now().strftime("%d/%m/%Y"),
        "limpeza": limpeza,
        "funil_convites": funil_convites,
        "tempo_resposta": tempo_resposta,
        "envio": envio,
        "funil_rsvp": funil_rsvp,
        "funil_presente": funil_presente,
        "deixou": deixou,
        "duracao_mediana_s": mediana(duracoes),
        "presentes": {
            "registrados": len(validos),
            "valor_total": round(sum(float(p.get("valor_total") or 0) for p in validos)),
            "pix_conferidos": sum(1 for p in validos if p.get("pago_conferido")),
            "mais_abertos": [{"presente": k, "aberturas": n} for k, n in presentes_abertos.most_common(6)],
        },
        "por_dia": por_dia,
        "pico": pico,
        "por_hora": [{"hora": h, "sessoes": por_hora.get(h, 0)} for h in range(24)],
        "por_semana": [{"dia": SEMANA[i], "sessoes": por_semana.get(i, 0)} for i in range(7)],
        "origens": [{"origem": k, "sessoes": n} for k, n in origens.most_common()],
        "aparelhos": [{"aparelho": k, "visitantes": n} for k, n in aparelho_vis.most_common()],
        "recorrentes": recorrentes,
        "sistemas": [{"sistema": k, "visitantes": n} for k, n in sistema.most_common()],
        "telas": [{"tela": k, "visitantes": n} for k, n in largura.most_common()],
        "paginas": [{"pagina": k, "vistas": n} for k, n in paginas.most_common()],
        "cliques": cliques_ok,
        "tema": {"escuro": tema.get("escuro", 0), "claro": tema.get("claro", 0),
                 "visitantes": len({e["visitante"] for e in ev if e["evento"] == "tema_trocado"})},
        "fotos_ampliadas": sum(1 for e in ev if e["evento"] == "foto_ampliada"),
        "reconhecimento": reconhecimento,
        "erros": {"rsvp": len(erros_rsvp), "rsvp_recuperados": recuperados,
                  "presente": sum(1 for e in ev if e["evento"] == "presente_erro_ao_registrar")},
    }


# ---------- Saídas ----------

def escrever_resumo(n):
    L, F, T, R = n["limpeza"], n["funil_convites"], n["tempo_resposta"], n["reconhecimento"]
    linhas = [
        "# Resumo em números",
        "",
        f"Gerado por `analise.py` em {n['gerado_em']}. Só números somados: nenhum nome, código ou texto digitado.",
        "",
        "## Limpeza",
        "",
        f"- {L['eventos_total']} eventos na planilha, {L['eventos_equipe']} da equipe (eu e os noivos) e "
        f"{L['eventos_convidados']} de convidados ({pct(L['eventos_convidados'], L['eventos_total'])}%).",
        f"- {L['visitantes_convidados']} visitantes convidados em {L['sessoes_convidados']} visitas, de {L['de']} a {L['ate']}.",
        "",
        "| Por que saiu da conta | Visitantes | Eventos |",
        "|---|---:|---:|",
        *[f"| {m['motivo']} | {m['visitantes']} | {m['eventos']} |" for m in L["motivos"]],
        "",
        "## Convites",
        "",
        "| | Convites |",
        "|---|---:|",
        f"| na lista | {F['convites']} ({F['pessoas']} pessoas) |",
        f"| algum convidado abriu o link | {F['abriram_o_link']} |",
        f"| responderam pelo site | {F['responderam_pelo_site']} |",
        f"| resposta só na planilha (os noivos anotaram) | {F['resposta_so_na_planilha']} |",
        f"| ainda sem resposta | {F['sem_resposta']} |",
        f"| abriram e não responderam | {F['abriram_e_nao_responderam']} |",
        "",
        f"Pessoas: {F['pessoas_sim']} vão, {F['pessoas_nao']} não vão e {F['pessoas_sem_resposta']} sem resposta.",
        "",
        f"Do primeiro clique no link até a resposta: mediana de {T['mediana_min']} min ({T['convites_medidos']} convites).",
        "",
        "| Espera | Convites |",
        "|---|---:|",
        *[f"| {f['faixa']} | {f['convites']} |" for f in T["faixas"]],
        "",
        "## O caminho dentro do site (visitas)",
        "",
        "| Confirmação de presença | Visitas |",
        "|---|---:|",
        *[f"| {x['etapa']} | {x['sessoes']} |" for x in n["funil_rsvp"]],
        "",
        "| Presentes | Visitas |",
        "|---|---:|",
        *[f"| {x['etapa']} | {x['sessoes']} |" for x in n["funil_presente"]],
        "",
        f"Presentes na planilha: {n['presentes']['registrados']}, R$ {n['presentes']['valor_total']}, "
        f"{n['presentes']['pix_conferidos']} com o Pix conferido no extrato.",
        "",
        "## Quando, de onde e com o quê",
        "",
        f"- Dia com mais visitas: {n['pico']['dia']} ({n['pico']['sessoes']} visitas).",
        *[f"- {o['origem']}: {o['sessoes']} visitas" for o in n["origens"]],
        *[f"- {a['aparelho']}: {a['visitantes']} visitantes" for a in n["aparelhos"]],
        "",
        "## Reconhecer quem volta",
        "",
        f"- {R['com_convite']} de {R['visitantes']} visitantes ({R['pct_com_convite']}%) ficaram ligados a um convite, "
        "ou seja, a um nome.",
        f"- {R['voltaram_outra_vez']} voltaram mais de uma vez; {R['voltaram_outro_dia']} voltaram em outro dia.",
        "",
    ]
    (PASTA / "resumo.md").write_text("\n".join(linhas), encoding="utf-8")


# ---------- Convite a convite (COM NOMES: só para dados/, nunca para o git) ----------

PAGINAS = {"index": "início", "casamento": "página do casamento", "confirmar-presenca": "confirmação de presença",
           "lista-de-presentes": "lista de presentes", "presentear": "pagamento do presente"}


def passo(e):
    """O evento em palavras. Fica de fora o que a pessoa digitou (busca, recado) e os cliques soltos."""
    d, ev = detalhes(e), e["evento"]
    if ev == "pagina_vista":
        return f"abriu a {PAGINAS.get(e['pagina'], e['pagina'])}"
    textos = {
        "rsvp_link_aberto": "entrou pelo link pessoal",
        "rsvp_convite_aberto": "o convite apareceu na tela",
        "rsvp_busca": "procurou o convite pelo nome",
        "rsvp_marcou_pessoa": "marcou quem vai",
        "rsvp_resposta_anterior_carregada": "viu a resposta que já tinha dado",
        "rsvp_erro_ao_salvar": "⚠️ erro ao salvar a resposta (internet)",
        "presente_ir_pagamento": "foi para o pagamento",
        "pix_copiado": "copiou o código Pix",
        "presente_confirmado": "disse que fez o Pix",
        "presente_fechado": "fechou o presente sem escolher",
        "tema_trocado": f"trocou para o modo {d.get('tema', '')}",
        "foto_ampliada": "ampliou uma foto",
    }
    if ev == "rsvp_concluido":
        return f"✅ respondeu: {d.get('vao', 0)} vão, {d.get('nao_vao', 0)} não vão"
    if ev == "presente_aberto":
        return f"abriu o presente “{e.get('presente_id') or ''}”"
    if ev == "presente_registrado":
        return f"🎁 registrou um presente de R$ {d.get('total', '')}"
    return textos.get(ev)


def por_convite(abas):
    eventos = sorted((e for e in abas["eventos"] if isinstance(e.get("data_hora"), datetime)),
                     key=lambda e: e["data_hora"])
    equipe = separar_equipe(eventos)
    ev = [e for e in eventos if e["visitante"] not in equipe]
    por_vis = defaultdict(list)
    for e in ev:
        por_vis[e["visitante"]].append(e)
    convites = defaultdict(list)
    for c in abas["convites"]:
        convites[str(c["convite_id"])].append(c)
    vis_do_convite = defaultdict(set)
    for e in ev:
        if str(e.get("convite_id") or "") in convites:
            vis_do_convite[str(e["convite_id"])].add(e["visitante"])
    primeiro_convite = {v: next((e["data_hora"] for e in es if e.get("convite_id")), None) for v, es in por_vis.items()}
    enviados, _ = envios(eventos, equipe, set(convites))
    primeira_resposta = {}
    for c in sorted((c for c in abas["confirmacao"] if isinstance(c.get("data_hora"), datetime)), key=lambda c: c["data_hora"]):
        primeira_resposta.setdefault(str(c["convite_id"]), c["data_hora"])

    def visitas(visitantes, cid=None):
        sessoes = defaultdict(list)
        for v in visitantes:
            for e in por_vis[v]:
                sessoes[e["sessao"]].append(e)
        saida = []
        for es in sorted(sessoes.values(), key=lambda es: es[0]["data_hora"]):
            passos = []
            for e in es:
                p = passo(e)
                if p and (not passos or passos[-1] != p):
                    passos.append(p)
            # Anônima: a visita acabou antes de este aparelho abrir algum link pessoal pela primeira vez
            identificou = primeiro_convite.get(es[0]["visitante"])
            anonima = cid is not None and identificou is not None and identificou > es[-1]["data_hora"]
            saida.append({
                "inicio": es[0]["data_hora"].strftime("%d/%m %H:%M"),
                "minutos": round((es[-1]["data_hora"] - es[0]["data_hora"]).total_seconds() / 60, 1),
                "aparelho": es[0]["aparelho"], "tela": es[0].get("tela") or "",
                "cliques": sum(1 for e in es if e["evento"] == "clique"),
                "anonima": anonima,
                "passos": passos,
            })
        return saida

    nome_do_convite = {cid: str(ps[0].get("convite_nome") or "") for cid, ps in convites.items()}
    convites_do_vis = defaultdict(set)
    for cid, vs in vis_do_convite.items():
        for v in vs:
            convites_do_vis[v].add(cid)

    def aparelhos(visitantes, cid=None):
        lista = []
        for v in visitantes:
            es = por_vis[v]
            outros = sorted(nome_do_convite[c] for c in convites_do_vis[v] if c != cid)
            w, h = tela_em_pe(es)
            lista.append({"aparelho": es[0]["aparelho"], "tela": f"{w}x{h}", "modelo": modelo(es[0]["aparelho"], w),
                          "outros_convites": outros,
                          "visitas": len({e["sessao"] for e in es}),
                          "de": es[0]["data_hora"].strftime("%d/%m"), "ate": es[-1]["data_hora"].strftime("%d/%m")})
        return sorted(lista, key=lambda a: -a["visitas"])

    saida = []
    for cid, ps in convites.items():
        vs = vis_do_convite.get(cid, set())
        todas = sorted((e for v in vs for e in por_vis[v]), key=lambda e: e["data_hora"])
        respondeu = any(p.get("vai") for p in ps)
        situacao = "respondeu" if respondeu else "abriu e não respondeu" if vs else "nunca abriu"
        abriu = next((e["data_hora"] for e in todas if str(e.get("convite_id") or "") == cid), None)
        resp = primeira_resposta.get(cid)
        saida.append({
            "convite": str(ps[0].get("convite_nome") or ""),
            "pessoas": [{"nome": str(p.get("pessoa") or "(em branco)"), "vai": str(p.get("vai") or "")} for p in ps],
            "situacao": situacao,
            "visitas": len({e["sessao"] for e in todas}),
            "dias": len({e["data_hora"].date() for e in todas}),
            "primeira": todas[0]["data_hora"].strftime("%d/%m %H:%M") if todas else "",
            "ultima": todas[-1]["data_hora"].strftime("%d/%m %H:%M") if todas else "",
            "ultima_ordem": todas[-1]["data_hora"].isoformat() if todas else "",
            "espera_min": round((resp - abriu).total_seconds() / 60, 1) if resp and abriu and resp >= abriu else None,
            "respondeu_em": resp.strftime("%d/%m %H:%M") if resp else "",
            "enviado_em": enviados[cid][0].strftime("%d/%m %H:%M") if cid in enviados else "",
            "abriu_apos_min": round((enviados[cid][1] - enviados[cid][0]).total_seconds() / 60, 1)
                              if cid in enviados and enviados[cid][1] else None,
            "respondeu_apos_min": round((resp - enviados[cid][0]).total_seconds() / 60, 1)
                                  if cid in enviados and resp and resp >= enviados[cid][0] else None,
            "aparelhos": aparelhos(vs, cid),
            "linha_do_tempo": visitas(vs, cid),
        })
    # Telas de iPhone: cada largura, as alturas vistas e de quais convites são os aparelhos
    telas = defaultdict(lambda: {"aparelhos": 0, "alturas": Counter(), "convites": Counter(), "sem_convite": 0})
    for v, es in por_vis.items():
        if not str(es[0]["aparelho"]).startswith("iPhone"):
            continue
        w, h = tela_em_pe(es)
        t = telas[w]
        t["aparelhos"] += 1
        t["alturas"][h] += 1
        if convites_do_vis[v]:
            for c in convites_do_vis[v]:
                t["convites"][nome_do_convite[c]] += 1
        else:
            t["sem_convite"] += 1
    telas_iphone = [{"largura": w, "modelo": modelo("iPhone", w), "aparelhos": t["aparelhos"],
                     "alturas": sorted(t["alturas"]), "convites": sorted(t["convites"].items()), "sem_convite": t["sem_convite"]}
                    for w, t in sorted(telas.items(), key=lambda x: -x[1]["aparelhos"])]
    sem_nome = [v for v in por_vis if not any(e.get("convite_id") for e in por_vis[v])]
    anonimos = [{"aparelhos": aparelhos([v]), "linha_do_tempo": visitas([v])} for v in
                sorted(sem_nome, key=lambda v: por_vis[v][0]["data_hora"])]
    return {"gerado_em": datetime.now().strftime("%d/%m/%Y %H:%M"), "convites": saida, "sem_nome": anonimos,
            "telas_iphone": telas_iphone}


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--planilha", default=str(PASTA / "dados" / "planilha.xlsx"))
    args = p.parse_args()
    abas = ler_xlsx(args.planilha)
    numeros = analisar(abas)
    (PASTA / "numeros.js").write_text(
        "// Gerado por analise.py. Só números somados.\nwindow.DADOS = "
        + json.dumps(numeros, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    escrever_resumo(numeros)
    # Este tem nomes: vai para dados/, que está no .gitignore, e só a por-convite.html no meu PC lê
    (PASTA / "dados" / "por-convite.js").write_text(
        "// COM NOMES. Fica só no meu PC (dados/ está fora do git).\nwindow.CONVITES = "
        + json.dumps(por_convite(abas), ensure_ascii=False) + ";\n", encoding="utf-8")
    L = numeros["limpeza"]
    print(f"{L['eventos_convidados']} eventos de {L['visitantes_convidados']} convidados "
          f"({L['eventos_equipe']} da equipe fora). Gravei numeros.js, resumo.md e dados/por-convite.js (com nomes).")


if __name__ == "__main__":
    main()
