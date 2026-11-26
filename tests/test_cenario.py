"""Cenário "ano que vem sem melhoria na malha" (malha/cenario.py)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from malha.cenario import (SEM_ESTADO, ajustar_full, demanda_do_cenario, distribuir_sem_estado,  # noqa: E402
                           mapa_estados, repetir_ano, sem_expressa_nova)

ESTACOES = pd.DataFrame({"station_code": ["SOC-SP8", "HUB-LRS-08-X", "FMH-SAO-71", "FBS-GO3[DC]", "XPT-AVZ-01"],
                         "state_name": ["São Paulo", "Rio Grande do Sul", "São Paulo", "Goiás", "Rio Grande do Sul"]})


def test_estado_pelo_codigo():
    estado = mapa_estados(ESTACOES)
    assert estado("SOC-SP8") == "São Paulo" and estado("HUB-LRS-08") == "Rio Grande do Sul"   # sem o -X
    assert estado("FBS-GO3") == "Goiás"                                                         # sem o [DC]
    assert estado("HUB-LMG-101") == "Minas Gerais" and estado("SOC-PR6") == "Paraná"            # estação nova
    assert estado("FMH-SAO-56") == "São Paulo"                                                  # mesma cidade
    assert estado("3PL") is None


def test_repete_o_mes_do_ano_anterior():
    metas = pd.DataFrame({"code": ["SOC-SP8"], "2026-01-01": ["8.1"], "2026-11-01": ["9.5"], "2026-12-01": ["7"]})
    m = repetir_ano(metas, 2026, 2027, [1, 11])
    assert m.loc[0, "2027-01-01"] == "8.1" and m.loc[0, "2027-11-01"] == "9.5" and "2027-12-01" not in m.columns
    vazia = pd.DataFrame({"code": ["XPT-A"], "2026-01-01": [""], "2026-02-01": ["0"], "2026-03-01": ["5.2"]})
    trocas = []
    v = repetir_ano(vazia, 2026, 2027, [1, 2, 3], trocas, "meta_5_9")
    assert list(v.loc[0, ["2027-01-01", "2027-02-01", "2027-03-01"]]) == ["5.2", "5.2", "5.2"]   # sem tempo zero
    assert trocas == [("meta_5_9", "2027-01-01", "2026-03-01"), ("meta_5_9", "2027-02-01", "2026-03-01")]
    fmh = pd.DataFrame({"period_start": ["2026-01-01", "2026-12-01"], "code": ["FMH-A", "FMH-A"]})
    assert list(repetir_ano(fmh, 2026, 2027, [1])["period_start"]) == ["2026-01-01", "2026-12-01", "2027-01-01"]


def test_volume_do_forecast_nos_caminhos_de_hoje():
    estado = mapa_estados(ESTACOES)
    base = pd.DataFrame({"period_start": "2026-11-01", "origin": ["SOC-SP8", "SOC-SP8", "FBS-GO3"],
                         "destination": ["HUB-LRS-08-X", "HUB-LRS-08-X", "XPT-AVZ-01"],
                         "path": ["SOC-SP8>HUB-LRS-08-X", "SOC-SP8>SOC-X>HUB-LRS-08-X", "FBS-GO3>XPT-AVZ-01"],
                         "forecast_ado": ["30", "10", "60"]})
    fc = pd.DataFrame({"mes": "2027-05-01", "canal": ["SPX", "Fulfillment"], "estado_origem": ["São Paulo", "Goiás"],
                       "estado_destino": ["Rio Grande do Sul", "Rio Grande do Sul"], "pedidos": [900.0, 100.0]})
    d, cobertura = demanda_do_cenario(base, fc, estado, {"2027-05-01": 200.0})
    ado = pd.to_numeric(d["forecast_ado"])
    assert np.allclose(ado, [135.0, 45.0, 20.0]) and cobertura["2027-05-01"] == 1.0   # 90% SPX dividido 3:1; 10% Full
    assert (d["path"] == base["path"]).all() and (d["period_start"] == "2027-05-01").all()


def test_full_e_sem_estado():
    fc = pd.DataFrame({"mes": ["2027-02-01", "2027-02-01", "2027-03-01"], "canal": ["SPX", "Fulfillment", "SPX"],
                       "estado_origem": ["São Paulo", "Goiás", "São Paulo"],
                       "estado_destino": ["Minas Gerais", "Minas Gerais", SEM_ESTADO], "pedidos": [900.0, 100.0, 800.0]})
    f = ajustar_full(fc, {"2027-03-01": 0.2})
    mar = f[f["mes"] == "2027-03-01"]
    assert np.isclose(mar.loc[mar["canal"] == "Fulfillment", "pedidos"].sum(), 200.0)   # 20% do total
    diag = pd.DataFrame({"bloco": ["destino sem estado"] * 3, "campo1": ["HUB-LMG-101", "HUB-LSP-150", "3PL"],
                         "campo2": "", "pedidos": [30.0, 10.0, 10.0]})
    g, _ = distribuir_sem_estado(fc[fc["mes"] == "2027-03-01"], diag, mapa_estados(ESTACOES))
    por_estado = dict(zip(g["estado_destino"], g["pedidos"]))
    assert set(por_estado) == {"Minas Gerais", "São Paulo"}                                         # 3PL fora
    assert np.isclose(por_estado["Minas Gerais"], 480.0) and np.isclose(por_estado["São Paulo"], 160.0)


def test_expressa_que_comeca_depois_fica_fora():
    e = pd.DataFrame({"Data da última alteração": ["07/Apr/25", "15/Jan/27"], "Data de ramp-up": ["07/Apr/25", ""]})
    fica, fora = sem_expressa_nova(e, pd.Timestamp("2026-11-30"))
    assert fora == 1 and len(fica) == 1


def test_sazonalidade_real_por_step():
    """Fator = tempo real da etapa no mesmo mês do ano de referência ÷ mês de referência; horas × fator; total refeito."""
    from malha.calculo.by_step import KPI
    from malha.cenario import aplicar_sazonalidade, fatores_sazonais, fixar_mes
    real = pd.DataFrame({"attempt_month": ["2026-09-01", "2026-11-01"], "spx_channel": "SPX D2D",
                         "main_route": "BR - BR", "kpi": KPI["M24"], "bwt_n": [120.0, 100.0], "bwt_d": [10.0, 10.0]})
    f = fatores_sazonais(real, "2026-11-01", ["2027-09-01", "2027-10-01"], 2026)
    assert np.isclose(f.at["M24", "2027-09-01"], 1.2) and f.at["M24", "2027-10-01"] == 1.0   # sem dado: 1,0
    assert f.at["M25", "2027-09-01"] == 1.0
    from malha.calculo.bwt import COLUNAS_BWT
    c = pd.DataFrame({"period_start": ["2027-09-01"], "FMH": [""], **{col: [0.0] for col in COLUNAS_BWT}})
    c["bwt_soc1_received_to_packed"] = c["bwt_soc1_received_to_packed_full"] = 10.0
    c["bwt_soc1_packed_to_transporting"] = 5.0
    s = aplicar_sazonalidade(c, f)
    assert np.isclose(s.at[0, "bwt_soc1_received_to_packed"], 12.0) and np.isclose(s.at[0, "bwt_total_hours"], 17.0)
    metas = pd.DataFrame({"code": ["SOC-SP8"], "2026-10-01": ["7"], "2026-11-01": ["9.5"]})
    m = fixar_mes(metas, "2026-11-01", 2027, [1, 9])
    assert m.loc[0, "2027-01-01"] == "9.5" and m.loc[0, "2027-09-01"] == "9.5"


def test_sazonalidade_sem_tendencia():
    """Tira a tendência do ano (linha robusta): um ano que só melhorou em linha reta não tem sazonalidade (fator 1)."""
    from malha.calculo.by_step import KPI
    from malha.cenario import fatores_sazonais
    meses_26 = [f"2026-{m:02d}-01" for m in range(1, 12)]
    tempo = [20.0 - m for m in range(1, 12)]                     # melhora 1h por mês, sem sazonalidade
    tempo[0] = 40.0                                              # janeiro fora da curva não entorta a linha
    real = pd.DataFrame({"attempt_month": meses_26, "spx_channel": "SPX D2D", "main_route": "BR - BR",
                         "kpi": KPI["M24"], "bwt_n": [10 * h for h in tempo], "bwt_d": 10.0})
    f = fatores_sazonais(real, "2026-11-01", [f"2027-{m:02d}-01" for m in range(1, 12)], 2026)
    assert np.allclose(f.loc["M24", "2027-02-01":"2027-11-01"], 1.0)        # só melhoria → sem sazonalidade
    assert f.at["M24", "2027-01-01"] > 1.5                                   # janeiro continua fora da curva
    com = fatores_sazonais(real, "2026-11-01", ["2027-05-01"], 2026, sem_tendencia=False)
    assert np.isclose(com.at["M24", "2027-05-01"], 15.0 / 9.0)              # com a melhoria junto
