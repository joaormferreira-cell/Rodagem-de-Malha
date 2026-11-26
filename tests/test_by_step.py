"""
Visão By Step da meta:
- nada se perde: soma das horas × pedidos de todos os KPIs = BWT total × pedidos (FLOW BWT TOT);
- a rota macro segue a mesma regra da query da By Step.
"""
import csv
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

from malha.calculo.bwt import calcular_bwt  # noqa: E402
from malha.calculo.by_step import TOTAL, caminho_etapa, meta_by_step, rotas_macro  # noqa: E402
from malha.leitura import ler_aba, ler_api  # noqa: E402
from malha.pipeline import METAS  # noqa: E402
from test_bwt_variado import _montar_pasta  # noqa: E402


def _caminhos(tmp_path, primeiro_mes=None):
    rede = _montar_pasta(tmp_path, semente=5, n=500)
    aba = list(csv.reader(open(tmp_path / "metas_1mSxSQ" / "[T] 4.1 TT and SOC Packed to Transporting to SOC.csv",
                               encoding="utf-8")))
    rotas = pd.DataFrame([l + [""] * (len(aba[2]) - len(l)) for l in aba[3:]], columns=aba[2])
    with redirect_stdout(io.StringIO()):
        return calcular_bwt(rede, rotas, {k: ler_aba(tmp_path, k) for k in METAS},
                            ler_aba(tmp_path, "estacoes_subregiao"), ler_aba(tmp_path, "spx_info"),
                            ler_api(tmp_path, "estacoes_estado"), primeiro_mes)["bwt_caminhos"]


def test_soma_dos_kpis_igual_ao_total(tmp_path):
    caminhos = _caminhos(tmp_path)
    # por caminho: soma das etapas = bwt_total_hours
    longa = caminho_etapa(caminhos)
    por_caminho = longa.groupby(["period_start", "E2E Path"])["horas"].sum()
    total = caminhos.set_index(["period_start", "E2E Path"])["bwt_total_hours"]
    assert np.allclose(por_caminho.reindex(total.index).fillna(0), total)

    # agregado: soma do bwt_n dos KPIs = bwt_n do FLOW BWT TOT
    spx_info = pd.DataFrame({"station_code": [], "state_name": [], "city_name": []})
    with redirect_stdout(io.StringIO()):
        meta = meta_by_step(caminhos, spx_info)
    br = meta[meta["main_route"] == "BR - BR"]
    kpis = br[br["kpi"] != TOTAL].groupby(["attempt_month", "spx_channel"])["bwt_n"].sum()
    tot = br[br["kpi"] == TOTAL].set_index(["attempt_month", "spx_channel"])["bwt_n"]
    assert np.allclose(kpis.reindex(tot.index), tot)


def test_dados_bwt_por_etapa(tmp_path):
    from malha.calculo.by_step import dados_bwt_por_etapa
    caminhos = _caminhos(tmp_path)
    spx_info = pd.DataFrame({"station_code": [], "state_name": [], "city_name": []})
    with redirect_stdout(io.StringIO()):
        d = dados_bwt_por_etapa(meta_by_step(caminhos, spx_info))
    # BWT de cada etapa = horas × pedidos ÷ pedidos do recorte; a soma das etapas dá o BWT total dos caminhos
    soma = d["horas"].sum() / d["total_pedidos"]
    assert np.allclose(soma, d["total_horas"] / d["total_pedidos"])
    assert ((d["pedidos"].fillna(0) / d["total_pedidos"]).stack().between(0, 1)).all()
    # BWT total = média dos caminhos (SPX D2D + FF D2D) ponderada pelos pedidos
    c = caminhos.assign(mes=caminhos["period_start"].astype(str), h=pd.to_numeric(caminhos["bwt_total_hours"]),
                        ado=pd.to_numeric(caminhos["ADO"]))
    esperado = (c["h"] * c["ado"]).groupby(c["mes"]).sum() / c.groupby("mes")["ado"].sum()
    assert np.allclose((d["total_horas"] / d["total_pedidos"]).reindex(esperado.index), esperado)


def test_checks_de_estacao():
    from malha.calculo.by_step import CHECAGENS_ESTACAO, KPI, leg_tipo
    from malha.excel_by_step import AbaByStep
    # 100 pedidos: 90 SPX (60 Pickup→SOC, 30 Pickup→FMH; FMH manda 25 ao SOC e 5 ao LMH), 10 FBS (8 ao SOC, 2 ao LMH);
    # SOC1 recebe 93: 50 seguem para o SOC2, 33 para o LMH e 10 para o XPT; SOC2 manda tudo ao LMH.
    pedidos = {"M01": 90, "M05+M06": 10, "M07": 90, "M09": 60, "M10": 30, "M13": 8, "M15": 2, "M18": 30, "M19": 30,
               "M20": 25, "M21": 5, "M24": 85, "M25": 93, "M26": 50, "M27": 50, "M28": 50, "M32": 83, "M33": 10,
               "M41": 90, "M42": 90, "M43": 5, "M48": 15, "M49": 15, "M62": 85, "M63": 15}
    regras = [(leg_tipo(KPI[o])[0], t, [KPI[c] for c in e], None if d is None else [KPI[c] for c in d])
              for o, t, e, d in CHECAGENS_ESTACAO]

    def aba(ped):
        idx = [KPI[k] for k in ped]
        dados = {"meses": ["2026-11-01"], "pedidos": pd.DataFrame({"2026-11-01": list(ped.values())}, index=idx),
                 "horas": pd.DataFrame({"2026-11-01": [10.0 * v for v in ped.values()]}, index=idx),
                 "total_pedidos": pd.Series({"2026-11-01": 100.0}), "total_horas": pd.Series({"2026-11-01": 0.0})}
        linhas = [{"chave": k, "rotulos": [k], "obs": "", "com_dado": True, "fora_da_soma": False} for k in idx]
        a = AbaByStep("t", "t", ["Etapa"], [10], linhas, dados, regras, "", None, {}, "rota_br", "total_by_step")
        a.resultados({})
        return a

    a = aba(pedidos)
    estacao = [i for i, c in enumerate(a.checks) if c["tipo"] == "estacao"]
    assert all(a.ok[(i, 0)] for i in estacao)
    # SOC1 com saída zerada para 3 pedidos (como uma meta 0 na [T] 4.2): acusa SOC1 e a saída dos SOCs, só elas
    a = aba({**pedidos, "M25": 90})
    falhas = {a.checks[i]["texto"] for i in estacao if not a.ok[(i, 0)]}
    assert falhas == {"SOC1 saída = chegada no SOC1 (Pickup→SOC + LH FMH-SOC + LH FBS-SOC)",
                      "Saída dos SOCs = LH entre SOCs + LH SOC-LMH + LH SOC-XPT"}
    assert leg_tipo(KPI["M24"]) == ("1st SOC", "processing") and leg_tipo(KPI["M32"]) == ("LH SOC", "traveling")
    assert leg_tipo(TOTAL) == ("", "")


def test_rota_macro_igual_a_by_step():
    assert rotas_macro("sao paulo", "osasco", "sao paulo", "sao paulo") == [
        "BR - BR", "SPM - SPM", "SP > SP", "BR>Sudeste", "BR>SP State", "BR>SP Metro", "SP Metro>SP Metro",
        "BR>SP Capital"]
    assert rotas_macro("sao paulo", "cajamar", "bahia", "salvador") == [
        "BR - BR", "SP > BA", "BR>Nordeste", "BR>BA State", "BR>Not Metro"]
    assert rotas_macro("rio de janeiro", "rio de janeiro", "sao paulo", "sao paulo") == [
        "BR - BR", "RJ > SP", "BR>Sudeste", "BR>SP State", "BR>SP Metro", "RJ Metro>SP Metro",
        "BR>SP Capital", "RJ Capital>SP Capital"]
    assert rotas_macro("", "", "", "") == ["BR - BR", "BR>Not Metro"]


def test_meta_x_realizado():
    from malha.calculo.by_step import KPI
    from malha.calculo.meta_x_real import comparar
    mes, ch, rota = "2026-11-01", "SPX D2D", "BR - BR"
    meta = pd.DataFrame({"attempt_month": mes, "spx_channel": ch, "main_route": rota,
                         "kpi": [KPI["M01"], KPI["M24"]], "bwt_n": [200.0, 30.0], "bwt_d": [10.0, 10.0]})
    real = pd.DataFrame({"attempt_month": "2026-11-01 00:00:00", "spx_channel": ch, "main_route": rota,
                         "kpi": ["M02 Seller: Paid to Label", "M04 Seller: Label to Pickup",
                                 "M24 SOC1: Received to Packed", "M56 SOC to Pickup Point", "Z Pedidos sem nenhum bipe"],
                         "bwt_n": [100.0, 150.0, 40.0, 5.0, 99.0], "bwt_d": [10.0, 8.0, 10.0, 1.0, 3.0]})
    t = comparar(meta, real).set_index("kpi")
    assert t.loc[KPI["M01"], "real_h"] == 25.0          # (100 + 150) ÷ pedidos do M02 (10)
    assert t.loc[KPI["M01"], "meta_h"] == 20.0
    assert t.loc[KPI["M24"], "dif_h"] == 1.0             # 4h realizado − 3h meta
    assert t.loc["M56 SOC to Pickup Point", "situacao"] == "sem meta"
    assert "Z Pedidos sem nenhum bipe" not in t.index


def test_variacao_mes_a_mes(tmp_path):
    """Variação de cada step = parte 'tempo mudou' + parte 'volume mudou'; médias iguais às abas By Step antigo."""
    from malha.calculo.by_step_antiga import dados_by_step_antiga
    from malha.calculo.variacao import variacao_mes_a_mes
    caminhos = _caminhos(tmp_path)
    v = variacao_mes_a_mes(caminhos)
    assert len(v) and np.allclose(v["tempo"] + v["volume"], v["var_h"])
    d = dados_by_step_antiga(caminhos)
    media = d["horas"] / d["pedidos"]
    br = v[v["recorte"] == "BR - BR"]
    assert np.allclose([media.at[r.step, r.mes1] for r in br.itertuples()], br["media1"])
    assert br["explicacao"].str.startswith("Tempo ").all()


def test_responsaveis_fecham_com_o_bwt(tmp_path):
    """Soma dos efeitos das estações/rotas = variação do BWT total; na aba, a linha de total é fórmula e fecha."""
    from malha.calculo.by_step_antiga import dados_by_step_antiga
    from malha.calculo.variacao import metas_por_estacao, responsaveis
    from malha.excel_by_step import tabela_raw_antiga
    from malha.excel_tabelas import TOTAL_RESP, tabela_responsaveis
    caminhos = _caminhos(tmp_path)
    aba = list(csv.reader(open(tmp_path / "metas_1mSxSQ" / "[T] 4.1 TT and SOC Packed to Transporting to SOC.csv",
                               encoding="utf-8")))
    rotas = pd.DataFrame([l + [""] * (len(aba[2]) - len(l)) for l in aba[3:]], columns=aba[2])
    with redirect_stdout(io.StringIO()):
        metas = metas_por_estacao({k: ler_aba(tmp_path, k) for k in METAS})
    r = responsaveis(caminhos, rotas, metas)
    assert len(r) and set(r["tipo"]) <= {"estação", "rota", "outros"}
    for recorte, spm in [("BR - BR", False), ("SPM - SPM", True)]:
        d = dados_by_step_antiga(caminhos, spm=spm)
        bwt = d["total_horas"] / d["total_pedidos"]
        for m0, m1 in zip(d["meses"], d["meses"][1:]):
            soma = r[(r["recorte"] == recorte) & (r["mes1"] == m1)]["ef"].sum()
            assert np.isclose(soma, bwt[m1] - bwt[m0])
    t = tabela_responsaveis(r, tabela_raw_antiga(caminhos))
    total = t.df.index[t.df["step"] == TOTAL_RESP]
    assert len(total) and t.n_falso == 0 and all(t.df.loc[total, "fecha"])
    i = total[0]
    assert t.celulas[(i, "ef")][1].startswith("=") and "SUMIFS" in t.celulas[(i, "h0")][1]
    assert t.celulas[(i, "fecha")][1].startswith("=ABS(SUM(")
    formulas = [c[1] for c in t.celulas.values() if c[0] == "formula"]
    assert not [f for f in formulas if "{" in f]   # nenhum marcador sem trocar pela célula
    detalhe = [j for j in range(t.n) if t.df.at[j, "tipo"] in ("estação", "rota")]
    assert all(t.celulas[(j, "ef_t")][0] == "formula" for j in detalhe)   # efeitos em fórmula, sem exceção


def test_m07_aberto_em_target_lt_e_target_share():
    """M07: pedidos = pedidos SPX × Target Share da [T] 2.0 (mês sem valor: o último antes); horas × pedidos iguais."""
    from malha.calculo.by_step import CANAIS, FONTE_PREMISSA_DROPOFF, KPI, dropoff_pelo_target_share
    from malha.checagens import _aba_2_0_nao_fecha
    d2d, fbs = CANAIS["spx_flag"], CANAIS["fbs_flag"]
    meta = pd.DataFrame({"attempt_month": ["2026-10-01", "2026-12-01", "2026-10-01", "2026-10-01"],
                         "spx_channel": [d2d, d2d, d2d, fbs], "main_route": "BR - BR",
                         "kpi": [KPI["M07"], KPI["M07"], KPI["M01"], KPI["M07"]],
                         "bwt_n": [191.0, 210.0, 2500.0, 5.0], "bwt_d": [100.0, 105.0, 100.0, 10.0]})
    # linhas da aba como vêm da planilha: LT*Share, Target LT, Target Share (dezembro sem Target Share)
    aba = pd.DataFrame({"2026-10-01": ["1.91", "3.98", "48%"], "2026-12-01": ["2.00", "", ""]})
    m = dropoff_pelo_target_share(meta, aba)
    assert np.allclose(m["bwt_d"], [48.0, 50.4, 100.0, 10.0])      # 48% em out; dezembro usa outubro
    assert list(m["bwt_n"]) == list(meta["bwt_n"])                  # BWT da etapa não muda
    assert np.isclose(m.loc[0, "bwt_n"] / m.loc[0, "bwt_d"], 3.979, atol=1e-3)   # média = Target LT
    assert m.loc[0, "fonte_pct_dropoff"] == "[T] 2.0 Target Share 2026-10"
    sem_share = dropoff_pelo_target_share(meta, aba.iloc[:1])
    assert sem_share.loc[0, "pct_dropoff"] == 0.45 and sem_share.loc[0, "fonte_pct_dropoff"] == FONTE_PREMISSA_DROPOFF
    # check da aba: LT*Share = Target LT × Target Share
    assert _aba_2_0_nao_fecha(aba, ["2026-10-01"]) == []
    errada = aba.assign(**{"2026-10-01": ["2.50", "3.98", "48%"]})
    assert len(_aba_2_0_nao_fecha(errada, ["2026-10-01"])) == 1


def test_estacoes_sem_meta_propria(tmp_path):
    """Lista só estação usada pela demanda que não tem meta própria na aba do step; tirar a meta faz ela aparecer."""
    from malha.calculo.variacao import STEP_META, estacoes_sem_meta, metas_por_estacao
    caminhos = _caminhos(tmp_path)
    with redirect_stdout(io.StringIO()):
        metas = metas_por_estacao({k: ler_aba(tmp_path, k) for k in METAS})
    antes = estacoes_sem_meta(caminhos, metas)
    usados = caminhos.loc[pd.to_numeric(caminhos["bwt_soc1_packed_to_transporting"]) > 0, "SOC1"].str.replace(
        "(XD)", "", regex=False)
    soc = next(s for s in usados if s in set(metas.loc[metas["chave"] == "meta_4_2", "code"]))   # tem meta própria
    sem_soc = metas[~((metas["chave"] == "meta_4_2") & (metas["code"] == soc))]
    depois = estacoes_sem_meta(caminhos, sem_soc)
    nova = depois.merge(antes, how="left", indicator=True).query("_merge == 'left_only'")
    assert set(nova["estacao"]) == {soc} and nova["aba"].str.contains("4.2").all()
    assert set(STEP_META["bwt_soc1_packed_to_transporting"]) == {"meta_4_2"}


def test_xd_processado_e_curva_de_soc_novo(tmp_path):
    """XD tem o recebido→embalado do SOC (0h só no modo do software antigo); SOC sem meta = média × curva pela idade."""
    from malha.calculo.bwt import ANTIGO, fator_soc_novo
    from malha.configuracao import paridade_com_o_antigo
    base = {"SOC-A": ANTIGO, "SOC-B": "2026-09"}
    assert fator_soc_novo("SOC-A", "2026-11-01", base) == 1.0              # SOC antigo
    assert fator_soc_novo("SOC-B(XD)", "2026-11-01", base) == 1.4          # 3º mês
    assert fator_soc_novo("SOC-B", "2027-03-01", base) == 1.2              # 7º mês
    assert fator_soc_novo("SOC-B", "2027-04-01", base) == 1.0              # 8º mês em diante
    assert fator_soc_novo("SOC-NOVO", "2026-11-01", base) == 1.4           # fora do real = recém-aberto
    assert fator_soc_novo("FMH-X", "2026-11-01", base) == 1.0 and fator_soc_novo("SOC-NOVO", "2026-11-01", {}) == 1.0

    c = _caminhos(tmp_path / "a")
    xd = c["SOC1"].fillna("").str.contains("(XD)", regex=False)
    assert xd.any()
    rec = pd.to_numeric(c.loc[xd, "bwt_soc1_received_to_packed"])
    assert (rec > 0).all() and np.allclose(rec, pd.to_numeric(c.loc[xd, "bwt_soc1_received_to_packed_full"]))
    with paridade_com_o_antigo():
        antigo = _caminhos(tmp_path / "b")
    assert (pd.to_numeric(antigo.loc[xd, "bwt_soc1_received_to_packed"]) == 0).all()

    # SOC sem meta própria (SOC-SEM-META do exemplo) fora da base do real = recém-aberto → média × 1,4;
    # os outros SOCs ficam como antigos (1,0)
    socs = set(pd.concat([c[s] for s in ["SOC1", "SOC2", "SOC3", "SOC4"]]).fillna("")
               .str.replace("(XD)", "", regex=False)) - {"", "SOC-SEM-META"}
    novo = _caminhos(tmp_path / "c", {s: ANTIGO for s in socs})
    sem = c["SOC1"].fillna("").str.replace("(XD)", "", regex=False) == "SOC-SEM-META"
    assert sem.any()
    for col in ["bwt_soc1_received_to_packed_full", "bwt_soc1_packed_to_transporting"]:
        assert np.allclose(pd.to_numeric(novo.loc[sem, col]), 1.4 * pd.to_numeric(c.loc[sem, col]))
    outros = ~sem & (c["SOC1"].fillna("") != "")
    assert np.allclose(pd.to_numeric(novo.loc[outros, "bwt_soc1_packed_to_transporting"]),
                       pd.to_numeric(c.loc[outros, "bwt_soc1_packed_to_transporting"]))
