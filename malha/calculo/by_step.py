"""
Meta no formato da By Step: mês × canal × rota macro × KPI → bwt_n (horas × pedidos) e bwt_d (pedidos).
Mesmo formato da base do realizado (dev_brbi_opslgc.joao_bwt_by_step_mece), para comparar meta × realizado.

Como cada tempo da meta vira um KPI (onde começa e termina cada KPI vem do cálculo diário da By Step):
  - viagem que chega num SOC termina no "received" (inclui fila), igual ao TTFinal da meta;
  - viagem que chega no HUB/XPT termina no "arrive"; o HUB chegou→recebido é o M41 (= metas 4.9 + 5.0);
  - SOC3 e SOC4 da meta caem no M30/M31 (a By Step junta "SOC3 em diante");
  - estação aeroporto no lugar de um SOC vira M36 (recebido→saída do aeroporto).
Média de um KPI = bwt_n ÷ bwt_d, contando só quem passou pela etapa (tempo > 0), como no realizado.
"""
import re
import unicodedata

import numpy as np
import pandas as pd

SOCS = ["SOC1", "SOC2", "SOC3", "SOC4"]
CANAIS = {"spx_flag": "SPX D2D", "fbs_flag": "SPX Fulfillment"}

KPI = {
    "M01": "M01 APT (Paid to Pickup or Dropoff)", "M07": "M07 FM: Dropoff to Pickup",
    "M09": "M09 FM: Pickup to SOC", "M10": "M10 FM: Pickup to FMH", "M11": "M11 FM: Pickup to LMH",
    "M05+M06": "M05+M06 FBS: Paid to Departure",
    "M13": "M13 LH FBS-SOC", "M15": "M15 LH FBS-LMH", "M17": "M17 LH FBS-Airport",
    "M18": "M18 FMH: Received to Packed", "M19": "M19 FMH: Packed to Departure",
    "M20": "M20 LH FMH-SOC", "M21": "M21 LH FMH-LMH", "M99a": "M99 LH FMH-Airport",
    "M24": "M24 SOC1: Received to Packed", "M25": "M25 SOC1: Packed to Departure",
    "M26": "M26 LH1 (SOC1-SOC2)",
    "M27": "M27 SOC2: Received to Packed", "M28": "M28 SOC2: Packed to Departure",
    "M29": "M29 LH2 (SOC2+-SOC)",
    "M30": "M30 SOC3: Received to Packed", "M31": "M31 SOC3: Packed to Departure",
    "M32": "M32 LH SOC-LMH", "M33": "M33 LH SOC-XPT", "M35": "M35 LH SOC-Airport",
    "M36": "M36 Airport: Received to Departure", "M37": "M37 Airport: Connection (Airport-Airport)",
    "M38": "M38 LH Airport-SOC", "M39": "M39 LH Airport-LMH", "M40": "M40 LH Airport-XPT",
    "M41": "M41 LMH: LH Transported to Received", "M42": "M42 LMH: Received to Departure",
    "M43": "M43 LH LMH-XPT", "M48": "M48 XPT: LH Arrived to Received", "M49": "M49 XPT: Received to Departure",
    "M62": "M62 LMH Delivering to 1st", "M63": "M63 XPT Delivering to 1st",
}
TOTAL = "FLOW BWT TOT"

# Todas as linhas da By Step (base joao_bwt_by_step_mece), para a aba "By Step por canal" bater linha a linha com ela.
ETAPAS_BY_STEP = [
    "M02 Seller: Paid to Label", "M03 Seller: Label to Dropoff", "M04 Seller: Label to Pickup",
    "M05 FBS: Paid to Received", "M06 FBS: Received to Departure", "M07 FM: Dropoff to Pickup",
    "M08 FM: Dropoff Point to Dropoff Point", "M09 FM: Pickup to SOC", "M10 FM: Pickup to FMH",
    "M11 FM: Pickup to LMH", "M12 FM: Pickup to XPT", "M13 LH FBS-SOC", "M14 LH FBS-FMH", "M15 LH FBS-LMH",
    "M16 LH FBS-XPT", "M17 LH FBS-Airport", "M18 FMH: Received to Packed", "M19 FMH: Packed to Departure",
    "M20 LH FMH-SOC", "M21 LH FMH-LMH", "M22 LH FMH-XPT", "M23 LH FMH-FMH", "M24 SOC1: Received to Packed",
    "M25 SOC1: Packed to Departure", "M26 LH1 (SOC1-SOC2)", "M27 SOC2: Received to Packed",
    "M28 SOC2: Packed to Departure", "M29 LH2 (SOC2+-SOC)", "M30 SOC3: Received to Packed",
    "M31 SOC3: Packed to Departure", "M32 LH SOC-LMH", "M33 LH SOC-XPT", "M34 LH SOC-FMH", "M35 LH SOC-Airport",
    "M36 Airport: Received to Departure", "M37 Airport: Connection (Airport-Airport)", "M38 LH Airport-SOC",
    "M39 LH Airport-LMH", "M40 LH Airport-XPT", "M41 LMH: LH Transported to Received",
    "M42 LMH: Received to Departure", "M43 LH LMH-XPT", "M44 LH LMH-SOC", "M45 LH LMH-FMH", "M46 LH LMH-LMH",
    "M47 Mobile HUB: Feeder Transferring to Transferred", "M48 XPT: LH Arrived to Received",
    "M49 XPT: Received to Departure", "M50 LH XPT-SOC", "M51 LH XPT-LMH", "M52 LH XPT-FMH", "M53 LH XPT-XPT",
    "M54 LMH to Pickup Point", "M56 SOC to Pickup Point", "M57 FMH to Pickup Point", "M58 Pickup Point to LMH",
    "M59 Pickup Point to SOC", "M60 Pickup Point to FMH", "M62 LMH Delivering to 1st", "M63 XPT Delivering to 1st",
    "M64 SOC Delivering to 1st", "M65 FBS Delivering to 1st", "M66 FMH Delivering to 1st",
    "M67 Mobile HUB: Feeder Delivering to 1st", "M69 Dropoff Point Delivering to 1st",
    "M72 Pickup Point: Received to Departure (return)", "M99 Airport Delivering to 1st", "M99 LH LMH-Airport",
    "Z Broken path orders", "Z Pedidos sem nenhum bipe",
]

# Por que uma etapa da By Step fica sem meta (código → explicação simples). Só aparece quando a etapa está vazia.
_SEM_META = [
    (["M02", "M03", "M04"], "A Rodagem tem uma meta só para M02 + M03 + M04: ver a linha M01 APT."),
    (["M05", "M06"], "A Rodagem tem uma meta só para M05 + M06: ver a linha M05+M06."),
    (["M34", "M44", "M45", "M50", "M51", "M52"],
     "Sem meta: é um trecho de volta (ex.: HUB → SOC). Nenhum caminho da demanda anda para trás."),
    (["M08", "M23", "M46", "M53"],
     "Sem meta: transferência entre duas estações do mesmo tipo. Nenhum caminho da demanda tem isso."),
    (["M11", "M12", "M14", "M16", "M22"], "Sem meta: nenhum caminho da demanda tem este trecho direto."),
    (["M17", "M35", "M36", "M37", "M38", "M39", "M40", "M99"],
     "Sem meta: nenhum caminho da demanda passa por aeroporto."),
    (["M54", "M56", "M57", "M58", "M59", "M60", "M72"], "Sem meta: a Rodagem não calcula Pickup Point."),
    (["M47", "M67"], "Sem meta: a Rodagem não calcula Mobile HUB."),
    (["M64", "M65", "M66", "M69"], "Sem meta: na Rodagem a entrega sempre sai do HUB ou do XPT."),
    (["Z"], "Linha de controle da By Step, não é etapa."),
]
_JUNTA = {KPI["M01"]: "Junta M02 + M03 + M04 da By Step (a aba [T] 1.0 tem um número só).",
          KPI["M05+M06"]: "Junta M05 + M06 da By Step (a aba [T] 3.1 tem um número só).",
          KPI["M07"]: ("A Rodagem usa o LT*Share da [T] 2.0 (tempo diluído em todos os pedidos SPX); aqui ele "
                       "fica aberto em Target LT × Target Share da própria aba: tempo e % dos pedidos que passam "
                       "por dropoff (coluna pct_dropoff da aba raw_meta_by_step), como no real. O BWT da etapa "
                       "não muda.")}


def observacao(kpi, tem_meta):
    """Texto da coluna 'Observação' das abas By Step."""
    if kpi in _JUNTA:
        return _JUNTA[kpi]
    if tem_meta or kpi == TOTAL:
        return ""
    codigo = kpi.split(" ")[0]
    return next((nota for codigos, nota in _SEM_META if codigo in codigos), "Sem meta: a Rodagem não calcula esta etapa.")


def ordem_by_step(kpi):
    """Ordem das linhas: pelo código (M01, M02…); a meta que junta etapas vem antes delas; total no fim."""
    return (kpi == TOTAL, kpi[:3], "+" not in kpi, kpi)

# ---------- rota macro (mesma regra da query da By Step, aplicada às cidades das estações) ----------
_SPM = {"aruja", "barueri", "caieiras", "cajamar", "carapicuiba", "cotia", "diadema", "embu das artes",
        "ferraz de vasconcelos", "poa", "francisco morato", "franco da rocha", "guarulhos", "itapevi",
        "itaquaquecetuba", "jandira", "mairipora", "maua", "mogi das cruzes", "osasco", "santana de parnaiba",
        "santo andre", "sao bernardo do campo", "sao caetano do sul", "sao paulo", "suzano central", "suzano",
        "taboao da serra"}
_GRUPOS = {
    ("sao paulo", "SP Metro"): _SPM,
    ("sao paulo", "SP Interior"): {"campinas", "ribeirao preto", "limeira", "bauru", "sumare", "sococaba", "sorocaba",
                                   "braganca paulista", "marilia", "presidente prudente", "varzea paulista",
                                   "sao jose do rio preto", "aracatuba", "piracicaba", "araraquara", "sao carlos",
                                   "franca", "jau", "mogi mirim", "itapeva", "leme", "votuporanga", "botucatu",
                                   "jundiai", "tatui", "itapetininga", "assis", "barretos"},
    ("rio de janeiro", "RJ Metro"): {"bangu", "barra", "campo grande", "duque de caxias", "ilha", "niteroi",
                                     "rio de janeiro", "santa cruz"},
    ("minas gerais", "MG Metro"): {"barreiro", "belo horizonte", "betim", "brumadinho", "caete", "centro sul",
                                   "contagem", "ibirite", "igarape", "juatuba", "lagoa santa", "mateus leme",
                                   "nova lima", "pampulha", "pedro leopoldo", "ribeirao das neves", "sabara",
                                   "santa luzia", "sarzedo", "venda nova", "vespasiano"},
}
_CAPITAIS = {("sao paulo", "sao paulo"): "SP Capital", ("rio de janeiro", "rio de janeiro"): "RJ Capital",
             ("minas gerais", "belo horizonte"): "MG Capital"}
_UF = {"acre": "AC", "alagoas": "AL", "amapa": "AP", "amazonas": "AM", "bahia": "BA", "ceara": "CE",
       "distrito federal": "DF", "espirito santo": "ES", "goias": "GO", "maranhao": "MA", "mato grosso": "MT",
       "mato grosso do sul": "MS", "minas gerais": "MG", "para": "PA", "paraiba": "PB", "parana": "PR",
       "pernambuco": "PE", "piaui": "PI", "rio de janeiro": "RJ", "rio grande do norte": "RN",
       "rio grande do sul": "RS", "rondonia": "RO", "roraima": "RR", "santa catarina": "SC", "sao paulo": "SP",
       "sergipe": "SE", "tocantins": "TO"}
_REGIAO = {**dict.fromkeys(["espirito santo", "minas gerais", "rio de janeiro", "sao paulo"], "Sudeste"),
           **dict.fromkeys(["alagoas", "bahia", "ceara", "maranhao", "paraiba", "pernambuco", "piaui",
                            "rio grande do norte", "sergipe"], "Nordeste"),
           **dict.fromkeys(["acre", "amapa", "amazonas", "para", "rondonia", "roraima", "tocantins"], "Norte"),
           **dict.fromkeys(["distrito federal", "goias", "mato grosso", "mato grosso do sul"], "Centro-oeste"),
           **dict.fromkeys(["parana", "rio grande do sul", "santa catarina"], "Sul")}
_OD = {"SP>SP", "SP>MG", "SP>RJ", "MG>MG", "MG>SP", "RJ>MG", "RJ>RJ", "RJ>SP", "SP>AM", "SP>BA", "SP>CE",
       "SP>PR", "SP>RS"}
_UF_OD = {"AM", "BA", "CE", "MG", "PR", "RJ", "RS", "SP"}
_METRO_CRUZADO = {"RJ Metro>SP Metro", "RJ Metro>MG Metro", "MG Metro>SP Metro"}
_CAPITAL_PAR = {"SP Capital>SP Capital", "RJ Capital>RJ Capital", "MG Capital>MG Capital",
                "MG Capital>SP Capital", "RJ Capital>MG Capital", "RJ Capital>SP Capital"}


def _norm(texto):
    if texto is None or (isinstance(texto, float) and np.isnan(texto)):
        return ""
    texto = unicodedata.normalize("NFKD", str(texto).strip().lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _grupo(estado, cidade):
    return next((g for (e, g), cidades in _GRUPOS.items() if e == estado and cidade in cidades), "")


def rotas_macro(estado_o, cidade_o, estado_d, cidade_d):
    """Lista de rotas macro de um par origem → destino (mesma regra da By Step)."""
    rotas = ["BR - BR"]
    if estado_o == estado_d == "sao paulo" and cidade_o in _SPM and cidade_d in _SPM:
        rotas.append("SPM - SPM")
    uf_o, uf_d = _UF.get(estado_o, ""), _UF.get(estado_d, "")
    if uf_o in _UF_OD and uf_d in _UF_OD and f"{uf_o}>{uf_d}" in _OD:
        rotas.append(f"{uf_o} > {uf_d}")
    g_o, g_d = _grupo(estado_o, cidade_o), _grupo(estado_d, cidade_d)
    cap_o, cap_d = _CAPITAIS.get((estado_o, cidade_o), ""), _CAPITAIS.get((estado_d, cidade_d), "")
    if estado_d in _REGIAO:
        rotas.append(f"BR>{_REGIAO[estado_d]}")
    if uf_d:
        rotas.append(f"BR>{uf_d} State")
    if g_d:
        rotas.append(f"BR>{g_d}")
    if not g_d or g_d == "SP Interior":
        rotas.append("BR>Not Metro")
    if g_o and g_o == g_d and g_d.endswith("Metro"):
        rotas.append(f"{g_o}>{g_d}")
    if f"{g_o}>{g_d}" in _METRO_CRUZADO:
        rotas.append(f"{g_o}>{g_d}")
    if cap_d:
        rotas.append(f"BR>{cap_d}")
    if f"{cap_o}>{cap_d}" in _CAPITAL_PAR:
        rotas.append(f"{cap_o}>{cap_d}")
    return rotas


def _geo_estacoes(spx_info):
    """Código da estação → (estado, cidade) normalizados (da aba SPX_info)."""
    df = spx_info.drop_duplicates("station_code")
    vazio = pd.Series("", index=df.index)
    estado, cidade = df.get("state_name", vazio), df.get("city_name", vazio)
    return {c: (_norm(e), _norm(m)) for c, e, m in zip(df["station_code"], estado, cidade)}


# ---------- tempo da meta → KPI ----------
def _tipo(s):
    return np.where(s.str.startswith("Airport"), "Airport", np.where(s == "", "", "SOC"))


def caminho_etapa(caminhos, com_caminho=True):
    """
    Caminho × KPI: uma linha por passagem (ex.: cada viagem entre SOCs é uma passagem).
    Colunas: period_start, E2E Path, canal, kpi, passagem, horas, ADO.
    """
    c = caminhos.copy()
    c["canal"] = np.where(c["fbs_flag"] == 1, CANAIS["fbs_flag"], CANAIS["spx_flag"])
    tipos = {s: _tipo(c[s].fillna("")) for s in SOCS}
    # posição do SOC contando só SOCs (aeroporto não conta), limitada a 3 como na By Step
    ordem, conta = {}, np.zeros(len(c), dtype=int)
    for s in SOCS:
        conta = conta + (tipos[s] == "SOC")
        ordem[s] = np.minimum(conta, 3)
    tem_fmh = c["FMH"].fillna("") != ""
    ultimo = np.full(len(c), "", dtype=object)
    for s in SOCS:
        ultimo = np.where(tipos[s] != "", tipos[s], ultimo)

    n_linhas = len(c)
    horas_l, kpi_l = [], []

    def horas(*componentes):
        return sum(pd.to_numeric(c[x], errors="coerce").fillna(0.0).to_numpy() for x in componentes)

    def add(h, kpi):
        """Uma passagem por caminho: h = horas (array), kpi = nome (único ou array)."""
        horas_l.append(h)
        kpi_l.append(np.broadcast_to(np.asarray(kpi, dtype=object), (n_linhas,)))

    add(horas("bwt_apt_paid_to_dropoff"), KPI["M01"])
    add(horas("bwt_dropoff_to_pickup"), KPI["M07"])
    add(horas("bwt_pickup_to_received"),
        np.where(tem_fmh, KPI["M10"], np.where(c["SOC1"].fillna("") != "", KPI["M09"], KPI["M11"])))
    add(horas("bwt_fbs_processing"), KPI["M05+M06"])
    add(horas("bwt_fmh_received_to_packed"), KPI["M18"])
    add(horas("bwt_fmh_packed_to_transporting"), KPI["M19"])
    t1 = tipos["SOC1"]
    add(horas("bwt_lh_fmh_to_soc"), np.where(t1 == "Airport", KPI["M99a"], KPI["M20"]))
    add(horas("bwt_lh_fbs_to_soc"), np.where(t1 == "Airport", KPI["M17"], KPI["M13"]))
    add(horas("bwt_lh_fmh_to_lmh_arrived"), KPI["M21"])
    add(horas("bwt_lh_fbs_to_lmh_arrived"), KPI["M15"])

    for i, s in enumerate(SOCS, start=1):
        n = s.lower()
        aero = tipos[s] == "Airport"
        rec_h, emb_h = horas(f"bwt_{n}_received_to_packed"), horas(f"bwt_{n}_packed_to_transporting")
        # aeroporto: recebido→embalado + embalado→saída são uma passagem só (M36)
        add(np.where(aero, rec_h + emb_h, rec_h),
            np.select([aero, ordem[s] == 1, ordem[s] == 2], [KPI["M36"], KPI["M24"], KPI["M27"]], KPI["M30"]))
        add(np.where(aero, 0.0, emb_h), np.select([ordem[s] == 1, ordem[s] == 2], [KPI["M25"], KPI["M28"]], KPI["M31"]))
        if i < 4:
            prox = SOCS[i]
            a, b = tipos[s], tipos[prox]
            lh = np.select([(a == "SOC") & (b == "SOC") & (ordem[s] == 1), (a == "SOC") & (b == "SOC"),
                            (a == "SOC") & (b == "Airport"), (a == "Airport") & (b == "SOC")],
                           [KPI["M26"], KPI["M29"], KPI["M35"], KPI["M38"]], KPI["M37"])
            add(horas(f"bwt_lh_{n}_to_{prox.lower()}"), lh)
    add(horas("bwt_lh_soc_to_lmh"), np.where(ultimo == "Airport", KPI["M39"], KPI["M32"]))
    add(horas("bwt_lh_soc_to_xpt_arrived"), np.where(ultimo == "Airport", KPI["M40"], KPI["M33"]))
    add(horas("bwt_lh_arrived_to_transported", "bwt_lh_transported_to_lmh_received"), KPI["M41"])
    add(horas("bwt_lmh_received_to_LH_xpt_or_delivering"), KPI["M42"])
    add(horas("bwt_lmh_transporting_to_xpt_arrived"), KPI["M43"])
    add(horas("bwt_lh_xpt_arrived_to_xpt_received"), KPI["M48"])
    add(horas("bwt_lh_lmh_transported_to_xpt_to_delivering"), KPI["M49"])
    add(horas("bwt_hub_delivering_to_1st_attempt"), KPI["M62"])
    add(horas("bwt_xpt_delivering_to_1st_attempt"), KPI["M63"])

    todas_h = np.concatenate(horas_l)
    passou = todas_h > 0                         # só conta quem passou pela etapa
    linha = np.tile(np.arange(n_linhas), len(horas_l))[passou]
    longa = pd.DataFrame({"linha": linha,
                          "period_start": pd.Categorical(c["period_start"].to_numpy()[linha]),
                          "canal": pd.Categorical(c["canal"].to_numpy()[linha]),
                          "kpi": pd.Categorical(np.concatenate(kpi_l)[passou]),
                          "horas": todas_h[passou],
                          "ADO": c["ADO"].to_numpy()[linha]})
    if com_caminho:   # texto do caminho em milhões de linhas é caro; só quando for pedido
        longa.insert(2, "E2E Path", pd.Categorical(c["E2E Path"].to_numpy())[linha])
    return longa


def meta_by_step(caminhos, spx_info):
    """Mês × canal × rota macro × KPI, no formato da base da By Step (bwt_n = horas × pedidos, bwt_d = pedidos)."""
    geo = _geo_estacoes(spx_info)
    c = caminhos.copy()
    c["canal"] = np.where(c["fbs_flag"] == 1, CANAIS["fbs_flag"], CANAIS["spx_flag"])
    o = c["ORIGIN"].fillna("").str.replace("(XD)", "", regex=False).map(lambda x: geo.get(x, ("", "")))
    d = c["DESTINATION"].fillna("").str.replace("(XD)", "", regex=False).map(lambda x: geo.get(x, ("", "")))
    pares = pd.Series(list(zip(o, d)), index=c.index)
    # cada par origem→destino vira um "grupo de rotas macro" (número), para agrupar rápido
    grupo, pares_unicos = pd.factorize(pares)
    rotas_do_grupo = pd.Series([tuple(rotas_macro(p[0][0], p[0][1], p[1][0], p[1][1])) for p in pares_unicos])
    c["grupo"] = grupo
    sem_geo = (o.map(lambda x: x == ("", "")) | d.map(lambda x: x == ("", ""))).sum()
    if sem_geo:
        print(f"By Step: {sem_geo} caminho(s) com estação de origem/destino fora da SPX_info (só entram em BR - BR)")

    c = c.reset_index(drop=True)
    longa = caminho_etapa(c, com_caminho=False)
    longa["bwt_n"] = longa["horas"] * longa["ADO"]
    longa["grupo"] = c["grupo"].to_numpy()[longa["linha"].to_numpy()]
    por_kpi = longa.groupby(["period_start", "canal", "grupo", "kpi"], as_index=False, observed=True) \
                   .agg(bwt_n=("bwt_n", "sum"), bwt_d=("ADO", "sum"))
    for col in ["period_start", "canal", "kpi"]:
        por_kpi[col] = por_kpi[col].astype(str)
    total = c.assign(bwt_n=c["bwt_total_hours"] * c["ADO"], kpi=TOTAL) \
             .groupby(["period_start", "canal", "grupo", "kpi"], as_index=False).agg(bwt_n=("bwt_n", "sum"),
                                                                                     bwt_d=("ADO", "sum"))
    tudo = pd.concat([por_kpi, total], ignore_index=True)
    # cada grupo entra em todas as suas rotas macro (BR - BR, SP > RJ, BR>RJ State...)
    mapa = rotas_do_grupo.explode().rename("main_route").rename_axis("grupo").reset_index()
    mapa["main_route"] = mapa["main_route"].astype("category")
    for col in ["period_start", "canal", "kpi"]:
        tudo[col] = tudo[col].astype("category")
    tudo = tudo.merge(mapa, on="grupo")
    saida = tudo.groupby(["period_start", "canal", "main_route", "kpi"], as_index=False,
                         observed=True)[["bwt_n", "bwt_d"]].sum()
    for col in ["period_start", "canal", "main_route", "kpi"]:
        saida[col] = saida[col].astype(str)
    saida = saida.rename(columns={"period_start": "attempt_month", "canal": "spx_channel"})
    saida["media_h"] = saida["bwt_n"] / saida["bwt_d"]
    return saida.sort_values(["attempt_month", "spx_channel", "main_route", "kpi"]).reset_index(drop=True)


def dados_bwt_por_etapa(meta, rota="BR - BR", canais=tuple(CANAIS.values())):
    """
    Inputs das abas "By Step BR/SPM", por etapa da By Step × mês, no recorte SPX D2D + FF D2D (CB já fica fora):
      pedidos/dia que passam pela etapa (bwt_d)  e  horas × pedidos/dia (bwt_n).
    Totais do recorte = linha FLOW BWT TOT (direto dos caminhos, sem somar etapas).
    Avg time step = horas ÷ pedidos da etapa; % Share = pedidos da etapa ÷ pedidos do recorte;
    BWT = horas ÷ pedidos do recorte (a soma das etapas dá o BWT total). Essas três contas são fórmulas no Excel.
    """
    m = meta[(meta["main_route"] == rota) & meta["spx_channel"].isin(canais)]
    g = m.assign(bwt_n=pd.to_numeric(m["bwt_n"], errors="coerce"), bwt_d=pd.to_numeric(m["bwt_d"], errors="coerce"))          .groupby(["kpi", "attempt_month"])[["bwt_n", "bwt_d"]].sum()
    pedidos, horas = g["bwt_d"].unstack(), g["bwt_n"].unstack()
    meses = sorted(pedidos.columns)
    vazio = pd.Series(0.0, index=meses)
    total_p = pedidos.loc[TOTAL] if TOTAL in pedidos.index else vazio
    total_h = horas.loc[TOTAL] if TOTAL in horas.index else vazio
    return {"meses": meses, "pedidos": pedidos.drop(index=TOTAL, errors="ignore").reindex(columns=meses),
            "horas": horas.drop(index=TOTAL, errors="ignore").reindex(columns=meses),
            "total_pedidos": total_p.reindex(meses), "total_horas": total_h.reindex(meses)}


# Leg e Type de cada etapa (como na tabela da rodagem antiga), por faixa de código: (até o código, Leg, Type).
_LEG_TIPO = [(4, "Seller", "processing"), (6, "FBS", "processing"), (7, "FM", "processing"),
             (12, "FM", "traveling"), (17, "LH FBS", "traveling"), (19, "FMH", "processing"),
             (23, "LH FMH", "traveling"), (25, "1st SOC", "processing"), (26, "LH SOC1>SOC2", "traveling"),
             (28, "2nd SOC", "processing"), (29, "LH SOC2+>SOC", "traveling"), (31, "3rd SOC+", "processing"),
             (35, "LH SOC", "traveling"), (36, "Airport", "processing"), (37, "Airport", "traveling"),
             (40, "LH Airport", "traveling"), (42, "LMH", "processing"), (46, "LH LMH", "traveling"),
             (47, "Mobile HUB", "traveling"), (49, "XPT", "processing"), (53, "LH XPT", "traveling"),
             (60, "Pickup Point", "traveling"), (69, "Fleet", "traveling"), (72, "Pickup Point", "processing")]
_LEG_TIPO_M99 = {"M99 LH FMH-Airport": ("LH FMH", "traveling"), "M99 LH LMH-Airport": ("LH LMH", "traveling"),
                 "M99 Airport Delivering to 1st": ("Fleet", "traveling")}


def leg_tipo(kpi):
    """(Leg, Type) da etapa; vazio para o total e as linhas de controle (Z ...)."""
    if kpi in _LEG_TIPO_M99:
        return _LEG_TIPO_M99[kpi]
    if not kpi.startswith("M") or not kpi[1:3].isdigit():
        return "", ""
    n = int(kpi[1:3])
    return next(((leg, tipo) for ate, leg, tipo in _LEG_TIPO if n <= ate), ("", ""))


# Checks de estação em pedidos/dia: quem entra numa etapa tem de sair dela (como as linhas Check da By Step).
# (etapa de referência para o grupo, regra, etapas do lado esquerdo, do lado direito; None = pedidos/dia do recorte)
CHECAGENS_ESTACAO = [
    ("M01", "APT + FBS = 100% dos pedidos", ["M01", "M05+M06"], None),
    ("M05+M06", "FBS = LH saindo do FBS (para SOC ou LMH)", ["M05+M06"], ["M13", "M15", "M17"]),
    ("M09", "Pickup→SOC + Pickup→FMH + Pickup→LMH = APT (todo pedido SPX é coletado)", ["M09", "M10", "M11"],
     ["M01"]),
    ("M18", "FMH recebido = Pickup→FMH", ["M18"], ["M10"]),
    ("M19", "FMH saída = FMH recebido", ["M19"], ["M18"]),
    ("M20", "LH saindo do FMH = FMH saída", ["M20", "M21", "M99a"], ["M19"]),
    ("M25", "SOC1 saída = chegada no SOC1 (Pickup→SOC + LH FMH-SOC + LH FBS-SOC)", ["M25"], ["M09", "M20", "M13"]),
    ("M28", "SOC2 saída = LH1 (chegada no SOC2)", ["M28"], ["M26"]),
    ("M31", "SOC3+ saída = LH2 (chegada no SOC3+)", ["M31"], ["M29"]),
    ("M32", "Saída dos SOCs = LH entre SOCs + LH SOC-LMH + LH SOC-XPT", ["M25", "M28", "M31"],
     ["M26", "M29", "M32", "M33"]),
    ("M41", "LMH recebido = LH chegando no LMH (do SOC, FMH, FBS ou direto do Pickup)", ["M41"],
     ["M11", "M15", "M21", "M32", "M39"]),
    ("M42", "LMH saída = LMH recebido", ["M42"], ["M41"]),
    ("M43", "LMH saída = LH LMH-XPT + entrega do LMH", ["M42"], ["M43", "M62"]),
    ("M48", "XPT recebido = LH chegando no XPT", ["M48"], ["M33", "M43", "M40"]),
    ("M49", "XPT saída = XPT recebido", ["M49"], ["M48"]),
    ("M63", "Entrega do XPT = XPT saída", ["M63"], ["M49"]),
    ("M62", "Entrega do LMH + entrega do XPT = 100% dos pedidos", ["M62", "M63"], None),
]
CHECAGENS_SOC_XD = [   # só com a premissa [bwt] xd_com_recebido_embalado: o transbordo também é processado
    ("M24", "SOC1 recebido→embalado = SOC1 saída (o transbordo também é processado)", ["M24"], ["M25"]),
    ("M27", "SOC2 recebido→embalado = SOC2 saída (o transbordo também é processado)", ["M27"], ["M28"]),
    ("M30", "SOC3+ recebido→embalado = SOC3+ saída (o transbordo também é processado)", ["M30"], ["M31"]),
]
SEM_CHECAGEM_SOC_XD = ("SOC recebido→embalado (M24, M27, M30): o transbordo (XD) tem o tempo do próprio SOC "
                       "(premissa [bwt] xd_com_recebido_embalado), então quem entra no SOC = quem sai.")
SEM_CHECAGEM_SOC = ("SOC recebido→embalado (M24, M27, M30): sem check de entrada/saída, porque o transbordo (XD) "
                    "passa sem ser processado e fica de fora dessas linhas.")
TOLERANCIA_CHECK = 1e-6   # relativa: |a − b| ≤ tolerância × MAX(1, |a|, |b|)


def confere(a, b, tol=TOLERANCIA_CHECK):
    """Mesma conta das células de check do Excel."""
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


# ---------- M07 Dropoff → Pickup: aberta em Target LT × Target Share da aba [T] 2.0 ----------
FONTE_PREMISSA_DROPOFF = "premissa [by_step] pct_dropoff_padrao (aba [T] 2.0 sem Target Share)"
_MES_COL = re.compile(r"^\d{4}-\d{2}-01$")


def _pct(v):
    """'48%' → 0.48; '0,48' ou 0.48 → 0.48; vazio, zero ou fora de 0–100% → NaN."""
    t = str(v).strip().replace(",", ".")
    try:
        x = float(t[:-1]) / 100 if t.endswith("%") else float(t)
    except ValueError:
        return np.nan
    return x if 0 < x <= 1 else np.nan


def _horas(v):
    """Tempo em horas da aba; vazio, zero ou texto → NaN (não existe tempo zero)."""
    try:
        x = float(str(v).strip().replace(",", "."))
    except ValueError:
        return np.nan
    return x if x > 0 else np.nan


def linha_da_aba_2_0(meta_2_0, chave, mes, converter):
    """Valor de uma linha da aba [T] 2.0 (posição em [by_step]) no mês; sem valor: o último mês antes com valor."""
    from ..configuracao import premissas
    linha = int(premissas().get("by_step", {}).get(chave)) - 1
    meses = sorted(c for c in meta_2_0.columns if _MES_COL.match(str(c)) and str(c) <= mes)
    if len(meta_2_0) > linha:
        for m in reversed(meses):
            v = converter(meta_2_0[m].iloc[linha])
            if pd.notna(v):
                return v, m
    return np.nan, None


def dropoff_pelo_target_share(meta, meta_2_0):
    """
    A Rodagem usa a 1ª linha da aba [T] 2.0 (LT*Share): o tempo de Dropoff → Pickup diluído em todos os pedidos SPX.
    A By Step conta a etapa só nos pedidos que passam por dropoff (Big Seller + PUDO). A própria aba abre o LT*Share em
    Target LT × Target Share; na linha M07 do SPX D2D:
        pedidos (bwt_d) = pedidos SPX × Target Share       horas × pedidos (bwt_n) = iguais
    → o tempo médio vira o Target LT e o % de pedidos vira o Target Share; o BWT da etapa e o total não mudam.
    Mês sem Target Share: o último mês antes com valor; aba sem nenhum: premissa [by_step] pct_dropoff_padrao.
    Colunas novas: pct_dropoff e fonte_pct_dropoff (só nas linhas M07 do SPX D2D).
    """
    from ..configuracao import premissas
    m = meta.copy()
    m["pct_dropoff"], m["fonte_pct_dropoff"] = np.nan, ""
    alvo = (m["kpi"] == KPI["M07"]) & (m["spx_channel"] == CANAIS["spx_flag"])
    if not alvo.any():
        return m
    padrao = float(premissas().get("by_step", {}).get("pct_dropoff_padrao", 0.45))
    escolha = {}
    for mes in m.loc[alvo, "attempt_month"].unique():
        v, de = linha_da_aba_2_0(meta_2_0, "linha_target_share", str(mes)[:10], _pct)
        escolha[mes] = (v, f"[T] 2.0 Target Share {de[:7]}") if de else (padrao, FONTE_PREMISSA_DROPOFF)
    m.loc[alvo, "pct_dropoff"] = m.loc[alvo, "attempt_month"].map(lambda x: escolha[x][0])
    m.loc[alvo, "fonte_pct_dropoff"] = m.loc[alvo, "attempt_month"].map(lambda x: escolha[x][1])
    m.loc[alvo, "bwt_d"] = pd.to_numeric(m.loc[alvo, "bwt_d"]) * m.loc[alvo, "pct_dropoff"]
    if "media_h" in m.columns:
        m.loc[alvo, "media_h"] = pd.to_numeric(m.loc[alvo, "bwt_n"]) / m.loc[alvo, "bwt_d"]
    return m


def checagens_estacao():
    """Checks de estação das abas By Step (com os de SOC quando o transbordo é processado)."""
    from ..configuracao import xd_com_recebido_embalado
    return CHECAGENS_ESTACAO + (CHECAGENS_SOC_XD if xd_com_recebido_embalado() else [])


def nota_sem_checagem_soc():
    from ..configuracao import xd_com_recebido_embalado
    return SEM_CHECAGEM_SOC_XD if xd_com_recebido_embalado() else SEM_CHECAGEM_SOC
