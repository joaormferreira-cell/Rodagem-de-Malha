"""
Rodagem ligada na BWT Targets (premissa [targets] fonte_tempos = "real_x_targets"), sem as metas das áreas.

Monta as abas de meta no MESMO formato das abas das áreas ([T] 1.0 … 8, e a fila [T] 4.1), para o resto da conta
(caminhos, viagens, By Step, simuladores) continuar igual:

    tempo da estação no mês = tempo real da estação no mês-base × fator da Targets no mês
    fator = meta da Targets no mês ÷ real da Targets no mês-base           (ver calculo/targets.py)

De onde vem o tempo real no mês-base (o "ponto de partida"):
  - SOC, FMH, HUB e XPT: tempo real de cada estação (consulta historico_3, tempo real por estação);
  - fila de chegada no SOC: fila real das viagens que chegam no SOC (consulta lh_real_por_rota, chegou → recebido);
  - coleta, chegada no HUB e no XPT, FBS e entrega → 1ª tentativa: tempo real de cada estação (consulta historico_4,
    tempo real por etapa); sem esse arquivo, ou etapa sem real no mês-base: média Brasil do By Step realizado;
  - aeroporto: média Brasil do By Step realizado (não tem real por estação);
  - APT: a meta de APT da Targets, direto (sem fator).
Casos especiais:
  - SOC novo (menos de 8 meses de volume no mês-base) ou que ainda vai abrir: média real dos SOCs antigos no
    mês-base × curva de idade (calculada com o tempo real, [soc_novo]) × fator;
  - FMH, HUB ou XPT sem real ou com poucos pacotes ([targets] min_pacotes_estacao): média real do mesmo tipo × fator;
  - estação na lista [targets] usar_media_3_meses, ou com mês-base fora do normal: referência dos 3 meses antes do
    mês-base no lugar do mês-base ([targets] referencia_3_meses: mediana dos 3 meses, ou média ponderada).
"""
import re

import numpy as np
import pandas as pd

from ..configuracao import premissas
from .meta_x_real import preparar_realizado
from .targets import fatores as fatores_da_targets
from .targets import fatores_por_rota

IDADE_MADURO = 8   # do 8º mês de volume em diante o SOC usa o próprio tempo real

# Textos da coluna "origem" (aba Station Times) que também são chave de regra: comparar sempre por estas constantes
ORIGEM_SOC_NOVO = "New SOC: old-SOC average × age curve"
ORIGEM_SOC_A_ABRIR = "SOC with no actual (opening): old-SOC average × age curve (month 1)"
ORIGENS_CURVA_DE_IDADE = (ORIGEM_SOC_NOVO, ORIGEM_SOC_A_ABRIR)   # SOC novo ou que vai abrir: × curva de idade
ORIGEM_REAL_ESTACAO = "station actual in the base month"
ORIGEM_FILA_SOC = "SOC queue actual in the base month"
ORIGEM_MEDIA_ESTACAO = "station actual: 3 months before the base month (median or average)"
ORIGEM_MEDIA_FILA = "SOC queue actual: 3 months before the base month (median or average)"
ORIGENS_PROPRIO_REAL = (ORIGEM_REAL_ESTACAO, ORIGEM_FILA_SOC, ORIGEM_MEDIA_ESTACAO, ORIGEM_MEDIA_FILA)
ESTACAO_BRASIL, TIPO_BRASIL = "BRAZIL", "Brazil"   # linha de média Brasil (etapa sem real por estação)

# (aba, tipo de estação, coluna do tempo real, o que é)
ETAPAS_ESTACAO = [
    ("meta_4_0", "SOC", "recebido_embalado_h", "SOC: received → packed"),
    ("meta_4_2", "SOC", "embalado_saida_h", "SOC: packed → departure"),
    ("meta_3_0_1", "FMH", "recebido_embalado_h", "FMH: received → packed"),
    ("meta_3_0_2", "FMH", "embalado_saida_h", "FMH: packed → departure"),
    ("meta_5_1_0", "HUB", "recebido_saida_h", "HUB: received → out for delivery"),
    ("meta_5_1_1", "HUB", "recebido_saida_h", "HUB: received → departure to XPT"),
    ("meta_6_0", "XPT", "recebido_saida_h", "XPT: received → out for delivery"),
]
# (aba, etapas da By Step, canais, parte do tempo, o que é). Sem real por estação: média Brasil (BR - BR).
AMBOS = ["SPX D2D", "SPX Fulfillment"]
ETAPAS_BRASIL = [
    ("meta_2_1", ["M09", "M10"], ["SPX D2D"], 1.0, "Pickup → received at FMH or SOC"),
    ("meta_3_1", ["M05+M06"], ["SPX Fulfillment"], 1.0, "FBS: paid → FBS departure"),
    ("meta_4_9", ["M41"], AMBOS, 0.5, "HUB: arrived → unloaded (half of M41)"),
    ("meta_5_0", ["M41"], AMBOS, 0.5, "HUB: unloaded → received (half of M41)"),
    ("meta_5_9", ["M48"], AMBOS, 1.0, "XPT: arrived → received"),
    ("meta_7_0", ["M62"], AMBOS, 1.0, "HUB delivery: out for delivery → 1st attempt"),
    ("meta_7_1", ["M63"], AMBOS, 1.0, "XPT delivery: out for delivery → 1st attempt"),
    ("meta_8", ["M36"], AMBOS, 1.0, "Airport: received → departure"),
]
# Etapas acima que têm real por estação na consulta historico_4 (dados_reais/tempo_real_etapas.csv):
# aba → (etapa da consulta, tipos de estação, parte do tempo). M41 continua dividido 50/50 entre 4.9 e 5.0.
ETAPAS_REAL_ETAPA = {
    "meta_2_1": ("coleta_recebido", ["FMH", "SOC"], 1.0),
    "meta_3_1": ("fbs_pago_saida", ["FBS"], 1.0),
    "meta_4_9": ("chegada_recebido", ["HUB"], 0.5),
    "meta_5_0": ("chegada_recebido", ["HUB"], 0.5),
    "meta_5_9": ("chegada_recebido", ["XPT"], 1.0),
    "meta_7_0": ("entrega_tentativa", ["HUB"], 1.0),
    "meta_7_1": ("entrega_tentativa", ["XPT"], 1.0),
}
COLUNAS_REDE = {"SOC": ["SOC1", "SOC2", "SOC3", "SOC4"], "FMH": ["FMH"], "HUB": ["LMH"], "XPT": ["XPT"],
                "FBS": ["FMH"]}
ROTA_BR = "BR - BR"


# ---------------- ajudantes ----------------
def codigo_limpo(s):
    """'SOC-SP2(XD)', 'HUB-LSP-63-X', 'FBS-GO3[DC]' → 'SOC-SP2', 'HUB-LSP-63', 'FBS-GO3'."""
    s = pd.Series(s, dtype=object).fillna("").astype(str).str.strip()
    return (s.str.replace(r"\[.*?\]$", "", regex=True).str.replace("(XD)", "", regex=False)
            .str.replace(r"-X$", "", regex=True).str.strip())


def _mes(s):
    return pd.to_datetime(pd.Series(s), errors="coerce").dt.strftime("%Y-%m-01")


def _media_pond(valores, pesos):
    v, w = pd.to_numeric(valores, errors="coerce"), pd.to_numeric(pesos, errors="coerce").fillna(0)
    ok = v.notna() & (w > 0)
    return float(np.average(v[ok], weights=w[ok])) if ok.any() else np.nan


def _anterior(mes, n):
    return (pd.Period(mes[:7], "M") - n).strftime("%Y-%m-01")


def _idade(primeiro, mes):
    """Mês de vida (1 = 1º mês com volume) do SOC no mês; None se não aparece no real."""
    if primeiro is None:
        return None
    return (pd.Period(mes[:7], "M") - pd.Period(primeiro[:7], "M")).n + 1


# ---------------- tempo real por estação ----------------
def preparar_real(tempo_real):
    """Base da consulta historico_3 com código limpo, tipo pelo código e mês AAAA-MM-01."""
    t = tempo_real.copy()
    t["codigo"] = codigo_limpo(t["estacao"]).to_numpy()
    t["tipo_cod"] = t["codigo"].str.partition("-")[0]
    t["mes"] = _mes(t["mes"]).to_numpy()
    t["pacotes"] = pd.to_numeric(t["pacotes"], errors="coerce")
    for c in ["recebido_embalado_h", "embalado_saida_h", "recebido_saida_h"]:   # não existe tempo zero: 0 = vazio
        v = pd.to_numeric(t[c], errors="coerce")
        t[c] = v.where(v > 0)
    return t[t["pacotes"] > 0]


def primeiros_meses(real):
    """SOC → 1º mês com volume; inicio = 1º mês da base (SOC que já estava lá = antigo)."""
    socs = real[real["tipo_cod"] == "SOC"]
    return socs.groupby("codigo")["mes"].min().to_dict(), real["mes"].min()


def curva_soc_novo(real, mes_base):
    """
    Curva de idade do SOC novo, com o tempo real até o mês-base:
        razão = tempo do SOC novo (recebido → saída) ÷ média dos SOCs antigos no mesmo mês (peso: pacotes)
    juntando os SOCs novos por grupo de idade ([soc_novo] grupos_de_idade). Fator do grupo = razão arredondada.
    Grupo com menos SOCs que min_socs_por_grupo (ou curva travada) fica com [soc_novo] fatores_por_mes.
    Devolve (fator por idade {1: 1.4, ...}, resumo por grupo, detalhe SOC × mês).
    """
    p = premissas()["soc_novo"]
    fixos = list(p.get("fatores_por_mes", []))
    primeiro, inicio = primeiros_meses(real)
    socs = real[(real["tipo_cod"] == "SOC") & (real["mes"] <= mes_base)].dropna(subset=["recebido_saida_h"])
    antigos = [c for c, m in primeiro.items() if m == inicio]
    media = socs[socs["codigo"].isin(antigos)].groupby("mes").apply(
        lambda x: _media_pond(x["recebido_saida_h"], x["pacotes"]), include_groups=False)
    novos = socs[~socs["codigo"].isin(antigos)].copy()
    novos["primeiro_mes"] = novos["codigo"].map(primeiro)
    novos["idade"] = [_idade(a, b) for a, b in zip(novos["primeiro_mes"], novos["mes"])]
    novos["media_antigos_h"] = novos["mes"].map(media)
    novos["razao"] = novos["recebido_saida_h"] / novos["media_antigos_h"]
    arred = float(p.get("arredondamento", 0.1))
    minimo = int(p.get("min_socs_por_grupo", 3))
    automatica = bool(p.get("curva_automatica", True))
    grupos, por_idade = [], {}
    for de, ate in p.get("grupos_de_idade", [[1, 4], [5, 6], [7, 7]]):
        g = novos[(novos["idade"] >= de) & (novos["idade"] <= ate)]
        razao = _media_pond(g["razao"], g["pacotes"])
        n = g["codigo"].nunique()
        calculado = round(round(razao / arred) * arred, 4) if razao == razao else np.nan
        fixo = fixos[de - 1] if de - 1 < len(fixos) else 1.0
        usar_calc = automatica and n >= minimo and calculado == calculado
        usado = calculado if usar_calc else fixo
        origem = ("calculated from actual times" if usar_calc else
                  "locked to the assumption (curva_automatica = false)" if not automatica else
                  f"assumption: fewer than {minimo} SOCs at this age")
        grupos.append({"grupo": f"month {de}" if de == ate else f"months {de} to {ate}", "de": de, "ate": ate,
                       "socs": n, "razao": razao, "fator_calculado": calculado, "fator_premissa": fixo,
                       "fator_usado": usado, "origem": origem})
        for k in range(de, ate + 1):
            por_idade[k] = usado
    grupos.append({"grupo": f"month {IDADE_MADURO} onwards", "de": IDADE_MADURO, "ate": 99, "socs": np.nan,
                   "razao": np.nan, "fator_calculado": np.nan, "fator_premissa": 1.0, "fator_usado": 1.0,
                   "origem": "Mature SOC: uses its own actual time"})
    detalhe = novos[["codigo", "mes", "primeiro_mes", "idade", "pacotes", "recebido_saida_h", "media_antigos_h",
                     "razao"]].sort_values(["codigo", "mes"]).reset_index(drop=True)
    return por_idade, pd.DataFrame(grupos), detalhe


def _fator_idade(idade, por_idade):
    if idade is None or idade < 1:   # não aparece no real (vai abrir) ou mês antes de abrir = recém-aberto (1º mês)
        idade = 1
    return 1.0 if idade >= IDADE_MADURO else por_idade.get(idade, 1.0)


def _modo_referencia():
    return premissas()["targets"].get("referencia_3_meses", "mediana")


def referencia_mediana():
    """[targets] referencia_3_meses: "mediana", "mediana_e_mes_seguinte" ou "media" (ponderada, regra até 01/12)."""
    return _modo_referencia().startswith("mediana")


def nome_referencia():
    """Texto da referência para o Excel e os avisos."""
    return {"mediana": "median of the 3 months before",
            "mediana_e_mes_seguinte": "median of the 3 months before and the month after"}.get(
        _modo_referencia(), "average of the 3 months before")


def _referencia_3m(real_tipo, coluna, anteriores, mes_base):
    """
    Por estação: referência dos 3 meses antes do mês-base. Mediana = valor do meio dos meses (um mês ruim sozinho não
    puxa; com número par de meses, a média dos dois do meio); "mediana_e_mes_seguinte" junta o mês depois do mês-base,
    quando o real já tem (mudança que continuou no mês seguinte não é fora do normal); média = média ponderada pelos
    pacotes dos 3 meses juntos.
    """
    if _modo_referencia() == "mediana_e_mes_seguinte":
        anteriores = list(anteriores) + [_anterior(mes_base, -1)]
    x = real_tipo[real_tipo["mes"].isin(anteriores)]
    if x.empty:
        return pd.Series(dtype=float, name="media_3m_h")
    if referencia_mediana():
        por_mes = x.groupby(["codigo", "mes"]).apply(lambda g: _media_pond(g[coluna], g["pacotes"]),
                                                     include_groups=False)
        return por_mes.groupby(level=0).median().rename("media_3m_h")
    return x.groupby("codigo").apply(lambda g: _media_pond(g[coluna], g["pacotes"]),
                                     include_groups=False).rename("media_3m_h")


def _base_estacao(real_tipo, coluna, mes_base, usar_media):
    """
    Por estação: tempo no mês-base, pacotes, referência dos 3 meses antes (coluna media_3m_h: mediana ou média,
    [targets] referencia_3_meses) e o tempo usado como ponto de partida.
    """
    anteriores = [_anterior(mes_base, k) for k in (1, 2, 3)]
    base = real_tipo[real_tipo["mes"] == mes_base].groupby("codigo").agg(
        pacotes=("pacotes", "sum"), real_base_h=(coluna, "mean"))
    ant = _referencia_3m(real_tipo, coluna, anteriores, mes_base)
    b = base.join(ant, how="outer")
    b["fora_do_normal"] = _fora_do_normal(b)
    # mês-base fora do normal ([targets] fora_do_normal_usa_media) ou estação da lista: referência dos 3 meses antes
    auto = bool(premissas()["targets"].get("fora_do_normal_usa_media", False))
    b["usa_media_3m"] = (b.index.isin(usar_media) | (auto & b["fora_do_normal"])) & b["media_3m_h"].notna()
    b["ponto_de_partida_h"] = np.where(b["usa_media_3m"], b["media_3m_h"], b["real_base_h"])
    return b


def _fora_do_normal(b):
    p = premissas()["targets"]
    dif = (b["real_base_h"] - b["media_3m_h"]).abs()
    return ((dif >= p["fora_do_normal_min_h"]) & (dif >= p["fora_do_normal_pct"] * b["media_3m_h"])
            & (b["pacotes"].fillna(0) >= p.get("fora_do_normal_min_pacotes", 0)))


def _codigos_da_rede(malha, tipo, colunas=None):
    vistos = set()
    for col in colunas or COLUNAS_REDE[tipo]:
        if col in malha.columns:
            vistos.update(malha[col].dropna().astype(str).str.strip())
    vistos.discard("")
    limpos = codigo_limpo(sorted(vistos))
    return {cru: limpo for cru, limpo in zip(sorted(vistos), limpos) if limpo.startswith(tipo + "-")}


# ---------------- tempo real por etapa (consulta historico_4) ----------------
def preparar_etapas(tempo_etapas):
    """Base da consulta historico_4 com código limpo, tipo pelo código, mês AAAA-MM-01 e horas (0 = vazio)."""
    t = tempo_etapas.copy()
    t["codigo"] = codigo_limpo(t["estacao"]).to_numpy()
    t["tipo_cod"] = t["codigo"].str.partition("-")[0]
    t["mes"] = _mes(t["mes"]).to_numpy()
    t["pacotes"] = pd.to_numeric(t["pacotes"], errors="coerce")
    h = pd.to_numeric(t["horas_media"], errors="coerce")
    t["h"] = h.where(h > 0)
    return t[t["pacotes"] > 0]


def fbs_no_mesmo_lugar(estacoes, distancias):
    """
    {SOC: FBS} dos FBS que ficam no mesmo lugar de um SOC: mesmo station_id na lista de estações (ex.: FBS-SP9 e
    SOC-SP15, Franco da Rocha) ou 0 km no cadastro de distâncias (ex.: FBS-PE3 e SOC-PE2). SOC ligado a mais de um
    FBS fica de fora.
    """
    def limpo(s):
        return codigo_limpo(s).str.replace(r"_fix$", "", regex=True)
    pares = set()
    if estacoes is not None and not estacoes.empty:
        e = pd.DataFrame({"id": estacoes["station_id"].astype(str).str.strip(),
                          "codigo": limpo(estacoes["station_code"]).to_numpy()})
        for _, g in e.groupby("id"):
            cods = set(g["codigo"])
            pares |= {(s, f) for s in cods if s.startswith("SOC-") for f in cods if f.startswith("FBS-")}
    if distancias is not None and not distancias.empty:
        zero = (pd.to_numeric(distancias["distance_km"], errors="coerce") == 0).to_numpy()
        for a, b in zip(limpo(distancias["origin"])[zero], limpo(distancias["destini"])[zero]):
            if a.startswith("SOC-") and b.startswith("FBS-"):
                pares.add((a, b))
            elif a.startswith("FBS-") and b.startswith("SOC-"):
                pares.add((b, a))
    por_soc = {}
    for s, f in pares:
        por_soc.setdefault(s, set()).add(f)
    return {s: next(iter(f)) for s, f in por_soc.items() if len(f) == 1}


def ligar_fbs_ao_soc(etapas, mapa):
    """
    Etapa do FBS (pago → saída): no real, o pacote de um FBS que fica no mesmo lugar de um SOC aparece com o código do
    SOC. Se o FBS não tem real com o próprio código, as linhas do SOC passam a ser dele. Devolve (base, ["FBS = SOC"]).
    """
    e = etapas.copy()
    na_etapa = (e["etapa"] == ETAPAS_REAL_ETAPA["meta_3_1"][0]).to_numpy()
    proprios = set(e.loc[na_etapa & (e["tipo_cod"] == "FBS").to_numpy(), "codigo"])
    troca = {s: f for s, f in mapa.items() if f not in proprios}
    alvo = na_etapa & e["codigo"].isin(troca).to_numpy()
    usados = sorted({f"{troca[s]} = {s}" for s in e.loc[alvo, "codigo"]})
    e.loc[alvo, "codigo"] = e.loc[alvo, "codigo"].map(troca)
    e.loc[alvo, "tipo_cod"] = "FBS"
    return e, usados


def tem_real_da_etapa(etapas, aba, mes_base):
    """A etapa da aba tem real no mês-base para todos os tipos de estação dela?"""
    if etapas is None or aba not in ETAPAS_REAL_ETAPA:
        return False
    etapa, tipos, _ = ETAPAS_REAL_ETAPA[aba]
    x = etapas[(etapas["etapa"] == etapa) & (etapas["mes"] == mes_base)].dropna(subset=["h"])
    return all((x["tipo_cod"] == t).any() for t in tipos)


def etapa_por_estacao(etapas, aba, oque, malha, mes_base, meses, fator, usar_media):
    """
    Aba de etapa com o real de cada estação (historico_4): real da estação no mês-base (ou a média dos 3 meses antes,
    se fora do normal) × parte do tempo × fator; estação com poucos pacotes ou sem real: média do tipo (peso: pacotes).
    Devolve (aba no formato das áreas, linhas da tabela Tempo por estação).
    """
    p = premissas()["targets"]
    etapa, tipos, parte = ETAPAS_REAL_ETAPA[aba]
    valores, todos, linhas = {}, {}, []
    for tipo in tipos:
        rt = etapas[(etapas["etapa"] == etapa) & (etapas["tipo_cod"] == tipo)]
        b = _base_estacao(rt, "h", mes_base, usar_media)   # "fora do normal" no tempo inteiro, antes da parte
        x = rt[(rt["mes"] == mes_base) & (rt["pacotes"] >= p["min_pacotes_estacao"])]
        media = _media_pond(x["h"], x["pacotes"]) * parte
        # na coleta, o SOC que recebe é o 1º SOC (caminho sem FMH)
        rede = _codigos_da_rede(malha, tipo, ["SOC1"] if aba == "meta_2_1" and tipo == "SOC" else None)
        for cod in sorted(set(b.index) | set(rede.values())):
            info = b.loc[cod] if cod in b.index else None
            partida = info["ponto_de_partida_h"] * parte if info is not None else np.nan
            pac = info["pacotes"] if info is not None else 0
            if partida == partida and pac >= p["min_pacotes_estacao"]:
                origem = ORIGEM_MEDIA_ESTACAO if info["usa_media_3m"] else ORIGEM_REAL_ESTACAO
                partida_uso = partida
            else:
                origem = (f"average of the {tipo} actuals (few parcels in the base month)" if partida == partida
                          else f"average of the {tipo} actuals (no actual time)")
                partida_uso = media
            valores[cod] = {m: partida_uso * fator[m] for m in meses}
            linhas.append({"aba": aba, "etapa": oque, "estacao": cod, "tipo": tipo, "origem": origem,
                           "na_rede": cod in set(rede.values()), "pacotes_mes_base": pac,
                           "real_mes_base_h": info["real_base_h"] * parte if info is not None else np.nan,
                           "media_3m_h": info["media_3m_h"] * parte if info is not None else np.nan,
                           "fora_do_normal": bool(info["fora_do_normal"]) if info is not None else False,
                           "ponto_de_partida_h": partida_uso, **{f"h_{m[:7]}": v for m, v in valores[cod].items()}})
        todos.update({c: c for c in sorted(set(b.index) | set(rede.values()))})
        todos.update(rede)   # cada código cru da rede também ganha linha (mesmo valor do código limpo)
    aba_df = pd.DataFrame([{"code": cru, "Estação": "", "Origem": "actual × Targets",
                            **{m: valores[limpo][m] for m in meses}} for cru, limpo in todos.items()])
    return aba_df, linhas


# ---------------- By Step (média Brasil) ----------------
def _by_step_base(by_step_bruto, mes_base):
    """Realizado da By Step no mês-base (ou o último antes), Brasil: código da etapa × canal → bwt_n, bwt_d."""
    r = preparar_realizado(by_step_bruto)
    r = r[r["main_route"] == ROTA_BR]
    meses = sorted(m for m in r["attempt_month"].unique() if m <= mes_base)
    if not meses:
        raise ValueError("O realizado da By Step não tem o mês-base nem meses antes dele.")
    usado = meses[-1]
    r = r[r["attempt_month"] == usado].copy()
    r["codigo"] = r["kpi"].str.split(" ").str[0]
    return r, usado


def _media_by_step(r, codigos, canais):
    x = r[r["codigo"].isin(codigos) & r["spx_channel"].isin(canais)]
    return float(x["bwt_n"].sum() / x["bwt_d"].sum()) if x["bwt_d"].sum() > 0 else np.nan


# ---------------- fila de chegada no SOC ----------------
def fila_por_soc(lh_real):
    """Fila real (chegou → recebido) por SOC de destino e mês: média das rotas que chegam nele (peso: pacotes)."""
    l = lh_real.copy()
    l["mes"] = _mes(l["mes"]).to_numpy()
    l["codigo"] = codigo_limpo(l["rota"].astype(str).str.split(">").str[-1]).to_numpy()
    l = l[l["codigo"].str.startswith("SOC-")].copy()
    l["pacotes"] = pd.to_numeric(l["pacotes"], errors="coerce")
    fila = pd.to_numeric(l["fila_media"], errors="coerce")
    l["fila_media"] = fila.where(fila > 0)   # não existe tempo zero: 0 = vazio
    g = l.groupby(["codigo", "mes"]).apply(
        lambda x: pd.Series({"pacotes": x["pacotes"].sum(), "fila_h": _media_pond(x["fila_media"], x["pacotes"])}),
        include_groups=False)
    return g.reset_index()


# ---------------- ajuste de cada caminho pela rota da Targets ----------------
VIAGENS_PARA_SOC = [  # (coluna da viagem, estação de origem, estação de destino): as que têm fila de chegada no SOC
    ("bwt_lh_fmh_to_soc", "FMH", "SOC1"), ("bwt_lh_fbs_to_soc", "FMH", "SOC1"),
    ("bwt_lh_soc1_to_soc2", "SOC1", "SOC2"), ("bwt_lh_soc2_to_soc3", "SOC2", "SOC3"),
    ("bwt_lh_soc3_to_soc4", "SOC3", "SOC4")]
APT, FBS = "bwt_apt_paid_to_dropoff", "bwt_fbs_processing"


def canal_e_rota(caminhos):
    """Canal (SPX ou FBS) e rota da Targets de cada caminho, pela SP Metropolitana na origem e no destino."""
    fbs = pd.to_numeric(caminhos["fbs_flag"], errors="coerce").fillna(0).astype(int) == 1
    o = caminhos["origin_spm"].astype(str) == "SPM"
    d = caminhos["dest_spm"].astype(str) == "SPM"
    return (pd.Series(np.where(fbs, "FBS", "SPX"), index=caminhos.index),
            pd.Series(np.select([o & d, d], ["SPM>SPM", "BR>SPM"], "BR>not SPM"), index=caminhos.index))


def fila_das_viagens(caminhos, rotas):
    """{coluna da viagem: horas de fila de chegada no SOC dentro dela, por caminho} (fila da rota do trecho)."""
    r = rotas.copy()
    r["mes"] = r["period_start"].astype(str).str[:10]
    fila = pd.to_numeric(r.drop_duplicates(["mes", "Route"]).set_index(["mes", "Route"])["TT Queue and Unloading"],
                         errors="coerce").fillna(0.0)
    mes = caminhos["period_start"].astype(str).str[:10]
    saida = {}
    for coluna, de, para in VIAGENS_PARA_SOC:
        horas = pd.Series(0.0, index=caminhos.index)
        usa = pd.to_numeric(caminhos[coluna], errors="coerce").fillna(0) > 0
        if usa.any():
            rota = (caminhos.loc[usa, de].astype(str).str.replace("(XD)", "", regex=False) + ">"
                    + caminhos.loc[usa, para].astype(str).str.replace("(XD)", "", regex=False))
            horas.loc[usa] = fila.reindex(list(zip(mes[usa], rota))).fillna(0.0).to_numpy()
        saida[coluna] = horas
    return saida


def ajustar_por_rota(bwt, rotas, fatores_rota):
    """
    As abas de estação foram montadas com o fator Brasil; cada caminho passa a usar o fator da sua rota:
      estações e fila de chegada no SOC × ajuste da rota (fator da rota ÷ fator Brasil);
      processamento no FBS × ajuste do FBS; APT do SPX = APT da Targets da rota.
    Recalcula os totais do caminho e os resumos (raw_bwt e 1º SOC).
    """
    from .bwt import COLUNAS_OPERACIONAL, COLUNAS_TOTAL_XD, COMPONENTES, resumo, resumo_1o_soc
    c = bwt["bwt_caminhos"].copy()
    canal, rota = canal_e_rota(c)
    mes = c["period_start"].astype(str).str[:10]
    f = fatores_rota.set_index(["mes", "canal", "rota"])
    chave = list(zip(mes, canal, rota))
    aj = pd.Series(f["ajuste_estacoes"].reindex(chave).to_numpy(), index=c.index).fillna(1.0)
    aj_fbs = pd.Series(f["ajuste_fbs"].reindex(chave).to_numpy(), index=c.index).fillna(1.0)
    apt = pd.Series(f["apt_h"].reindex(chave).to_numpy(), index=c.index)
    viagens = {col for col, _, fonte in COMPONENTES if fonte.startswith("TTFinal da rota")}
    estacoes = [col for col, _, _ in COMPONENTES if col not in viagens | {APT, FBS}]
    filas = fila_das_viagens(c, rotas)
    for col in estacoes:
        c[col] = pd.to_numeric(c[col], errors="coerce") * aj
    c[FBS] = pd.to_numeric(c[FBS], errors="coerce") * aj_fbs
    tem_apt = (canal == "SPX") & (pd.to_numeric(c[APT], errors="coerce") > 0) & apt.notna()
    c.loc[tem_apt, APT] = apt[tem_apt]
    for col, horas in filas.items():
        c[col] = pd.to_numeric(c[col], errors="coerce") + (aj - 1.0) * horas
    horas = c[[x for x, _, _ in COMPONENTES]].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    c["bwt_total_hours"] = horas[COLUNAS_OPERACIONAL].sum(axis=1)
    c["bwt_total_hours_XD"] = horas[COLUNAS_TOTAL_XD].sum(axis=1)
    return {**bwt, "bwt_caminhos": c, "bwt_resumo": resumo(c), "bwt_1o_soc": resumo_1o_soc(c)}


# ---------------- montagem ----------------
def montar(entradas, malha):
    """
    Devolve {"metas": abas de meta no formato das áreas, "arrived_received": fila por SOC, "tempo_por_estacao",
    "fatores_targets", "curva_soc_novo", "curva_soc_novo_detalhe", "avisos": [(checagem, itens, ação)]}.
    """
    p = premissas()["targets"]
    longo, mes_base = entradas.get("targets"), entradas.get("targets_mes_base")
    faltam = [n for n, v in [("BWT Targets (aba Target)", longo), ("mês-base da BWT Targets", mes_base),
                             ("tempo real por estação (consulta historico_3)", entradas.get("tempo_real_estacoes")),
                             ("tempo real das viagens (consulta lh_real_por_rota)", entradas.get("lh_real")),
                             ("By Step realizado", entradas.get("by_step_realizado"))]
              if v is None or (isinstance(v, pd.DataFrame) and v.empty)]
    if faltam:
        raise FileNotFoundError("Modo 'real × Targets' sem: " + "; ".join(faltam) + ".")
    meses = sorted(_mes(malha["period_start"]).dropna().unique())
    fat = fatores_da_targets(longo, mes_base, meses)
    f_op = dict(zip(fat["mes"], fat["fator_operacao"]))
    f_fbs = dict(zip(fat["mes"], fat["fator_fbs"]))
    apt = dict(zip(fat["mes"], fat["apt_h"]))
    usar_media = set(p.get("usar_media_3_meses", []))

    real = preparar_real(entradas["tempo_real_estacoes"])
    primeiro, inicio = primeiros_meses(real)
    por_idade, curva, curva_detalhe = curva_soc_novo(real, mes_base)
    linhas, metas, avisos = [], {}, []

    # --- estações com real próprio: SOC, FMH, HUB, XPT ---
    medias_tipo = {}
    for aba, tipo, coluna, oque in ETAPAS_ESTACAO:
        rt = real[real["tipo_cod"] == tipo]
        b = _base_estacao(rt, coluna, mes_base, usar_media)
        if tipo == "SOC":
            antigos = [c for c, m in primeiro.items() if m == inicio]
            x = rt[(rt["mes"] == mes_base) & rt["codigo"].isin(antigos)]
        else:
            x = rt[(rt["mes"] == mes_base) & (rt["pacotes"] >= p["min_pacotes_estacao"])]
        media = _media_pond(x[coluna], x["pacotes"])
        medias_tipo[aba] = media
        rede = _codigos_da_rede(malha, tipo)
        codigos = sorted(set(b.index) | set(rede.values()))
        valores = {}
        for cod in codigos:
            info = b.loc[cod] if cod in b.index else None
            partida = info["ponto_de_partida_h"] if info is not None else np.nan
            pac = info["pacotes"] if info is not None else 0
            idade_base = _idade(primeiro.get(cod), mes_base) if tipo == "SOC" else None
            if tipo == "SOC" and (cod not in primeiro or (primeiro[cod] != inicio and idade_base < IDADE_MADURO)):
                origem = ORIGEM_SOC_NOVO if cod in primeiro else ORIGEM_SOC_A_ABRIR
                partida_uso = media
                por_mes = {m: media * _fator_idade(_idade(primeiro.get(cod), m), por_idade) * f_op[m] for m in meses}
            elif partida == partida and (tipo == "SOC" or pac >= p["min_pacotes_estacao"]):
                origem = ORIGEM_MEDIA_ESTACAO if info["usa_media_3m"] else ORIGEM_REAL_ESTACAO
                partida_uso = partida
                por_mes = {m: partida * f_op[m] for m in meses}
            else:
                origem = (f"average of the {tipo} actuals (few parcels in the base month)" if partida == partida
                          else f"average of the {tipo} actuals (no actual time)")
                partida_uso = media
                por_mes = {m: media * f_op[m] for m in meses}
            valores[cod] = por_mes
            linhas.append({"aba": aba, "etapa": oque, "estacao": cod, "tipo": tipo, "origem": origem,
                           "na_rede": cod in set(rede.values()), "pacotes_mes_base": pac,
                           "real_mes_base_h": info["real_base_h"] if info is not None else np.nan,
                           "media_3m_h": info["media_3m_h"] if info is not None else np.nan,
                           "fora_do_normal": bool(info["fora_do_normal"]) if info is not None else False,
                           "idade_mes_base": idade_base, "ponto_de_partida_h": partida_uso,
                           **{f"h_{m[:7]}": v for m, v in por_mes.items()}})
        # aba no formato da área: cada código cru da rede também ganha linha (mesmo valor do código limpo)
        todos = {**{c: c for c in codigos}, **rede}
        if aba in ("meta_3_0_1", "meta_3_0_2"):
            metas[aba] = pd.DataFrame([{"period_start": m, "code": cru, "ADO": "", "Fan Outs": "",
                                        "Target Received to Transporting": valores[limpo][m]}
                                       for m in meses for cru, limpo in todos.items()])
        else:
            metas[aba] = pd.DataFrame([{"code": cru, "Estação": "", "Origem": "actual × Targets",
                                        **{m: valores[limpo][m] for m in meses}} for cru, limpo in todos.items()])

    # --- coleta, chegada e entrega no HUB/XPT e FBS: real por estação (historico_4); sem ele, média Brasil ---
    r, mes_by_step = _by_step_base(entradas["by_step_realizado"], mes_base)
    if mes_by_step != mes_base:
        avisos.append(("By Step actual without the base month", [mes_base[:7]],
                       f"Used {mes_by_step[:7]}. Run the By Step query for the base month."))
    etapas = entradas.get("tempo_real_etapas")
    etapas = preparar_etapas(etapas) if etapas is not None and not etapas.empty else None
    if etapas is not None:
        etapas, ligados = ligar_fbs_ao_soc(etapas, fbs_no_mesmo_lugar(entradas.get("estacoes_estado"),
                                                                      entradas.get("distancias")))
        if ligados:
            avisos.append(("FBS measured under the code of the SOC at the same site (for information)", ligados,
                           "Same station_id or 0 km in the distances: in the actuals, the Full parcel leaves this FBS "
                           "with the SOC code. The FBS uses the time of these rows (paid → departure). No action."))
    sem_real = []
    for aba, codigos_bs, canais, parte, oque in ETAPAS_BRASIL:
        fator = f_fbs if aba == "meta_3_1" else f_op
        if tem_real_da_etapa(etapas, aba, mes_base):
            metas[aba], novas = etapa_por_estacao(etapas, aba, oque, malha, mes_base, meses, fator, usar_media)
            linhas.extend(novas)
            continue
        if aba in ETAPAS_REAL_ETAPA:
            sem_real.append(f"{oque} ({ETAPAS_REAL_ETAPA[aba][0]})")
        base = _media_by_step(r, codigos_bs, canais) * parte
        por_mes = {m: base * fator[m] for m in meses}
        metas[aba] = pd.DataFrame([{"code": ESTACAO_BRASIL, "Estação": "Brazil average (By Step)", "Origem": "",
                                    **por_mes}])
        linhas.append({"aba": aba, "etapa": oque, "estacao": ESTACAO_BRASIL, "tipo": TIPO_BRASIL,
                       "origem": f"Brazil average of By Step actual ({' + '.join(codigos_bs)})",
                       "na_rede": True, "ponto_de_partida_h": base, **{f"h_{m[:7]}": v for m, v in por_mes.items()}})
    if sem_real:
        avisos.append(("leg without actual by station in the base month: uses the By Step Brazil average", sem_real,
                       "Run consultas/historico_4_etapas_por_estacao.sql in Data Studio, save it as "
                       "dados_reais/tempo_real_etapas.csv and run again."))

    # --- dropoff → coleta ([T] 2.0): LT*Share, LT e Share, SPX D2D ---
    x07 = r[(r["codigo"] == "M07") & (r["spx_channel"] == "SPX D2D")]
    tot = r[(r["kpi"] == "FLOW BWT TOT") & (r["spx_channel"] == "SPX D2D")]
    lt = float(x07["bwt_n"].sum() / x07["bwt_d"].sum())
    share = float(x07["bwt_d"].sum() / tot["bwt_d"].sum())
    metas["meta_2_0"] = pd.DataFrame([{m: lt * share * f_op[m] for m in meses},
                                      {m: lt * f_op[m] for m in meses},
                                      {m: f"{share:.4%}" for m in meses}])
    linhas.append({"aba": "meta_2_0", "etapa": "Dropoff → pickup (LT × % of orders with dropoff)",
                   "estacao": ESTACAO_BRASIL, "tipo": TIPO_BRASIL,
                   "origem": f"By Step actual M07: LT {lt:.2f}h × {share:.1%} of SPX orders",
                   "na_rede": True, "ponto_de_partida_h": lt * share,
                   **{f"h_{m[:7]}": lt * share * f_op[m] for m in meses}})

    # --- APT ([T] 1.0): meta da Targets, direto ---
    metas["meta_1_0"] = pd.DataFrame([{m: apt[m] for m in meses}])
    linhas.append({"aba": "meta_1_0", "etapa": "APT: paid → picked up or dropped off", "estacao": ESTACAO_BRASIL,
                   "tipo": TIPO_BRASIL, "origem": "APT target from BWT Targets (days × 24), no factor",
                   "na_rede": True,
                   "ponto_de_partida_h": apt.get(mes_base, np.nan), **{f"h_{m[:7]}": apt[m] for m in meses}})

    # --- fila de chegada no SOC ([T] 4.1) ---
    filas = fila_por_soc(entradas["lh_real"])
    fb = _base_estacao(filas, "fila_h", mes_base, usar_media)
    no_base = filas[filas["mes"] == mes_base]
    media_fila = _media_pond(no_base["fila_h"], no_base["pacotes"])
    rede_soc = _codigos_da_rede(malha, "SOC")
    socs_fila = sorted(set(fb.index) | set(rede_soc.values()))
    fila = {}
    for cod in socs_fila:
        partida = fb.loc[cod, "ponto_de_partida_h"] if cod in fb.index else np.nan
        tem = partida == partida
        fila[cod] = {m: (partida if tem else media_fila) * f_op[m] for m in meses}
        linhas.append({"aba": "arrived_received", "etapa": "SOC arrival queue (arrived → received)",
                       "estacao": cod, "tipo": "SOC",
                       "origem": (ORIGEM_MEDIA_FILA if tem and fb.loc[cod, "usa_media_3m"]
                                  else ORIGEM_FILA_SOC if tem else "average of the SOC queue actuals"),
                       "na_rede": cod in set(rede_soc.values()),
                       "real_mes_base_h": fb.loc[cod, "real_base_h"] if cod in fb.index else np.nan,
                       "media_3m_h": fb.loc[cod, "media_3m_h"] if cod in fb.index else np.nan,
                       "fora_do_normal": bool(fb.loc[cod, "fora_do_normal"]) if cod in fb.index else False,
                       "ponto_de_partida_h": partida if tem else media_fila,
                       **{f"h_{m[:7]}": v for m, v in fila[cod].items()}})
    antes = _anterior(meses[0], 1)   # 1ª coluna de mês da aba não é convertida pela rota (paridade): fica de folga
    todos_soc = {**{c: c for c in socs_fila}, **rede_soc}
    arrived = pd.DataFrame([{"code": cru, "SOC": "", antes: fila[limpo][meses[0]], **fila[limpo]}
                            for cru, limpo in todos_soc.items()])

    tabela = pd.DataFrame(linhas)
    # "fora do normal" só vale para quem usa o próprio real do mês-base (SOC novo e média do tipo não usam)
    proprio = tabela["origem"].isin(ORIGENS_PROPRIO_REAL)
    tabela["fora_do_normal"] = tabela["fora_do_normal"].fillna(False).astype(bool) & proprio
    fora = tabela[tabela["fora_do_normal"] & tabela["na_rede"].astype(bool)].sort_values(
        "pacotes_mes_base", ascending=False)
    ref = nome_referencia()
    avisos.append(("station with an outlier base month",
                   [f"{e} · {a} · {r_:.1f}h in the base month vs {m3:.1f}h ({ref})"
                    for a, e, r_, m3 in fora[["etapa", "estacao", "real_mes_base_h", "media_3m_h"]].itertuples(
                        index=False)],
                   (f"These stations use the {ref} (base month) as starting point "
                    "([targets] fora_do_normal_usa_media = true). " if premissas()["targets"].get(
                        "fora_do_normal_usa_media", False) else
                    "Decide for each one: keep the base month, or add the station to [targets] usar_media_3_meses "
                    "(premissas.toml). ") + "Full list: Station Times tab, column 'Outlier?'."))
    return {"metas": metas, "arrived_received": arrived, "tempo_por_estacao": tabela, "fatores_targets": fat,
            "fatores_targets_rota": fatores_por_rota(longo, mes_base, meses, fat),
            "curva_soc_novo": curva, "curva_soc_novo_detalhe": curva_detalhe, "mes_base": mes_base,
            "medias_tipo": medias_tipo, "avisos": avisos}
