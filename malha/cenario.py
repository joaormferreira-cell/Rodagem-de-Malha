"""
Cenário "ano que vem sem melhoria na malha" (pedido de 26/11/2026: target de 2027, mês a mês, na By Step antiga).

  - Malha = os caminhos de hoje (demanda do mês-base). Nenhum caminho novo.
  - Volume = forecast S&OP: cada caminho recebe a variação do seu grupo (canal × estado de origem × estado de destino).
    Estação do forecast que ainda não existe (HUB/SOC novo) entra no estado dela (pelo código); destino 3PL fica fora.
  - Inputs mensais (metas [T], APT, dropoff, fila no destino) = o mesmo mês do ano de referência.
  - Rotas = as de hoje: expressa que só começa depois do mês-base não entra.
  - Regras de hoje (zero = vazio, transbordo com tempo, curva de SOC novo pela idade do SOC no mês do cenário).
Usado por teste_local/cenario_2027_sem_melhorias.py.
"""
import re

import numpy as np
import pandas as pd

UF = {"AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará",
      "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso",
      "MS": "Mato Grosso do Sul", "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná",
      "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte",
      "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo",
      "SE": "Sergipe", "TO": "Tocantins"}
SEM_ESTADO = "SEM ESTADO"
CHAVE = ["canal", "estado_origem", "estado_destino"]


def _sem_sufixo(codigo):
    return re.sub(r"(\[.*?\]|_fix|-X)$", "", str(codigo).strip())


def mapa_estados(estacoes):
    """Tabela de estações (station_code, state_name) → função código → estado (None se não der para saber)."""
    tab = estacoes[["station_code", "state_name"]].dropna()
    tab = tab[~tab["state_name"].isin(["", "%null%"])]
    exato = dict(zip(tab["station_code"], tab["state_name"]))
    limpo = {}
    for c, e in exato.items():
        limpo.setdefault(_sem_sufixo(c), e)
    prefixo = (tab.assign(p=tab["station_code"].map(lambda c: "-".join(_sem_sufixo(c).split("-")[:2])))
               .groupby("p")["state_name"].agg(lambda s: s.mode().iat[0]).to_dict())

    def estado(codigo):
        c = str(codigo).strip()
        if c in exato:
            return exato[c]
        s = _sem_sufixo(c)
        if s in limpo:
            return limpo[s]
        m = re.match(r"^(?:HUB|XPT)-L([A-Z]{2})-", s)                    # HUB-LSP-156 → SP
        if m and m.group(1) in UF:
            return UF[m.group(1)]
        m = re.match(r"^(?:SOC|FBS)-([A-Z]{2})\d", s)                     # SOC-PR6 → PR
        if m and m.group(1) in UF:
            return UF[m.group(1)]
        return prefixo.get("-".join(s.split("-")[:2]))                   # FMH-SAO-56 → estado das FMH-SAO
    return estado


def _distribuicao(df, coluna_codigo, estado):
    d = df.assign(estado=df[coluna_codigo].map(estado))
    d = d[d["estado"].notna()]
    s = d.groupby("estado")["pedidos"].sum()
    return s / s.sum() if s.sum() > 0 else s


def distribuir_sem_estado(forecast, diagnostico, estado):
    """
    Linhas SEM ESTADO do forecast → estados, na proporção do volume das estações sem estado (diagnóstico).
    Destino 3PL (e estação que não dá para saber o estado) sai do volume. Devolve (forecast, texto do que foi feito).
    """
    f = forecast.copy()
    d = diagnostico.copy()
    d["pedidos"] = pd.to_numeric(d["pedidos"], errors="coerce").fillna(0.0)
    dest = d[d["bloco"] == "destino sem estado"]
    conhecido = dest["campo1"].map(estado).notna()
    fica = dest.loc[conhecido, "pedidos"].sum() / dest["pedidos"].sum() if dest["pedidos"].sum() else 1.0
    dist_dest = _distribuicao(dest, "campo1", estado)
    orig = d[d["bloco"] == "origem sem estado"].copy()
    orig["canal"] = np.where(orig["campo2"].astype(str).str.upper() == "FULL", "Fulfillment", "SPX")
    dist_orig = {c: _distribuicao(g, "campo1", estado) for c, g in orig.groupby("canal")}

    linhas = []
    for r in f.to_dict("records"):
        origens = {r["estado_origem"]: 1.0}
        if r["estado_origem"] == SEM_ESTADO:
            dist = dist_orig.get(r["canal"], dist_orig.get("SPX", pd.Series(dtype=float)))
            origens = dist.to_dict()
        destinos = {r["estado_destino"]: 1.0}
        if r["estado_destino"] == SEM_ESTADO:
            destinos = {e: p * fica for e, p in dist_dest.items()}
        for eo, po in origens.items():
            for ed, pd_ in destinos.items():
                linhas.append({**r, "estado_origem": eo, "estado_destino": ed, "pedidos": r["pedidos"] * po * pd_})
    novo = pd.DataFrame(linhas)
    texto = (f"Stations with no state: destination → {len(dist_dest)} states by station code ({fica:.0%} of the "
             "volume stays; the rest is a 3PL destination or a station with no known state); origin → "
             f"{sum(len(v) for v in dist_orig.values())} states.")
    return novo.groupby(["mes"] + CHAVE, as_index=False)["pedidos"].sum(), texto


def ajustar_full(forecast, pct_full):
    """
    Full = pct do total do mês (pct_full: {mes 'AAAA-MM-01': fração}). A distribuição por estado é a do próprio mês
    quando o forecast tem Full nele; senão, a do último mês com Full.
    """
    f = forecast.copy()
    com_full = sorted(f.loc[(f["canal"] == "Fulfillment") & (f["pedidos"] > 0), "mes"].unique())
    for mes, p in pct_full.items():
        mes_modelo = mes if mes in com_full else com_full[-1]
        modelo = f[(f["canal"] == "Fulfillment") & (f["mes"] == mes_modelo)]
        spx = f.loc[(f["mes"] == mes) & (f["canal"] == "SPX"), "pedidos"].sum()
        total_full = spx * p / (1 - p)
        novo = modelo.assign(mes=mes, pedidos=modelo["pedidos"] / modelo["pedidos"].sum() * total_full)
        f = pd.concat([f[~((f["mes"] == mes) & (f["canal"] == "Fulfillment"))], novo], ignore_index=True)
    return f


def demanda_do_cenario(base, forecast, estado, nivel):
    """
    base: demanda do mês-base (os caminhos de hoje, formato da API demanda_bwt_). forecast: pedidos por mês × grupo.
    nivel: {mes: pedidos/dia do total}. Cada caminho fica com a parte que ele tem hoje no seu grupo; o grupo fica com
    a parte do forecast no mês. Devolve (demanda no formato da API, cobertura por mês = % do forecast com caminho).
    """
    b = base.copy()
    b["ado"] = pd.to_numeric(b["forecast_ado"], errors="coerce").fillna(0.0)
    b["canal"] = np.where(b["origin"].astype(str).str.startswith("FBS"), "Fulfillment", "SPX")
    b["estado_origem"] = b["origin"].map(estado).fillna(SEM_ESTADO)
    b["estado_destino"] = b["destination"].map(estado).fillna(SEM_ESTADO)
    total_grupo = b.groupby(CHAVE)["ado"].transform("sum")
    b["parte"] = np.where(total_grupo > 0, b["ado"] / total_grupo.replace(0, np.nan), 0.0)
    grupos_com_caminho = set(map(tuple, b.loc[b["ado"] > 0, CHAVE].drop_duplicates().to_numpy()))
    saidas, cobertura = [], {}
    for mes, g in forecast.groupby("mes"):
        alvo = g.groupby(CHAVE)["pedidos"].sum()
        alvo = alvo / alvo.sum()
        tem = [k in grupos_com_caminho for k in alvo.index]
        cobertura[mes] = float(alvo[tem].sum())
        alvo = alvo[tem] / alvo[tem].sum()
        grupo = pd.Series(list(map(tuple, b[CHAVE].to_numpy())), index=b.index)
        ado = b["parte"] * grupo.map(alvo.to_dict()).fillna(0.0) * nivel[mes]
        fim = (pd.Timestamp(mes) + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d")
        saidas.append(pd.DataFrame({"period_start": mes, "period_end": fim, "origin": b["origin"],
                                    "destination": b["destination"], "path": b["path"],
                                    "forecast_ado": ado.map(repr)}))
    return pd.concat(saidas, ignore_index=True), cobertura


def nivel_por_mes(diagnostico, pct_full, total_base, mes_ref, meses, mes_parcial=None):
    """
    Pedidos/dia de cada mês = pedidos/dia do mês-base × (forecast do mês ÷ forecast do mês de referência, por dia).
    Total do forecast sem CB; Full dos meses de pct_full = pct do total. Mês parcial no forecast usa o mês anterior.
    """
    d = diagnostico[diagnostico["bloco"] == "canal"].copy()
    d["pedidos"] = pd.to_numeric(d["pedidos"], errors="coerce").fillna(0.0)
    d = d[d["campo1"] != "CB"]
    d["mes"] = d["mes"].str[:10]
    spx = d[d["campo1"] != "FULL"].groupby("mes")["pedidos"].sum()
    full = d[d["campo1"] == "FULL"].groupby("mes")["pedidos"].sum()

    def por_dia(mes):
        total = spx.get(mes, 0.0) / (1 - pct_full[mes]) if mes in pct_full else spx.get(mes, 0.0) + full.get(mes, 0.0)
        return total / pd.Timestamp(mes).days_in_month

    nivel = {}
    for i, mes in enumerate(meses):
        fonte = meses[i - 1] if mes == mes_parcial and i else mes
        nivel[mes] = total_base * por_dia(fonte) / por_dia(mes_ref)
    return nivel


def _vazia(serie):
    return not (pd.to_numeric(serie, errors="coerce") > 0).any()


def repetir_ano(df, ano_ref, ano, meses, trocas=None, nome=""):
    """
    Inputs mensais: o mês do ano de referência vira o mesmo mês do ano do cenário (coluna de mês ou period_start).
    Não existe tempo zero: mês do ano de referência sem nenhuma meta na aba usa o 1º mês seguinte com meta (a meta
    ainda não existia), ou o último anterior. trocas (lista) recebe (aba, mês do cenário, mês usado).
    """
    if df is None or df.empty:
        return df
    novo = df.copy()
    cols_ref = [c for c in df.columns if re.match(rf"^{ano_ref}-\d{{2}}-01$", str(c))]
    for m in meses:
        de, para = f"{ano_ref}-{m:02d}-01", f"{ano}-{m:02d}-01"
        if de in df.columns:
            origem = de
            if _vazia(df[de]):
                depois = [c for c in cols_ref if c > de and not _vazia(df[c])]
                antes = [c for c in cols_ref if c < de and not _vazia(df[c])]
                origem = depois[0] if depois else (antes[-1] if antes else de)
                if trocas is not None and origem != de:
                    trocas.append((nome, para, origem))
            novo[para] = df[origem]
    if "period_start" in df.columns:
        ps = df["period_start"].astype(str)
        extra = df[ps.str[:7].isin([f"{ano_ref}-{m:02d}" for m in meses])].copy()
        extra["period_start"] = extra["period_start"].astype(str).str.replace(str(ano_ref), str(ano), n=1)
        novo = pd.concat([novo, extra], ignore_index=True)
    return novo


def sem_expressa_nova(expressas, corte):
    """Tira as linhas da planilha de expressas que só começam depois do corte (expressa nova = melhoria)."""
    datas = [pd.to_datetime(expressas[c], format="%d/%b/%y", errors="coerce")
             for c in ["Data da última alteração", "Data de ramp-up"] if c in expressas.columns]
    if not datas:
        return expressas, 0
    inicio = pd.concat(datas, axis=1).min(axis=1)
    fora = inicio > pd.Timestamp(corte)
    return expressas[~fora], int(fora.sum())


# ---------------- Excel do cenário ----------------
def gerar_excel(resultados, arquivo, resumo, descricao, fatores=None):
    """By Step antiga BR > BR e SPM > SPM do cenário + resumo por mês, no padrão das planilhas de BWT do time."""
    from .calculo.by_step_antiga import (CHECAGENS_ANTIGAS, ETAPAS_ANTIGAS, FULL, NOTA_FULL, NOTA_NAO_TRANSBORDO,
                                         SEM_CHECAGEM_ANTIGA, dados_by_step_antiga)
    from .excel_by_step import AbaByStep, escrever_aba, tabela_raw_antiga
    from .excel_padrao import (ABA_PREMISSAS, VALOR_PREMISSA, Coluna, Formatos, Tabela, escrever_check,
                               escrever_premissas)

    caminhos = resultados["bwt_caminhos"]
    raw = tabela_raw_antiga(caminhos)
    campos = {"mes": "mes", "rota": "recorte", "step": "step", "pedidos": "pedidos", "horas": "horas"}
    abas = []
    for rota, spm, rotulo in [("rota_br", False, "BR > BR"), ("rota_spm", True, "SPM > SPM")]:
        dados = dados_by_step_antiga(caminhos, spm=spm)
        linhas = [{"chave": col, "rotulos": [col, leg, tipo, status, "Hours"],
                   "obs": NOTA_FULL if col in FULL else (NOTA_NAO_TRANSBORDO if f"{col}_full" in FULL else ""),
                   "com_dado": True, "fora_da_soma": col in FULL}
                  for col, leg, tipo, status in ETAPAS_ANTIGAS]
        abas.append(AbaByStep(
            f"Legacy Steps {rotulo.split()[0]} 2027",
            f"2027 target with no network improvement · legacy By Step (bwt_* steps) · SPX D2D + FF D2D · {rotulo} · "
            f"excl. CB. All formulas on the {raw.nome} tab.",
            ["Step", "Leg", "Type", "Status", "UOM"], [44, 16, 11, 46, 7], linhas, dados, CHECAGENS_ANTIGAS,
            SEM_CHECAGEM_ANTIGA, raw, campos, rota, "total_antiga"))
    por_nome = {a.nome: a for a in abas}
    for a in abas:
        a.resultados(por_nome)

    # resumo: BWT total por mês em fórmula na base (BR e SPM) + premissas do mês (input)
    r = raw
    tot = r.df[r.df["step"] == VALOR_PREMISSA["total_antiga"]]
    bwt = {(rec, str(m)[:10]): h / p for rec, m, h, p in zip(tot["recorte"], tot["mes"], tot["horas"], tot["pedidos"])
           if p}
    d = resumo.copy()
    d["bwt_br"] = [bwt.get((VALOR_PREMISSA["rota_br"], m)) for m in d["mes"]]
    d["bwt_spm"] = [bwt.get((VALOR_PREMISSA["rota_spm"], m)) for m in d["mes"]]

    def bwt_fx(chave_rota):
        crit = (f"{r.rng('mes', True)},{{mes}},{r.rng('recorte', True)},{{P:{chave_rota}}},"
                f"{r.rng('step', True)},{{P:total_antiga}}")
        return f'=IFERROR(SUMIFS({r.rng("horas", True)},{crit})/SUMIFS({r.rng("pedidos", True)},{crit}),"")'

    tabela = Tabela("Summary 2027", d, [
        Coluna("Month", "mes", "input", data=True, fmt="mmm/yy", check=None, largura=10),
        Coluna("% Full in the volume", "pct_full", fmt="0.0%", largura=12),
        Coluna("Where the volume comes from", "fonte_full", "texto", largura=58),
        Coluna("Orders/day (SPX + Full, excl. CB)", "pedidos_dia", fmt="#,##0", largura=16),
        Coluna("% of the forecast with a path today", "cobertura", fmt="0.0%", largura=14),
        *([Coluna("BWT BR without seasonality (h)", "bwt_sem_saz", fmt="#,##0.00", largura=14, separador=True)]
          if "bwt_sem_saz" in d.columns else []),
        Coluna("BWT BR > BR (h)", "bwt_br", "formula", formula=bwt_fx("rota_br"), fmt="#,##0.00", largura=13,
               separador=True),
        Coluna("BWT SPM > SPM (h)", "bwt_spm", "formula", formula=bwt_fx("rota_spm"), fmt="#,##0.00", largura=13),
    ], descricao, f"Source: Rodagem de Malha 2.0 (scenario; script teste_local/cenario_2027_sem_melhorias.py). BWT = "
                  f"SUMIFS on the {raw.nome} tab, same as the total row of the Legacy Steps tabs.",
       congelar=1, o_que_confere="No errors and no negative numbers")

    saz = None
    if fatores is not None:   # fator de sazonalidade por etapa × mês (input da conta)
        from .calculo.by_step import KPI
        w = fatores.copy()
        meses_f = list(w.columns)
        w.columns = [f"f{i}" for i in range(len(meses_f))]
        w.insert(0, "etapa", [KPI.get(c, c) for c in w.index])
        saz = Tabela("Seasonality 2026", w.reset_index(drop=True), [
            Coluna("By Step leg", "etapa", "texto", largura=46),
            *[Coluna(m[:7], f"f{i}", fmt="0.000", largura=9, titulo_data=m, separador=(i == 0))
              for i, m in enumerate(meses_f)],
        ], "Seasonality factor of each leg, WITHOUT the improvement that happened during 2026: for each leg, a "
           "straight line is fitted to the average actual times from Jan to Nov/26 (the improvement trend; robust "
           "line: median of the slopes, so an outlier month such as January does not bend it); the seasonality of "
           "the month is actual ÷ line, and the factor = seasonality of the month ÷ seasonality of Nov/26 (By Step "
           "actual, SPX D2D + Fulfillment, BR - BR). The hours of each step of the scenario are multiplied by this "
           "factor. No actual in the month: 1.000. Limited to between 0.5 and 2.0.",
           "Source: By Step actual (dados_reais/by_step_realizado.csv + by_step_meses_antigos*.csv)",
           congelar=1, o_que_confere="No errors and no negative numbers")
    extras = []   # modo real × Targets: comparação com a Targets e fatores do mês (mesmas abas da rodagem)
    if resultados.get("rodagem_x_targets") is not None:
        from .excel_targets import abas_targets
        t = abas_targets(resultados)
        extras = [t["rodagem_x_targets"], t["fatores_targets"]]
    linhas_check = [(tabela.nome, tabela.n_falso == 0, tabela.o_que_confere)]
    linhas_check += [(x.nome, x.n_falso == 0, x.o_que_confere) for x in extras]
    if saz is not None:
        linhas_check.append((saz.nome, saz.n_falso == 0, saz.o_que_confere))
    linhas_check += [(a.nome, a.n_falso == 0, a.o_que_confere) for a in abas]
    linhas_check += [(ABA_PREMISSAS, True, "All assumptions filled in"), (raw.nome, raw.n_falso == 0,
                                                                              raw.o_que_confere)]
    mestre = sum(not ok for _, ok, _ in linhas_check)
    with pd.ExcelWriter(arquivo, engine="xlsxwriter") as xl:
        livro = xl.book
        f = Formatos(livro)
        tabela.escrever(livro, f, mestre)
        for x in extras:
            x.escrever(livro, f, mestre)
        for a in abas:
            escrever_aba(livro, a, abas, f, mestre)
        if saz is not None:
            saz.escrever(livro, f, mestre)
        escrever_check(livro, f, linhas_check, mestre)
        escrever_premissas(livro, f, mestre)
        raw.escrever(livro, f, mestre)
    return arquivo, d


# ---------------- Sazonalidade real por step (By Step realizado) ----------------
# step da Rodagem (bwt_*) → etapa da By Step de onde vem a sazonalidade (pickup: M10 com FMH, M09 sem)
STEP_KPI = {
    "bwt_apt_paid_to_dropoff": "M01", "bwt_dropoff_to_pickup": "M07", "bwt_fbs_processing": "M05+M06",
    "bwt_fmh_received_to_packed": "M18", "bwt_fmh_packed_to_transporting": "M19",
    "bwt_lh_fmh_to_soc": "M20", "bwt_lh_fbs_to_soc": "M13", "bwt_lh_fmh_to_lmh_arrived": "M21",
    "bwt_lh_fbs_to_lmh_arrived": "M15",
    "bwt_soc1_received_to_packed": "M24", "bwt_soc1_received_to_packed_full": "M24",
    "bwt_soc1_packed_to_transporting": "M25", "bwt_lh_soc1_to_soc2": "M26",
    "bwt_soc2_received_to_packed": "M27", "bwt_soc2_received_to_packed_full": "M27",
    "bwt_soc2_packed_to_transporting": "M28", "bwt_lh_soc2_to_soc3": "M29", "bwt_lh_soc3_to_soc4": "M29",
    **{f"bwt_soc{i}_received_to_packed{s}": "M30" for i in (3, 4) for s in ("", "_full")},
    **{f"bwt_soc{i}_packed_to_transporting": "M31" for i in (3, 4)},
    "bwt_lh_soc_to_lmh": "M32", "bwt_lh_soc_to_xpt_arrived": "M33",
    "bwt_lh_arrived_to_transported": "M41", "bwt_lh_transported_to_lmh_received": "M41",
    "bwt_lmh_received_to_LH_xpt_or_delivering": "M42", "bwt_lmh_transporting_to_xpt_arrived": "M43",
    "bwt_lh_xpt_arrived_to_xpt_received": "M48", "bwt_lh_lmh_transported_to_xpt_to_delivering": "M49",
    "bwt_hub_delivering_to_1st_attempt": "M62", "bwt_xpt_delivering_to_1st_attempt": "M63",
}


def fatores_sazonais(realizado_bruto, mes_ref, meses, ano_ref, recorte="BR - BR", limites=(0.5, 2.0),
                     sem_tendencia=True):
    """
    Fator de sazonalidade de cada etapa da By Step em cada mês do cenário (SPX D2D + Fulfillment, recorte BR - BR).
      sem_tendencia=True (padrão): tira a melhoria que aconteceu ao longo do ano de referência. Para cada etapa, uma
        linha reta robusta (mediana das inclinações) passa pelos tempos médios reais dos meses do ano (a tendência);
        a sazonalidade do mês é o quanto
        ele ficou acima/abaixo da linha (real ÷ linha). Fator = sazonalidade do mês ÷ sazonalidade do mês de
        referência. Etapa com menos de 3 meses de dado ou linha ≤ 0: sem tirar a tendência.
      sem_tendencia=False: fator = tempo real do mês ÷ tempo real do mês de referência (com a melhoria junto).
    Sem dado: 1,0. Limitado a [0,5; 2,0] para etapa com pouco pedido não distorcer. Devolve etapa × mês do cenário.
    """
    from .calculo.by_step import KPI
    from .calculo.meta_x_real import preparar_realizado
    r = preparar_realizado(realizado_bruto)
    r = r[r["main_route"] == recorte]
    g = r.groupby(["kpi", "attempt_month"])[["bwt_n", "bwt_d"]].sum()
    media = (g["bwt_n"] / g["bwt_d"].replace(0, np.nan)).unstack()
    meses_ano = [c for c in media.columns if str(c).startswith(str(ano_ref))]
    codigos = sorted(set(STEP_KPI.values()) | {"M09", "M10"})
    tabela = pd.DataFrame(index=codigos, columns=meses, dtype=float)
    for cod in codigos:
        nome = KPI[cod]
        serie = media.loc[nome, meses_ano].astype(float) if nome in media.index else pd.Series(dtype=float)
        serie = serie[serie > 0]
        base = serie.copy()
        if sem_tendencia and len(serie) >= 3:
            x = np.array([int(str(c)[5:7]) for c in serie.index], dtype=float)
            y = serie.to_numpy()
            # linha robusta: inclinação = mediana das inclinações entre pares de meses (um mês fora da curva, como
            # janeiro, não entorta a tendência); intercepto = mediana de y − inclinação × x
            b = np.median([(y[k] - y[i]) / (x[k] - x[i]) for i in range(len(x)) for k in range(i + 1, len(x))])
            linha = np.median(y - b * x) + b * x
            if (linha > 0).all():
                base = pd.Series(serie.to_numpy() / linha, index=serie.index)
        for mes in meses:
            m_ref = f"{ano_ref}{mes[4:]}"
            if m_ref in base.index and mes_ref in base.index:
                f = base[m_ref] / base[mes_ref]
                tabela.at[cod, mes] = float(np.clip(f, *limites)) if pd.notna(f) and f > 0 else 1.0
            else:
                tabela.at[cod, mes] = 1.0
    return tabela


def aplicar_sazonalidade(caminhos, fatores):
    """Horas de cada step × fator da etapa no mês; BWT total refeito (mesmas colunas do cálculo do BWT)."""
    from .calculo.bwt import COLUNAS_OPERACIONAL, COLUNAS_TOTAL_XD
    c = caminhos.copy()
    mes = c["period_start"].astype(str).str[:10]
    tem_fmh = c["FMH"].fillna("").astype(str).str.strip() != ""
    for col, cod in {**STEP_KPI, "bwt_pickup_to_received": None}.items():
        if col not in c.columns:
            continue
        if cod is None:   # pickup → SOC (M09) ou → FMH (M10)
            f = np.where(tem_fmh, mes.map(fatores.loc["M10"]), mes.map(fatores.loc["M09"]))
        else:
            f = mes.map(fatores.loc[cod]).to_numpy()
        c[col] = pd.to_numeric(c[col], errors="coerce").fillna(0.0) * np.nan_to_num(f.astype(float), nan=1.0)
    horas = c[COLUNAS_OPERACIONAL].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    c["bwt_total_hours"] = horas.sum(axis=1)
    c["bwt_total_hours_XD"] = c[COLUNAS_TOTAL_XD].apply(pd.to_numeric, errors="coerce").fillna(0.0).sum(axis=1)
    return c


def fixar_mes(df, mes_ref, ano, meses):
    """Inputs mensais: o mês de referência (ex.: 2026-11-01) vale para todos os meses do cenário."""
    if df is None or df.empty:
        return df
    novo = df.copy()
    for m in meses:
        para = f"{ano}-{m:02d}-01"
        if mes_ref in df.columns:
            novo[para] = df[mes_ref]
    if "period_start" in df.columns:
        base = df[df["period_start"].astype(str).str[:7] == mes_ref[:7]]
        extra = [base.assign(period_start=f"{ano}-{m:02d}-01") for m in meses]
        novo = pd.concat([novo, *extra], ignore_index=True)
    return novo
