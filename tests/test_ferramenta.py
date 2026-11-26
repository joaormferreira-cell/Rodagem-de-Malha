"""
Testes automáticos da ferramenta nova.  Rodar:  python -m pytest tests -q
- paridade: dá o mesmo resultado que o processo atual, com os dados de exemplo;
- carga: aguenta o volume real (~95 mil caminhos por mês) em poucos segundos.
"""
import io
import sys
import time
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from malha.comparar import comparar  # noqa: E402
from malha.pipeline import calcular  # noqa: E402

CAMINHOS_NO_TESTE_DE_CARGA = 100_000
LIMITE_SEGUNDOS = 60


def test_paridade_com_processo_atual():
    assert comparar(RAIZ / "teste_local" / "dados_exemplo")


def _inputs_sinteticos(n, semente=42):
    """Malha inventada no formato real: FMH → SOC → (SOC) → HUB → (XPT), estações espalhadas pelo Brasil."""
    rng = np.random.default_rng(semente)
    estacoes = {"FMH": [f"FMH-X{i:03d}" for i in range(300)], "SOC": [f"SOC-X{i:02d}" for i in range(40)],
                "HUB": [f"HUB-X{i:03d}" for i in range(500)], "XPT": [f"XPT-X{i:03d}" for i in range(150)]}
    todas = [e for lista in estacoes.values() for e in lista]
    coords = pd.DataFrame({"station_code": todas, "station_type": [e[:3] for e in todas],
                           "latitude": rng.uniform(-30, -3, len(todas)).round(4).astype(str),
                           "longitude": rng.uniform(-55, -35, len(todas)).round(4).astype(str)})
    pega = lambda tipo: rng.choice(estacoes[tipo], n)  # noqa: E731
    fmh, soc1, soc2, hub, xpt = pega("FMH"), pega("SOC"), pega("SOC"), pega("HUB"), pega("XPT")
    com_soc2, com_xpt = rng.random(n) < 0.6, rng.random(n) < 0.15
    caminhos = [">".join([f, s1] + ([s2] if c2 and s2 != s1 else []) + [h] + ([x] if cx else []))
                for f, s1, s2, h, x, c2, cx in zip(fmh, soc1, soc2, hub, xpt, com_soc2, com_xpt)]
    demanda = pd.DataFrame({"period_start": "2026-11-01", "period_end": "2026-11-30", "origin": fmh,
                            "destination": np.where(com_xpt, xpt, hub), "path": caminhos,
                            "forecast_ado": rng.uniform(10, 3000, n).round(2).astype(str)})
    vazio = lambda cols: pd.DataFrame({c: pd.Series(dtype=str) for c in cols})  # noqa: E731
    return {
        "demanda": demanda,
        "distancias": vazio(["origin", "destini", "distance_km", "route"]),  # tudo pela linha reta
        "estacoes_historico": coords,
        "estacoes_base": vazio(["Code", "SubRegion", "Lat", "Lon"]),
        "expressas": vazio(["Rota atualizada com movings", "Transit time atualizado", "Status",
                            "Data da última alteração", "Data de ramp-up"]),
        "new_tt": vazio(["ORIGEM", "DESTINO", "TT HRS", "STATUS DA ROTA"]),
        "spr": pd.DataFrame({"route_code": ["x"], "route_type": ["SOC-SOC"], "origin_station_code": ["SOC-SOC"],
                             "destination_considered": ["x"], "carreta_cap": ["4500"], "truck_cap": ["2000"],
                             "others_cap": ["800"]}),
        "tempos_soc": pd.DataFrame({"Sites": ["SOC-X00", "Other"], "Loading": ["2", "1"]}),
        "arrived_received": pd.DataFrame({"code": ["SOC-X00"], "nome": ["x"], "reg": ["x"], "2026-11-01": ["3"]}),
        "air_lh": vazio(["Route", "TT (hours)"]),
        "metas": _metas_sinteticas(rng, estacoes),
        "estacoes_subregiao": pd.DataFrame({"Code": estacoes["FMH"][:50], "SubRegion": "SAO"}),
        "spx_info": pd.DataFrame({"station_code": estacoes["HUB"][:50], "zipcode": "01001000"}),
        "estacoes_estado": pd.DataFrame({"station_code": estacoes["XPT"], "state_name": "Bahia", "status": "1"}),
    }


def _metas_sinteticas(rng, estacoes):
    mes = "2026-11-01"
    por_codigo = lambda tipo: pd.DataFrame({"code": estacoes[tipo],  # noqa: E731
                                            mes: rng.uniform(1, 20, len(estacoes[tipo])).round(2).astype(str)})
    unico = pd.DataFrame({mes: ["20"]})
    fmh = pd.DataFrame({"code": estacoes["FMH"], "period_start": mes, "Target Received to Transporting": "3"})
    return {"meta_1_0": unico, "meta_2_0": unico, "meta_2_1": por_codigo("FMH"), "meta_3_0_1": fmh,
            "meta_3_0_2": fmh, "meta_3_1": pd.DataFrame({"code": ["FBS-X"], mes: ["5"]}),
            "meta_4_0": por_codigo("SOC"), "meta_4_2": por_codigo("SOC"), "meta_4_9": por_codigo("HUB"),
            "meta_5_0": por_codigo("HUB"), "meta_5_1_0": por_codigo("HUB"), "meta_5_1_1": por_codigo("HUB"),
            "meta_5_9": por_codigo("XPT"), "meta_6_0": por_codigo("XPT"), "meta_7_0": por_codigo("HUB"),
            "meta_7_1": por_codigo("XPT"), "meta_8": pd.DataFrame({"code": ["Airport-GRU"], mes: ["6"]})}


def test_carga_volume_real():
    entradas = _inputs_sinteticos(CAMINHOS_NO_TESTE_DE_CARGA)
    inicio = time.perf_counter()
    with redirect_stdout(io.StringIO()):
        resultado = calcular(entradas)
    segundos = time.perf_counter() - inicio
    print(f"\n{CAMINHOS_NO_TESTE_DE_CARGA:,} caminhos -> {len(resultado['rotas']):,} rotas em {segundos:.1f}s")
    assert len(resultado["malha"]) == CAMINHOS_NO_TESTE_DE_CARGA
    assert len(resultado["bwt_caminhos"]) == CAMINHOS_NO_TESTE_DE_CARGA
    assert segundos < LIMITE_SEGUNDOS


def test_checagens():
    from malha.checagens import checar_inputs
    from malha.pipeline import ler_inputs
    entradas = ler_inputs(RAIZ / "teste_local" / "dados_exemplo")
    assert not checar_inputs(entradas).tem_erro()            # dados de exemplo: sem erro
    entradas["spr"] = entradas["spr"].assign(carreta_cap="0")   # capacidade 0 = divisão por zero
    rel = checar_inputs(entradas).tabela()
    linha = rel[rel["checagem"].str.startswith("carreta_cap zero")].iloc[0]
    assert linha["nivel"] == "ERRO" and linha["qtd"] > 0


def test_meta_zero_em_estacao_usada():
    from malha.checagens import _metas_zero
    bwt = pd.DataFrame({"period_start": ["2026-11-01", "2026-11-01", "2026-10-01"],
                        "ORIGIN": ["FMH-A", "FMH-B", "FMH-A"], "FMH": ["FMH-A", "FMH-B", "FMH-A"],
                        "SOC1": ["SOC-X(XD)", "SOC-Y", "SOC-X"], "SOC2": ["", "SOC-X", ""],
                        "LMH": ["HUB-1", "HUB-1", "HUB-1"], "ADO": [100.0, 50.0, 70.0]})
    metas = {"meta_4_2": pd.DataFrame({"code": ["SOC-X", "SOC-Y", "SOC-Z"], "2026-10-01": ["9.6", "10", "0"],
                                       "2026-11-01": ["0.0", "10", "0"]}),     # SOC-Z tem zero mas ninguém passa
             "meta_3_0_2": pd.DataFrame({"period_start": ["2026-11-01"], "code": ["FMH-B"],
                                         "Target Received to Transporting": ["0"]})}
    achados = _metas_zero(metas, bwt)
    # SOC-X em nov: 150 pedidos/dia (com e sem XD); FMH-B em nov: 50; SOC-Z não aparece (fora da demanda)
    assert achados == ["SOC-X · [T] 4.2 SOC Packed to LH Transporting · Nov/26 · 150 pedidos/dia",
                       "FMH-B · [T] 3.0.2 FMH Packed to Transporting · Nov/26 · 50 pedidos/dia"]


def test_gravacao_substitui_mes_sem_duplicar():
    from malha.calculo.bwt import COLUNAS_1O_SOC, COLUNAS_RESUMO, COLUNAS_SAIDA
    from malha.gravar import plano_de_gravacao
    novo = pd.DataFrame({c: [0] * 2 for c in COLUNAS_RESUMO})
    novo["period_start"] = ["2026-10-01", "2026-11-01"]
    hoje = pd.DataFrame([["2026-08-01"] + [""] * (len(COLUNAS_RESUMO) - 1),      # o que já está na planilha
                         ["2026-10-01"] + [""] * (len(COLUNAS_RESUMO) - 1)], columns=["x"] * len(COLUNAS_RESUMO))
    resultados = {"bwt_resumo": novo, "bwt_caminhos": pd.DataFrame(columns=COLUNAS_SAIDA),
                  "bwt_1o_soc": pd.DataFrame(columns=COLUNAS_1O_SOC)}
    p = plano_de_gravacao(resultados, {"raw_bwt": hoje}, ["2026-11-01"])["raw_bwt"]
    assert p["manter"] == 1                                       # agosto fica; outubro antigo sai
    assert list(p["linhas"]["period_start"]) == ["2026-08-01", "2026-10-01", "2026-11-01"]


def test_rotas_meta_x_real():
    """Junta meta e real pela rota (mesmo com sufixo [DC]/-X no código) e classifica a diferença."""
    from malha.calculo.rotas_x_real import comparar_rotas
    rotas = pd.DataFrame({"period_start": "2026-10-01", "Route": ["SOC-A>SOC-B", "SOC-A>HUB-C-X", "SOC-A>SOC-D"],
                          "route_type": ["SOC-SOC", "SOC-HUB", "SOC-SOC"], "Origin": "SOC-A",
                          "Dest": ["SOC-B", "HUB-C-X", "SOC-D"], "ADO": [100, 50, 10], "Distance": [500, 30, 900],
                          "fonte_tt": "New TT", "TT with Express": [10, 2, 20], "TT Queue and Unloading": [4, 0, 4],
                          "TTFinal": [14, 2, 24]})
    real = pd.DataFrame({"rota": ["SOC-A>SOC-B", "SOC-A[DC]>HUB-C", "SOC-A>SOC-E"], "mes": "2026-10-01",
                         "pacotes": [1000, 500, 300], "horas_media": [20, 2.5, 8], "horas_mediana": [19, 2, 8],
                         "estrada_media": [11, 2.5, 6], "fila_media": [9, None, 2]})
    t = comparar_rotas(rotas, real).set_index("rota")
    assert t.loc["SOC-A>SOC-B", "situacao"] == "real acima da meta (+4h)"
    assert t.loc["SOC-A>SOC-B", "dif_fila_h"] == 5 and t.loc["SOC-A>SOC-B", "dif_estrada_h"] == 1
    assert t.loc["SOC-A>HUB-C-X", "situacao"] == "ok (até 2h)"
    assert t.loc["SOC-A>SOC-D", "situacao"].startswith("sem real")
    assert t.loc["SOC-A>SOC-E", "situacao"].startswith("só no real")


def test_tres_visoes_initiatives():
    """Lê a grade da aba Nov26-27 (total em dias, etapa em horas) e põe Rodagem | Initiatives | By Step lado a lado."""
    from malha.calculo.initiatives import tres_visoes
    grade = pd.DataFrame([
        ["", "", "", "", "Share", "LT", "Share", "LT"],
        ["", "", "", "", "Actuals", "Actuals", "Target", "Target"],
        ["", "Key", "Leg", "Status", "Oct/26", "Oct/26", "Nov/26", "Nov/26"],
        ["", "", "   (-) SPX D2D", "-", "85%", "4.90", "81%", "4.75"],
        ["", "", "1st SOC", "SOC1 Received to SoC Packed (With Transshipment)", "98%", "8.46", "98%", "8.04"],
    ])
    linha = lambda mes, kpi, n, d: {"attempt_month": mes, "spx_channel": "SPX D2D",  # noqa: E731
                                     "main_route": "BR - BR", "kpi": kpi, "bwt_n": n, "bwt_d": d}
    meta = pd.DataFrame([linha("2026-11-01", "FLOW BWT TOT", 1100, 10),
                         linha("2026-11-01", "M24 SOC1: Received to Packed", 72, 9)])
    real = pd.DataFrame([linha("2026-10-01", "FLOW BWT TOT", 1200, 10),
                         linha("2026-10-01", "M24 SOC1: Received to Packed", 50, 5)])
    t = tres_visoes(meta, grade, real).set_index("etapa (Initiatives)")
    total, soc1 = "BWT total SPX D2D", "SOC1 Received to SoC Packed (With Transshipment)"
    assert t.loc[total, "Meta Initiatives Nov/26"] == 4.75 * 24        # dias → horas
    assert t.loc[total, "Meta Rodagem Nov/26"] == 110
    assert t.loc[soc1, "Meta Rodagem Nov/26"] == 8 and t.loc[soc1, "Meta Initiatives Nov/26"] == 8.04
    assert t.loc[soc1, "% pedidos Rodagem"] == 90
    assert t.loc[soc1, "Real By Step Out/26"] == 10
    assert "medida diferente" in t.loc[soc1, "observação"]            # 8,46h na Initiatives × 10h na By Step


def test_metas_padronizadas_nao_perdem_nada():
    """As 17 abas de meta viram uma tabela única e voltam: o BWT calculado tem de ser idêntico."""
    from malha.comparar import _diferencas
    from malha.calculo.bwt import COLUNAS_SAIDA
    from malha.padronizar import metas_longas, metas_para_abas
    from malha.pipeline import ler_inputs
    entradas = ler_inputs(RAIZ / "teste_local" / "dados_exemplo")
    reconstruidas = dict(entradas, metas=metas_para_abas(metas_longas(entradas["metas"])))
    with redirect_stdout(io.StringIO()):
        a, b = calcular(entradas), calcular(reconstruidas)
    assert not _diferencas(a["bwt_caminhos"], b["bwt_caminhos"], ["period_start", "E2E Path"], COLUNAS_SAIDA)


def test_meta_by_step_tem_todas_as_linhas_da_by_step():
    from malha.calculo.by_step import ETAPAS_BY_STEP, KPI, TOTAL
    from malha.excel_by_step import tabela_raw_meta
    from malha.excel_tabelas import tabela_meta_by_step
    meta = pd.DataFrame({"attempt_month": "2026-11-01", "spx_channel": "SPX D2D", "main_route": "BR - BR",
                         "kpi": [KPI["M01"], KPI["M24"], TOTAL], "bwt_n": [2800.0, 800.0, 11000.0],
                         "bwt_d": [100.0, 100.0, 100.0]})
    tab = tabela_meta_by_step(meta, tabela_raw_meta(meta))
    t = tab.df[tab.df["canal"] == "SPX D2D"].set_index("kpi")
    assert set(ETAPAS_BY_STEP) <= set(t.index) and t.index[-1] == TOTAL
    assert t.index.get_loc(KPI["M01"]) < t.index.get_loc("M02 Seller: Paid to Label")
    assert t.loc[KPI["M24"], "m0"] == 8.0 and t.loc[KPI["M24"], "obs"] == ""   # tem meta: sem nota
    assert "M01" in t.loc["M03 Seller: Label to Dropoff", "obs"]             # meta junta: aponta para o M01
    assert t.loc["M44 LH LMH-SOC", "obs"].startswith("Sem meta")
    # média = SUMIFS na base verde ÷ SUMIFS, com o recorte vindo da aba Premissas
    i = list(tab.df["kpi"]).index(KPI["M24"])
    formula = tab.celulas[(i, "m0")][1]
    assert formula.startswith("=IFERROR(SUMIFS('raw_meta_by_step'!") and "'Premissas'!$C$" in formula


def test_ponte_do_bwt():
    """A ponte fecha: soma das etapas = real − meta; tempo + pedidos = total da etapa; onde atacar sem rota dobrada."""
    from malha.calculo.by_step import KPI, TOTAL
    from malha.calculo.ponte import onde_atacar, ponte_etapas
    from malha.calculo.rotas_x_real import comparar_rotas

    def base(mes, linhas):   # (kpi, horas, pedidos)
        return pd.DataFrame([{"attempt_month": mes, "spx_channel": "SPX D2D", "main_route": "BR - BR", "kpi": k,
                              "bwt_n": h * d, "bwt_d": d} for k, h, d in linhas])
    meta = base("2026-11-01", [(TOTAL, 30, 100), (KPI["M24"], 10, 100), (KPI["M26"], 20, 100)])
    real = base("2026-10-01", [(TOTAL, 36, 100), (KPI["M24"], 12, 100), (KPI["M26"], 20, 100),
                               ("M44 LH LMH-SOC", 40, 10)])
    p = ponte_etapas(meta, real).set_index("etapa (KPI By Step)")
    assert abs(p.loc["BWT total", "horas a mais no BWT (h)"] - 6) < 1e-9
    assert abs(p.loc[KPI["M24"], "horas a mais no BWT (h)"] - 2) < 1e-9 and abs(p.loc[KPI["M26"], "horas a mais no BWT (h)"]) < 1e-9
    assert abs(p.iloc[1:]["horas a mais no BWT (h)"].sum() - 6) < 1e-9   # a etapa sem meta (M44) completa a ponte
    e = p.loc[KPI["M24"]]
    assert abs(e["porque demorou mais (h)"] + e["porque passaram mais pedidos (h)"] - e["horas a mais no BWT (h)"]) < 1e-9
    assert p["comparação"].unique().tolist() == ["Real Out/26 (último mês fechado) × Meta Nov/26"]

    # com o mês da meta já no realizado (parcial): a comparação do mês em andamento vem primeiro, com o último dia
    nov = base("2026-11-01", [(TOTAL, 31, 50), (KPI["M24"], 11, 50), (KPI["M26"], 20, 50)])
    p2 = ponte_etapas(meta, pd.concat([nov, real]), {"2026-11-01": "2026-11-18"})
    total = p2[p2["etapa (KPI By Step)"] == "BWT total"].set_index("comparação")["horas a mais no BWT (h)"]
    assert list(total.index) == ["Real Nov/26 até 18/11 (mês em andamento) × Meta Nov/26",
                                 "Real Out/26 (último mês fechado) × Meta Nov/26"]
    assert abs(total.iloc[0] - 1) < 1e-9 and abs(total.iloc[1] - 6) < 1e-9

    rotas = pd.DataFrame({"period_start": "2026-10-01", "Route": ["SOC-A>HUB-B", "SOC-A>HUB-B-X", "SOC-A>SOC-C"],
                          "route_type": ["SOC-HUB", "SOC-HUB", "SOC-SOC"], "Origin": "SOC-A",
                          "Dest": ["HUB-B", "HUB-B-X", "SOC-C"], "ADO": [100, 50, 80], "Distance": 500,
                          "fonte_tt": "New TT", "fonte_fila": ["Sem fila (regra)", "Sem fila (regra)", "Fila do próprio SOC"],
                          "TT with Express": [10, 10, 10], "TT Queue and Unloading": [0, 0, 4], "TTFinal": [10, 10, 14]})
    lh = pd.DataFrame({"rota": ["SOC-A>HUB-B", "SOC-A>SOC-C"], "mes": "2026-10-01", "pacotes": [1000, 1000],
                       "horas_media": [14, 20], "horas_mediana": [14, 20], "estrada_media": [14, 12], "fila_media": [None, 8]})
    rx = comparar_rotas(rotas, lh)
    assert rx["real_pacotes"].sum() == 2000                                # HUB-B e HUB-B-X: real contado uma vez só
    real_out = base("2026-10-01", [(TOTAL, 36, 100)])
    a = onde_atacar(rx, real_out).set_index("onde")
    assert a.loc["SOC-C", "efeito no BWT Brasil (h)"] == 4 * 1000 / 100    # fila 8h × meta 4h
    assert a.loc["SOC-A>HUB-B", "efeito no BWT Brasil (h)"] == 4 * 1000 / 100
    assert "SOC-A>HUB-B-X" not in a.index


def _grade_initiatives():
    soc1 = "SOC1 Received to SoC Packed (With Transshipment)"
    return pd.DataFrame([
        ["", "", "", "", "Share", "LT", "Share", "LT", "Share", "LT", "", ""],
        ["", "", "", "", "Actuals", "Actuals", "Target", "Target", "Target", "Target", "", ""],
        ["", "Key", "Leg", "Status", "Oct/26", "Oct/26", "Nov/26", "Nov/26", "Nov/27", "Nov/27", "Owner", "Saving rationale"],
        ["", "", "   (-) SPX D2D", "-", "85%", "1.00", "81%", "0.95", "80%", "0.90", "", ""],
        ["", "", "SPX D2D", "", "", "", "", "", "", "", "", ""],
        ["", "", "Seller", "APT (Paid to Pickup or Dropoff)", "100%", "20.00", "100%", "20.50", "100%", "19.50", "Ana", ""],
        ["", "", "Seller", "Feriados (Impactos de feriados)", "-", "-", "-", "0.50", "-", "0.00", "Ana", ""],
        ["", "", "Seller", "Iniciativa A", "-", "-", "-", "0.00", "-", "-1.00", "Ana", "porque sim"],
        ["", "", "Seller", "Sem impacto", "-", "-", "-", "0.00", "-", "0.00", "Ana", ""],
        ["", "", "1st SOC", soc1, "50%", "8.00", "50%", "8.00", "60%", "7.00", "", ""],
        ["", "", "SOC", "Iniciativa B", "-", "-", "-", "-0.50", "-", "-0.50", "", ""],
    ])


def test_simulador_de_iniciativas():
    """Ponte real → meta fecha; todas ligadas = soma das etapas da meta; desligar devolve o impacto × % de pedidos."""
    from malha.calculo.simulador import bwt_simulado, ler_simulador
    s = ler_simulador(_grade_initiatives())
    r, ini = s["resumo"], s["iniciativas"].set_index("iniciativa")
    assert list(ini.index) == ["Feriados (Impactos de feriados)", "Iniciativa A", "Iniciativa B"]   # sem a linha zerada
    assert r["total_b_h"] == 0.90 * 24 and r["soma_real_h"] == 20 + 0.5 * 8
    assert abs(r["soma_real_h"] + r["mix_h"] + r["iniciativas_h"] + r["ajustes_h"] - r["soma_b_h"]) < 1e-9
    assert abs(r["soma_b_h"] - (19.5 + 0.6 * 7)) < 1e-9
    assert ini.loc["Iniciativa B", "impacto_bwt_h"] == -1.0 * 0.6          # (−0,5 −0,5) × 60%
    assert "feriados" in ini.loc["Feriados (Impactos de feriados)", "observacao"]
    assert abs(bwt_simulado(s, [s["iniciativas"].index[2]]) - (r["soma_b_h"] + 0.6)) < 1e-9


def test_simulador_de_malha():
    """Mudar a viagem de uma rota ou a fila de um SOC no simulador dá o mesmo que recalcular o BWT inteiro."""
    from malha.calculo.bwt import calcular_bwt
    from malha.calculo.simulador_malha import FONTES_COM_FILA, FORA_DE_SOC, efeito, simular_malha
    from malha.pipeline import ler_inputs
    entradas = ler_inputs(RAIZ / "teste_local" / "dados_exemplo")
    with redirect_stdout(io.StringIO()):
        res = calcular(entradas)
    sim = simular_malha(res, entradas["metas"])
    mes = sim["simulador_malha_resumo"].iloc[0]["mes"]
    na_rota = res["rotas"]["period_start"].astype(str).str[:10] == mes

    def bwt(rotas):
        with redirect_stdout(io.StringIO()):
            b = calcular_bwt(res["malha"], rotas, entradas["metas"], entradas["estacoes_subregiao"],
                             entradas["spx_info"], entradas["estacoes_estado"])["bwt_caminhos"]
        b = b[b["period_start"].astype(str).str[:10] == mes]
        fbs, h, a = pd.to_numeric(b["fbs_flag"]) == 1, b["bwt_total_hours"], b["ADO"]
        return {k: (h * a)[m].sum() / a[m].sum() for k, m in [("spx", ~fbs), ("fbs", fbs)]}

    base = bwt(res["rotas"])
    assert abs(base["spx"] - sim["simulador_malha_resumo"].iloc[0]["bwt_spx_h"]) < 1e-9
    casos = [(res["rotas"]["Route"] == r, {"novas_viagens": {r: v + 5}})
             for r, v in sim["simulador_malha_rotas"][["Route", "viagem_h"]].itertuples(index=False)]
    for destino, fila in sim["simulador_malha_filas"][["destino", "fila_h"]].itertuples(index=False):
        fora = res["rotas"]["fonte_fila"] == "Fora de SOC (valor padrão)"
        alvo = res["rotas"]["fonte_fila"].isin(FONTES_COM_FILA) & (fora if destino == FORA_DE_SOC else
                                                                   (res["rotas"]["Dest"] == destino) & ~fora)
        casos.append((alvo, {"novas_filas": {destino: fila + 5}}))
    assert len(casos) > 10
    for alvo, mudanca in casos:
        rotas = res["rotas"].copy()
        rotas.loc[na_rota & alvo, "TTFinal"] = pd.to_numeric(rotas.loc[na_rota & alvo, "TTFinal"]) + 5
        novo, previsto = bwt(rotas), efeito(sim, **mudanca)
        for k in previsto:
            assert abs((novo[k] - base[k]) - previsto[k]) < 1e-9, (mudanca, k)


def test_virar_expressa_pela_velocidade_real():
    """'Virar expressa' = km ÷ velocidade real das expressas oficiais da mesma faixa; sem expressa real, sem opção."""
    from malha.calculo.simulador_malha import MIN_ROTAS_FAIXA, expressa_pelo_real
    n = MIN_ROTAS_FAIXA
    real = pd.DataFrame({"mes": "2026-11-01", "fonte_tempo": "Expressa oficial",
                         "km": [700] * n + [1000] * (n - 1),                      # 900 a 1.200 km: poucas rotas
                         "real_estrada_h": [14] * n + [20] * (n - 1), "real_pacotes": 1000})
    sim = pd.DataFrame({"Route": ["A", "B", "C", "D"], "Distance": [800, 400, 1000, 850],
                        "viagem_expressa_h": [13.0, 7.0, 18.0, np.nan]})          # D já é expressa
    res = {"rotas_x_real": real, "simulador_malha_rotas": sim,
           "simulador_malha_resumo": pd.DataFrame([{"mes": "2026-11-01"}])}
    novo = expressa_pelo_real(res)
    v = novo["simulador_malha_rotas"].set_index("Route")["viagem_expressa_h"]
    assert v["A"] == 800 / 50                       # 600 a 900 km: 700 km em 14h = 50 km/h
    assert v[["B", "C", "D"]].isna().all()          # abaixo de 600 km, faixa sem rotas suficientes, já expressa
    assert novo["simulador_malha_resumo"].iloc[0]["expressa_velocidades"] == "600 a 900 km: 50 km/h"
    assert expressa_pelo_real({**res, "rotas_x_real": real.iloc[:0]}) == {}   # sem real: fica a fórmula


def test_calibracao():
    """Real × meta por regra: média ponderada pelos pacotes; fila só com destino SOC."""
    from malha.calculo.calibracao import calibracao
    rx = pd.DataFrame({"mes": "2026-11-01", "rota": ["SOC-A>SOC-B", "SOC-A>SOC-C", "SOC-A>HUB-D"],
                       "tipo": ["SOC-SOC", "SOC-SOC", "SOC-HUB"], "km": [800, 900, 200],
                       "fonte_tempo": ["Expressa oficial", "Expressa oficial", "New TT"],
                       "fonte_fila": ["Fila do próprio SOC", "Fila do próprio SOC", "Sem fila (regra)"],
                       "real_pacotes": [100, 300, 50], "meta_viagem_h": [10, 20, 4], "real_estrada_h": [12, 24, 4],
                       "meta_fila_h": [4, 4, 0], "real_fila_h": [6, 4, 9]})
    c = calibracao(rx).set_index(["o que", "grupo"])
    e = c.loc[("Viagem: de onde vem o tempo", "Expressa oficial")]
    assert e["meta (h)"] == (10 * 100 + 20 * 300) / 400 and e["real (h)"] == (12 * 100 + 24 * 300) / 400
    assert e["% rotas com real 10%+ acima"] == 100 and e["leitura"].startswith("Real acima")
    assert c.loc[("Viagem: de onde vem o tempo", "New TT"), "leitura"] == "A regra acerta: real perto da meta."
    f = c.loc[("Fila no SOC de destino: de onde vem a fila", "Fila do próprio SOC")]
    assert f["real (h)"] == (6 * 100 + 4 * 300) / 400 and "Sem fila (regra)" not in c.loc["Fila no SOC de destino: de onde vem a fila"].index


def test_simuladores_no_padrao_do_excel(tmp_path):
    """As duas abas de simulador: topo padrão, linha na aba Check, checks com fórmula, conta em fórmula, sem cor."""
    import openpyxl
    from malha.calculo.simulador import ler_simulador
    from malha.calculo.simulador_malha import simular_malha
    from malha.pipeline import ler_inputs
    from malha.relatorio import gerar_excel
    entradas = ler_inputs(RAIZ / "teste_local" / "dados_exemplo")
    with redirect_stdout(io.StringIO()):
        res = calcular(entradas)
    res.update(simular_malha(res, entradas["metas"]))
    s = ler_simulador(_grade_initiatives())
    res.update({"simulador_resumo": pd.DataFrame([s["resumo"]]), "simulador_etapas": s["etapas"],
                "simulador_iniciativas": s["iniciativas"]})
    arquivo = gerar_excel(res, tmp_path / "saida.xlsx")
    wf, wv = openpyxl.load_workbook(arquivo), openpyxl.load_workbook(arquivo, data_only=True)
    check = [wf["Check"].cell(row=r, column=2).value for r in range(3, 40)]
    from malha.excel_padrao import ABA
    for nome in [ABA["sim_ini"], ABA["sim_malha"]]:
        ws, wsv = wf[nome], wv[nome]
        assert nome in check
        assert ws["A1"].value.startswith("=COUNTIF('Check'!") and ws["A2"].value == "=COUNTIF(B3:C3,FALSE)"
        assert ws["C3"].value.startswith("=COUNTIF(") and wsv["C3"].value is True     # todos os checks OK
        for row in ws.iter_rows(min_row=4, max_row=ws.max_row):                      # sem célula amarela, letra preta
            for c in row:
                if c.value is None:
                    continue
                cor_fundo = c.fill.fgColor.rgb if c.fill and c.fill.fill_type else None
                assert cor_fundo in (None, "FF434343", "FF38761D", "FFBF9000", "FFF3F3F3"), (nome, c.coordinate)
                if c.font.color is not None and c.font.color.type == "rgb":
                    assert c.font.color.rgb in ("FF000000", "FFFFFFFF", "FFB7B7B7"), (nome, c.coordinate)
    ini, mal = wf[ABA["sim_ini"]], wf[ABA["sim_malha"]]
    assert ini["C5"].value.startswith("=SUMPRODUCT(") and ini["C9"].value.startswith("=SUM(")   # ponte em fórmula
    assert mal["C5"].value.startswith(f"='{ABA['bs_canal']}'!")                                     # meta de hoje
    assert abs(wv[ABA["sim_ini"]]["C9"].value - s["resumo"]["soma_b_h"]) < 1e-9
    formulas = [c.value for row in ini.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("=")]
    assert any("'Premissas'!" in v for v in formulas)                                         # 1/0 da Premissas


def test_tempo_zero_vale_como_vazio():
    """Não existe tempo zero: meta 0 usa a média dos outros (sem contar o zero); TT 0 cai para a próxima prioridade."""
    from malha.calculo.bwt import _meta_do_mes, _por_codigo, preparar_metas
    from malha.calculo.rotas import preparar_new_tt
    from malha.configuracao import paridade_com_o_antigo
    meta = pd.DataFrame({"code": ["SOC-A", "SOC-B", "SOC-C"], "2026-11-01": ["0", "10", "12"]})
    fmh = pd.DataFrame({"period_start": ["2026-11-01"] * 2, "code": ["FMH-A", "FMH-B"],
                        "Target Received to Transporting": ["0", "4"]})
    metas = lambda: {"meta_4_2": meta.copy(), "meta_3_0_1": fmh.copy(), "meta_3_0_2": fmh.copy()}
    preparadas = preparar_metas(metas())
    m = preparadas["meta_4_2"]
    assert (preparadas["meta_3_0_1"]["Target Received to Transporting"].astype(float) == 4).all()   # FMH 0 → média
    assert pd.isna(_por_codigo(m, "2026-11-01")["SOC-A"]) and _meta_do_mes(m, "2026-11-01").mean() == 11
    new_tt = pd.DataFrame({"ORIGEM": ["SOC-A", "SOC-B"], "DESTINO": ["HUB-1", "HUB-2"], "TT HRS": ["0:00", "5:30"],
                           "STATUS DA ROTA": ["ATIVA", "ATIVA"]})
    assert preparar_new_tt(new_tt) == {"SOC-B>HUB-2": 5.5}
    with paridade_com_o_antigo():   # comparação com o software antigo: o zero continua zero
        m = preparar_metas(metas())["meta_4_2"]
        assert _por_codigo(m, "2026-11-01")["SOC-A"] == 0 and preparar_new_tt(new_tt)["SOC-A>HUB-1"] == 0
