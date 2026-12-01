"""
BWT Targets (planilha geral de metas de BWT, aba Target): metas de BWT, APT e CDT por canal × rota × mês, em DIAS.
Até o mês-base (último mês fechado da Targets, Projection!C5) os valores são o real; depois, a meta.

Fator do mês (premissa [targets]):
    fator = valor da Targets no mês ÷ valor da Targets no mês-base
  - operação (estações e fila de chegada no SOC): CDT do SPX All, Brasil (o BWT sem o APT);
  - FBS (processamento no FBS): BWT do Fulfillment D2D, Brasil;
  - APT: a meta de APT do SPX All, Brasil, direto (dias × 24), sem fator.
"""
import re

import numpy as np
import pandas as pd

from ..configuracao import premissas

_MESES_EN = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                         "dec"], start=1)}
_MESES_PT = {"fev": 2, "abr": 4, "mai": 5, "ago": 8, "set": 9, "out": 10, "dez": 12}
COLUNAS_CHAVE = ["KPI", "Status", "Channel", "Route"]


def mes_da_targets(texto):
    """'Oct/26', 'out/26', '2026-10-01', '2026-10-01 00:00:00' ou '10/1/2026' → '2026-10-01'; senão None."""
    t = str(texto).strip()
    m = re.fullmatch(r"([A-Za-zç]{3})[a-z]*[/\- ](\d{2}|\d{4})", t)
    if m:
        nome = m.group(1).lower()
        mes = _MESES_EN.get(nome) or _MESES_PT.get(nome)
        if mes:
            ano = int(m.group(2))
            return f"{ano + 2000 if ano < 100 else ano:04d}-{mes:02d}-01"
    d = pd.to_datetime(t, errors="coerce", dayfirst=False)
    return None if pd.isna(d) else d.strftime("%Y-%m-01")


def ler_targets(grade):
    """Aba Target (cabeçalho na 1ª linha) → tabela longa: kpi, status, canal, rota, mes, dias ('-' = vazio)."""
    if grade is None or grade.empty:
        return pd.DataFrame(columns=["kpi", "status", "canal", "rota", "mes", "dias"])
    meses = {c: mes_da_targets(c) for c in grade.columns}
    meses = {c: m for c, m in meses.items() if m}
    longo = grade.melt(id_vars=[c for c in COLUNAS_CHAVE if c in grade.columns], value_vars=list(meses),
                       var_name="coluna", value_name="valor")
    longo["mes"] = longo["coluna"].map(meses)
    longo["dias"] = pd.to_numeric(longo["valor"].astype(str).str.replace(",", ".", regex=False), errors="coerce")
    longo = longo.rename(columns={"KPI": "kpi", "Status": "status", "Channel": "canal", "Route": "rota"})
    for c in ["kpi", "status", "canal", "rota"]:
        longo[c] = longo[c].astype(str).str.strip()
    return longo[["kpi", "status", "canal", "rota", "mes", "dias"]].reset_index(drop=True)


def ler_mes_base(tabela):
    """Célula do mês-base (AH2 da aba BWT Targets na Inputs Rodagem) → 'AAAA-MM-01' ou None."""
    if tabela is None or tabela.empty:
        return None
    return mes_da_targets(tabela.iloc[0, 0])


def serie(longo, kpi, canal, rota, status=None):
    """Valores (dias) de uma linha da Targets, por mês."""
    status = status or premissas()["targets"]["status"]
    s = longo[(longo["kpi"] == kpi) & (longo["canal"] == canal) & (longo["rota"] == rota) & (longo["status"] == status)]
    return s.drop_duplicates("mes").set_index("mes")["dias"]


ROTAS_CAMINHO = ["BR>not SPM", "BR>SPM", "SPM>SPM"]   # rota da Targets de cada caminho (pela SP Metropolitana)


def serie_da_premissa(longo, nome, rota=None):
    """Série de [targets] <nome> (operacao, fbs ou apt) na rota; operação com operacao_menos_apt = BWT − APT."""
    p = premissas()["targets"]
    kpi, canal, rota_p = p[nome]
    rota = rota or rota_p
    s = serie(longo, kpi, canal, rota)
    if nome == "operacao" and p.get("operacao_menos_apt", False):
        s = s - serie(longo, p["apt"][0], p["apt"][1], rota).reindex(s.index)
    return s


def rotulo_da_premissa(nome, rota=None):
    p = premissas()["targets"]
    kpi, canal, rota_p = p[nome]
    if nome == "operacao" and p.get("operacao_menos_apt", False):
        kpi = f"{kpi} − APT ({p['apt'][1]})"
    return f"{kpi} · {canal} · {rota or rota_p}"


def fatores_por_rota(longo, mes_base, meses, fatores_brasil):
    """
    Fator de cada canal × rota da Targets (cada caminho usa o da sua rota), e o ajuste sobre o fator Brasil
    (as abas de estação são montadas com o fator Brasil; o caminho multiplica pelo ajuste):
      SPX: estações e fila = CDT do SPX All da rota; APT = APT do SPX All da rota (dias × 24)
      FBS: estações, fila e processamento no FBS = BWT do Fulfillment D2D da rota
      ajuste das estações = fator da rota ÷ fator Brasil de operação; ajuste do FBS = fator da rota ÷ fator Brasil do FBS
    Linha da Targets sem valor (ex.: '-'): ajuste 1 e APT Brasil.
    """
    p = premissas()["targets"]
    br = fatores_brasil.set_index("mes")
    linhas = []
    for canal, nome_premissa in [("SPX", "operacao"), ("FBS", "fbs")]:
        for rota in ROTAS_CAMINHO:
            s = serie_da_premissa(longo, nome_premissa, rota).dropna()
            apt = serie(longo, p["apt"][0], p["apt"][1], rota).dropna() * 24
            for mes in meses:
                usar = mes if mes in s.index else max([m for m in s.index if m <= mes], default=None)
                fator = s.get(usar, np.nan) / s.get(mes_base, np.nan) if usar else np.nan
                f_br = br.loc[mes, "fator_operacao"] if canal == "SPX" else br.loc[mes, "fator_fbs"]
                linhas.append({
                    "mes": mes, "canal": canal, "rota": rota, "serie": rotulo_da_premissa(nome_premissa, rota),
                    "mes_dias": s.get(usar, np.nan) if usar else np.nan, "base_dias": s.get(mes_base, np.nan),
                    "fator_rota": fator, "fator_brasil": f_br,
                    "ajuste_estacoes": fator / br.loc[mes, "fator_operacao"] if fator == fator else 1.0,
                    "ajuste_fbs": (fator / br.loc[mes, "fator_fbs"] if fator == fator else 1.0) if canal == "FBS" else 1.0,
                    "apt_h": (apt.get(mes, np.nan) if canal == "SPX" else 0.0)})
    t = pd.DataFrame(linhas)
    t["apt_h"] = t["apt_h"].fillna(t["mes"].map(br["apt_h"]).where(t["canal"] == "SPX", 0.0))
    return t


def fatores(longo, mes_base, meses):
    """
    Uma linha por mês da rodada: valor da Targets no mês e no mês-base e o fator, para operação e FBS; APT em horas.
    Mês fora da Targets: usa o último mês que ela tem (e avisa na coluna 'observacao').
    """
    linhas = []
    series = {nome: serie_da_premissa(longo, nome) for nome in ["operacao", "fbs", "apt"]}
    for mes in meses:
        linha = {"mes": mes, "mes_base": mes_base, "observacao": ""}
        for nome in ["operacao", "fbs", "apt"]:
            s = series[nome].dropna()
            usar = mes if mes in s.index else (max([m for m in s.index if m <= mes], default=None))
            if usar is None:
                usar = min(s.index, default=None)
            if usar != mes:
                linha["observacao"] = f"month not in Targets: uses {usar[:7] if usar else 'nothing'}"
            valor = s.get(usar, np.nan) if usar else np.nan
            base = s.get(mes_base, np.nan)
            linha[f"{nome}_serie"] = rotulo_da_premissa(nome)
            linha[f"{nome}_mes_dias"] = valor
            linha[f"{nome}_base_dias"] = base
            if nome != "apt":
                linha[f"fator_{nome}"] = valor / base if base and base == base else np.nan
        linha["apt_h"] = linha["apt_mes_dias"] * 24
        linhas.append(linha)
    return pd.DataFrame(linhas)


def congelar_depois_de(longo, mes):
    """Cenário "igual ao mês": todo mês depois de `mes` fica com o valor da Targets em `mes` (fator congelado)."""
    chave = ["kpi", "status", "canal", "rota"]
    base = longo[longo["mes"] == mes].drop_duplicates(chave).set_index(chave)["dias"]
    novo = longo.copy()
    depois = novo["mes"] > mes
    novo.loc[depois, "dias"] = base.reindex(list(zip(*[novo.loc[depois, c] for c in chave]))).to_numpy()
    return novo
