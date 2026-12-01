"""
Abas do modo real × BWT Targets ([targets] fonte_tempos = "real_x_targets"), no padrão das planilhas do time:
  Rodagem x BWT Targets · Tempo por estação · Fatores da Targets · Curva SOC novo · Curva SOC novo - base
Tudo que dá para conferir no Excel é fórmula:
  fator = Targets no mês ÷ Targets no mês-base; ajuste do caminho = fator da rota ÷ fator Brasil;
  tempo da estação no mês = ponto de partida × fator Brasil do mês (× curva de idade no SOC novo);
  razão do SOC novo = tempo dele ÷ média dos SOCs antigos; fator da curva = média das razões arredondada.
"""
import numpy as np
import pandas as pd

from .calculo.initiatives import _rotulo
from .calculo.tempo_real import IDADE_MADURO, ORIGENS_CURVA_DE_IDADE, TIPO_BRASIL, nome_referencia
from .configuracao import fontes, premissas
from .excel_padrao import ABA, COR, L_DADOS, VALOR_PREMISSA, Coluna, Tabela, cel
from .excel_tabelas import _divide, _menos, _num, fx, num, txt

USO_EST, USO_FBS = VALOR_PREMISSA["uso_estacoes"], VALOR_PREMISSA["uso_fbs"]


def _v(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else x


def _meses_entre(a, b):
    """Meses de a até b ('AAAA-MM-...')."""
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])


# ---------------- Fatores da Targets ----------------
def tabela_fatores(fat, fat_rota):
    br = fat.set_index("mes")
    linhas = []
    for r in fat.itertuples():
        for uso, s, f_br, apt in [(USO_EST, "operacao", r.fator_operacao, r.apt_h), (USO_FBS, "fbs", r.fator_fbs, None)]:
            linhas.append({"mes": r.mes, "uso": uso, "canal": TIPO_BRASIL, "rota": "BR>BR",
                           "serie": getattr(r, f"{s}_serie"), "mes_dias": getattr(r, f"{s}_mes_dias"),
                           "base_dias": getattr(r, f"{s}_base_dias"), "mes_base": r.mes_base, "fator_brasil": f_br,
                           "apt_h": apt, "obs": r.observacao})
    for r in fat_rota.itertuples():
        comum = {"mes": r.mes, "rota": r.rota, "serie": r.serie, "mes_dias": r.mes_dias, "base_dias": r.base_dias,
                 "mes_base": br.loc[r.mes, "mes_base"], "obs": ""}
        if r.canal == "SPX":
            linhas.append({**comum, "uso": "SPX paths: stations, queue and APT", "canal": "SPX",
                           "fator_brasil": br.loc[r.mes, "fator_operacao"], "apt_h": r.apt_h})
        else:
            linhas.append({**comum, "uso": "Full paths: stations and queue", "canal": "Full",
                           "fator_brasil": br.loc[r.mes, "fator_operacao"], "apt_h": None})
            linhas.append({**comum, "uso": "Full paths: FBS processing", "canal": "Full",
                           "fator_brasil": br.loc[r.mes, "fator_fbs"], "apt_h": None})
    d = _num(pd.DataFrame(linhas), ["mes_dias", "base_dias", "fator_brasil", "apt_h"])
    d["fator"] = d["mes_dias"] / d["base_dias"]
    d["ajuste"] = (d["fator"] / d["fator_brasil"]).fillna(1.0)
    ajuste = lambda r: 1.0 if r["fator"] is None else r["fator"] / r["fator_brasil"]
    return Tabela(ABA["fatores_targets"], d, [
        Coluna("Month", "mes", "input", data=True, check=None), txt("Factor use", "uso", 34),
        txt("Channel", "canal", 8), txt("Targets route", "rota", 12), txt("BWT Targets series", "serie", 40),
        num("Targets in the month (days)", "mes_dias", fmt="0.00", largura=12),
        num("Targets in the base month (days)", "base_dias", fmt="0.00", largura=12),
        Coluna("Base month (last month with actuals)", "mes_base", "input", data=True, check=None, largura=12),
        fx("Factor = month ÷ base month", "fator", '=IF(OR({mes_dias}="",{base_dias}=""),"",{mes_dias}/{base_dias})',
           _divide("mes_dias", "base_dias"), fmt="0.0000"),
        num("Brazil factor (station tabs)", "fator_brasil", fmt="0.0000", largura=13),
        fx("Path adjustment = factor ÷ Brazil factor", "ajuste", '=IF({fator}="",1,{fator}/{fator_brasil})', ajuste,
           fmt="0.0000", largura=14),
        num("Targets APT (h)", "apt_h", fmt="0.00"), txt("Note", "obs", 30),
    ], "BWT Targets factor of each month = Targets in the month ÷ Targets in the base month (last month with "
       f"actuals). The station tabs use the row '{USO_EST}' (and '{USO_FBS}' for the FBS); each path multiplies by "
       "the adjustment of its route (route factor ÷ Brazil factor). CDT of SPX D2D = BWT of SPX D2D − APT of SPX All. "
       "APT: Targets target × 24.",
       "Source: BWT Targets (Target tab; base month = Projection!C5), via the BWT Targets tab of Inputs Rodagem",
       congelar=4, o_que_confere="No errors/negatives; factor and adjustment without errors")


# ---------------- Curva SOC novo ----------------
def tabela_curva_base(det):
    d = _num(det.copy(), ["idade", "pacotes", "recebido_saida_h", "media_antigos_h", "razao"]).dropna(subset=["razao"])
    d = d.sort_values(["codigo", "mes"]).reset_index(drop=True)
    idade = lambda r: _meses_entre(r["primeiro_mes"], r["mes"]) + 1
    return Tabela(ABA["curva_base"], d, [
        txt("New SOC", "codigo", 12), Coluna("Month", "mes", "input", data=True, check=None),
        Coluna("1st month with volume", "primeiro_mes", "input", data=True, check=None, largura=12),
        fx("Age (month of life)", "idade",
           "=(YEAR({mes})-YEAR({primeiro_mes}))*12+MONTH({mes})-MONTH({primeiro_mes})+1", idade, fmt="0", largura=10),
        num("Parcels in the month", "pacotes", fmt="#,##0", largura=14),
        num("New SOC time: received → departure (h)", "recebido_saida_h", largura=14),
        num("Old-SOC average in the month (h)", "media_antigos_h", largura=14),
        fx("Ratio = new SOC ÷ old SOCs", "razao", '=IF(N({media_antigos_h})=0,"",{recebido_saida_h}/{media_antigos_h})',
           _divide("recebido_saida_h", "media_antigos_h"), fmt="0.000"),
    ], "One row per new SOC and month, up to the base month: how many times slower the new SOC was than the average "
       "of the old SOCs in the same month (parcel-weighted average). Old SOC = already had volume in the 1st month "
       "of the actuals data.",
       "Source: actual time by station (consultas/historico_3_tempo_real_por_estacao.sql)", COR["aba_input"],
       congelar=2, o_que_confere="No errors/negatives; age and ratio without errors")


def tabela_curva(curva, base):
    d = _num(curva.copy(), ["de", "ate", "socs", "razao", "fator_calculado", "fator_premissa", "fator_usado"])
    r_idade, r_razao, r_pac = base.rng("idade", True), base.rng("razao", True), base.rng("pacotes", True)
    filtro = f"({r_idade}>={{de}})*({r_idade}<={{ate}})"
    razao = lambda r: None if r["de"] >= IDADE_MADURO else (
        f'=IFERROR(SUMPRODUCT({filtro}*{r_razao}*{r_pac})/SUMPRODUCT({filtro}*{r_pac}),"")')
    arred = VALOR_PREMISSA["arred_curva"]
    minimo = VALOR_PREMISSA["min_socs_curva"]
    calc = lambda r: None if r["razao"] is None else round(round(r["razao"] / arred) * arred, 4)
    automatica = bool(premissas().get("soc_novo", {}).get("curva_automatica", True))
    usado = lambda r: (r["fator_calculado"] if automatica and (r["socs"] or 0) >= minimo
                       and r["fator_calculado"] is not None else r["fator_premissa"])
    return Tabela(ABA["curva"], d, [
        txt("Age group", "grupo", 18), num("From (month of life)", "de", fmt="0", largura=9),
        num("To (month of life)", "ate", fmt="0", largura=9), num("New SOCs in the group", "socs", fmt="0", largura=10),
        Coluna("Average ratio (new SOC ÷ old SOCs, parcel-weighted)", "razao", "formula", formula=razao, fmt="0.000",
               largura=16),
        fx("Calculated factor (rounded ratio)", "fator_calculado",
           '=IF({razao}="","",MROUND({razao},{P:arred_curva}))', calc, fmt="0.0", largura=14),
        num("Assumption factor (premissas.toml)", "fator_premissa", fmt="0.0", largura=14),
        fx("Factor used", "fator_usado",
           '=IF(AND(N({socs})>={P:min_socs_curva},{fator_calculado}<>""),{fator_calculado},{fator_premissa})', usado,
           fmt="0.0", largura=10),
        txt("Where the factor used comes from", "origem", 44),
    ], "New SOC curve, recalculated on every run from actual times: new SOC (or one about to open) = average actual "
       "of the old SOCs in the base month × its age factor in the month × Targets factor. A group with few SOCs keeps "
       "the assumption factor; from the 8th month on, the SOC uses its own actual time.",
       f"Source: {ABA['curva_base']} tab", congelar=1,
       o_que_confere="No errors/negatives; ratio, calculated factor and factor used without errors")


# ---------------- Tempo por estação ----------------
def _nome_aba(chave):
    if chave == "arrived_received":
        return "[T] 4.1 SOC Arrived to Received (queue)"
    return fontes()["planilhas"].get(chave, {}).get("aba", chave)


def tabela_tempo(t, fat, fatores, curva, tab_curva):
    meses = sorted(fat["mes"])
    mes_base = fat["mes_base"].iloc[0]
    f_op, f_fbs, apt = (dict(zip(fat["mes"], fat[c])) for c in ["fator_operacao", "fator_fbs", "apt_h"])
    por_idade = {}
    for r in curva.itertuples():
        for k in range(int(r.de), min(int(r.ate), 50) + 1):
            por_idade[k] = float(r.fator_usado)
    d = t.copy()
    d["substitui"] = d["aba"].map(_nome_aba)
    d["na_rede"] = np.where(d["na_rede"].astype(str).isin(["True", "1"]), "Yes", "No")
    d["fora_do_normal"] = np.where(d["fora_do_normal"].astype(str).isin(["True", "1"]), "Yes", "")
    colunas_mes = [c for c in d.columns if str(c).startswith("h_")]
    d = _num(d, ["pacotes_mes_base", "real_mes_base_h", "media_3m_h", "idade_mes_base", "ponto_de_partida_h"]
             + colunas_mes)
    r_fator, r_mes, r_uso, r_apt = (fatores.rng(c, True) for c in ["fator", "mes", "uso", "apt_h"])
    base_cel = cel(L_DADOS, fatores.col_de["mes_base"], ABA["fatores_targets"], fixa=True)

    def fator_sumifs(uso, h):
        return f"SUMIFS({r_fator},{r_mes},{h},{r_uso},{{P:{uso}}})"

    def modelo(campo):
        h = "{H:" + campo + "}"

        def f(r):
            if r["aba"] == "meta_1_0":
                return f"=SUMIFS({r_apt},{r_mes},{h},{r_uso},{{P:uso_estacoes}})"
            if r["aba"] == "meta_3_1":
                return '=IF({ponto_de_partida_h}="","",{ponto_de_partida_h}*' + fator_sumifs("uso_fbs", h) + ")"
            if r["origem"] in ORIGENS_CURVA_DE_IDADE:   # SOC novo ou que vai abrir: × curva de idade
                idade = ("1" if r["idade_mes_base"] is None else
                         f"{{idade_mes_base}}+(YEAR({h})-YEAR({base_cel}))*12+MONTH({h})-MONTH({base_cel})")
                curva_ = (f"LOOKUP(MAX(1,MIN({idade},{{P:idade_maduro}})),{tab_curva.rng('de', True)},"
                          f"{tab_curva.rng('fator_usado', True)})")
                return ('=IF({ponto_de_partida_h}="","",{ponto_de_partida_h}*' + curva_ + "*"
                        + fator_sumifs("uso_estacoes", h) + ")")
            return '=IF({ponto_de_partida_h}="","",{ponto_de_partida_h}*' + fator_sumifs("uso_estacoes", h) + ")"
        return f

    def esperado(mes):
        def py(r):
            p = r["ponto_de_partida_h"]
            if r["aba"] == "meta_1_0":
                return apt[mes]
            if p is None:
                return None
            if r["aba"] == "meta_3_1":
                return p * f_fbs[mes]
            if r["origem"] in ORIGENS_CURVA_DE_IDADE:
                idade = 1 if r["idade_mes_base"] is None else r["idade_mes_base"] + _meses_entre(mes_base, mes)
                idade = max(1, min(idade, IDADE_MADURO))
                return p * (1.0 if idade >= IDADE_MADURO else por_idade.get(idade, 1.0)) * f_op[mes]
            return p * f_op[mes]
        return py

    colunas = [
        txt("Leg", "etapa", 34), txt("Replaces the areas' tab", "substitui", 30), txt("Station", "estacao", 13),
        txt("Type", "tipo", 7), txt("Where the starting point comes from", "origem", 44),
        txt("In the network?", "na_rede", 7),
        num("Parcels in the base month", "pacotes_mes_base", fmt="#,##0", largura=13),
        num("Actual in the base month (h)", "real_mes_base_h", largura=11),
        num(nome_referencia().capitalize() + " (h)", "media_3m_h", largura=11),
        txt("Outlier?", "fora_do_normal", 8),
        num("SOC age in the base month (month of life)", "idade_mes_base", fmt="0", largura=10),
        num("Starting point (h)", "ponto_de_partida_h", largura=11),
    ]
    for c in colunas_mes:
        mes = f"{c[2:]}-01"
        colunas.append(Coluna(f"Time used {_rotulo(mes)} (h)", c, "formula", formula=modelo(c), py=esperado(mes),
                              fmt="#,##0.00", largura=11, titulo_data=mes))
    tab = Tabela(ABA["tempo_estacao"], d, colunas, "", "Source: actual time by station (historico_3), actual queue "
                 "(lh_real_por_rota), By Step actual and BWT Targets; factors in the " + ABA["fatores_targets"]
                 + " tab", congelar=3, o_que_confere="No errors/negatives; time of each month without errors")
    exc = sum(tab.excecoes.values())
    tab.descricao = ("One row per leg and station: where the base-month actual time comes from (starting point) and "
                     f"the time used in each month = starting point × Brazil factor of the month ({ABA['fatores_targets']} "
                     f"tab); new SOC × age factor ({ABA['curva']} tab). Each path also multiplies by the adjustment of "
                     "its route. Replaces the areas' target tabs and the Performance Management queue."
                     + (f" {exc} cell(s) hold a number (the formula does not reproduce the run)." if exc else ""))
    return tab


# ---------------- Rodagem x BWT Targets ----------------
def tabela_rodagem_x_targets(x):
    d = _num(x.copy(), ["pedidos_dia", "rodagem_h", "targets_h", "dif_h", "rodagem_var_h", "targets_var_h",
                        "targets_var_pct", "efeito_fator_h", "efeito_malha_volume_h"])
    if "direcao_ok" in d.columns:
        d["direcao_ok"] = d["direcao_ok"].map(lambda v: None if v is None or v != v else bool(v))
    else:
        d["direcao_ok"] = None
    for c in ["direcao", "motivo"]:
        d[c] = d[c].fillna("") if c in d.columns else ""
    ordem = ["mes", "canal", "rota", "pedidos_dia", "rodagem_h", "targets_h", "dif_h", "rodagem_var_h",
             "targets_var_h", "targets_var_pct", "efeito_fator_h", "efeito_malha_volume_h", "direcao", "direcao_ok",
             "motivo"]
    pos = {c: 1 + i for i, c in enumerate(ordem)}
    primeira = (d["canal"] != d["canal"].shift()) | (d["rota"] != d["rota"].shift())

    def anterior(campo, fmt):
        def f(r):
            i = r["_i"]
            if primeira.iloc[i]:
                return None
            ant = cel(L_DADOS + i - 1, pos[campo])
            return fmt.replace("{ANT}", ant)
        return f

    var_r = lambda r: None if r["rodagem_var_h"] is None else r["rodagem_var_h"]
    return Tabela(ABA["rodagem_x_targets"], d, [
        Coluna("Month", "mes", "input", data=True, check=None), txt("Targets channel", "canal", 22),
        txt("Targets route", "rota", 11), num("Orders/day", "pedidos_dia", fmt="#,##0", largura=12),
        num("Run (h)", "rodagem_h"), num("BWT Targets (h)", "targets_h"),
        fx("Run − Targets (h)", "dif_h", '=IF(OR({rodagem_h}="",{targets_h}=""),"",{rodagem_h}-{targets_h})',
           _menos("rodagem_h", "targets_h")),
        Coluna("Run: change in the month (h)", "rodagem_var_h", "formula", formula=anterior("rodagem_h",
               "={rodagem_h}-{ANT}"), py=var_r, fmt="+#,##0.00;-#,##0.00", largura=12),
        Coluna("Targets: change in the month (h)", "targets_var_h", "formula", formula=anterior("targets_h",
               '=IF(OR({targets_h}="",{ANT}=""),"",{targets_h}-{ANT})'), fmt="+#,##0.00;-#,##0.00", largura=12),
        Coluna("Targets: change in the month (%)", "targets_var_pct", "formula", formula=anterior("targets_h",
               '=IF(OR({targets_h}="",N({ANT})=0),"",{targets_h}/{ANT}-1)'), fmt="+0.0%;-0.0%", largura=11),
        num("Effect of the Targets factor (h)", "efeito_fator_h", fmt="+#,##0.00;-#,##0.00", largura=12),
        fx("Effect of network and volume (h)", "efeito_malha_volume_h",
           '=IF(OR({rodagem_var_h}="",{efeito_fator_h}=""),"",{rodagem_var_h}-{efeito_fator_h})',
           _menos("rodagem_var_h", "efeito_fator_h"), fmt="+#,##0.00;-#,##0.00", largura=12),
        txt("Direction", "direcao", 30),
        Coluna("Same direction as Targets?", "direcao_ok", "check", check=None, largura=10),
        txt("Reason (when it goes the opposite way)", "motivo", 90),
    ], "Does the run follow the direction of BWT Targets? Month by month, by channel and route: run BWT vs Targets BWT "
       "and the change of each one against the previous month. Run change = effect of the Targets factor (stations, "
       "queue, FBS and APT of the previous month × change in the factor) + effect of network and volume (routes, "
       "express, new SOC, path mix, % of Full). A month in which Targets changes less than the assumption "
       "'Minimum Targets change for the direction check' is not counted.",
       "Source: Rodagem de Malha 2.0 (paths) and BWT Targets (Target tab)", congelar=3,
       o_que_confere="No errors; differences and changes without errors")


def abas_targets(resultados):
    """{chave da aba: Tabela} das abas do modo real × Targets (vazio fora dele)."""
    if resultados.get("rodagem_x_targets") is None:
        return {}
    fat = _num(resultados["fatores_targets"].copy(), [c for c in resultados["fatores_targets"].columns
                                                      if c.startswith(("fator", "apt", "operacao_m", "operacao_b",
                                                                       "fbs_m", "fbs_b"))])
    fat_rota = _num(resultados["fatores_targets_rota"].copy(), ["mes_dias", "base_dias", "fator_rota",
                                                                "fator_brasil", "ajuste_estacoes", "ajuste_fbs",
                                                                "apt_h"])
    fatores = tabela_fatores(fat, fat_rota)
    base = tabela_curva_base(resultados["curva_soc_novo_detalhe"])
    curva_df = _num(resultados["curva_soc_novo"].copy(), ["de", "ate", "fator_usado"])
    curva = tabela_curva(resultados["curva_soc_novo"], base)
    tempo = tabela_tempo(resultados["tempo_por_estacao"], fat, fatores, curva_df, curva)
    return {"fatores_targets": fatores, "curva_base": base, "curva": curva, "tempo_estacao": tempo,
            "rodagem_x_targets": tabela_rodagem_x_targets(resultados["rodagem_x_targets"])}
