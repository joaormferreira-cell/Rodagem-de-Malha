"""
Target de 2027 (jan a nov), mês a mês, SEM melhoria na malha, na By Step antiga (BR > BR e SPM > SPM).

  - malha = caminhos de nov/26 (demanda de hoje); volume = forecast S&OP de 2027 por canal × estado × estado
    (dados_reais/forecast_2027_por_estado.csv + forecast_2027_diagnostico.csv, consultas/forecast_2027_*.sql);
  - % Full: PCT_FULL abaixo (planilha BWT Targets do usuário; o forecast de 19/11 só tem Full até fev/27);
  - metas [T], APT, dropoff e fila de nov/26 (a meta de hoje) valem para todos os meses; rotas e expressas = as de
    nov/26;
  - sazonalidade: as horas de cada step se mexem como a etapa da By Step se mexeu no realizado de 2026, sem a
    melhoria que aconteceu ao longo de 2026 (tendência tirada por uma linha reta por etapa), para o target subir e
    descer junto com o realizado (decisões do usuário em 26/11/2026).

Uso: python teste_local/cenario_2027_sem_melhorias.py   (precisa de dados_reais/pronto, montado pelo RODAR.bat)
Saída: saida/Rodagem 2027 sem melhorias.xlsx
"""
import io
import sys
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from malha.cenario import (aplicar_sazonalidade, ajustar_full, demanda_do_cenario,  # noqa: E402
                           distribuir_sem_estado, fatores_sazonais, fixar_mes, gerar_excel, mapa_estados,
                           nivel_por_mes, sem_expressa_nova)
from malha.checagens import checar_inputs  # noqa: E402
from malha.calculo.targets import congelar_depois_de  # noqa: E402
from malha.pipeline import calcular, ler_inputs, modo_targets  # noqa: E402

DADOS = RAIZ / "dados_reais"
MES_BASE = "2026-11-01"                 # caminhos (malha) de hoje, metas [T] de hoje e corte das expressas
ANO_REF, ANO = 2026, 2027
MESES = list(range(1, 12))              # jan a nov
MES_REF_NIVEL = "2026-12-01"            # mês completo do forecast que corresponde ao volume de hoje
MES_PARCIAL = "2027-11-01"              # nov/27 vem pela metade no forecast: o nível usa out/27
# % Full no recorte da Rodagem (SPX D2D + Full D2D), jan a nov/27: o da planilha BWT Targets do usuário, aba Target,
# linhas Share BR>BR: Fulfillment D2D ÷ (SPX D2D + Fulfillment D2D) (decisão do usuário em 26/11/2026)
FONTE_FULL = "BWT Targets (Target tab, BR>BR share)"
_SHARE_SPX = [80.02, 79.49, 78.95, 78.42, 77.89, 77.35, 76.82, 76.28, 75.75, 75.21, 74.68]   # SPX D2D, jan–nov/27
_SHARE_FULL = [7.65, 8.16, 8.67, 9.18, 9.70, 10.21, 10.72, 11.23, 11.74, 12.25, 12.76]       # Fulfillment D2D
PCT_FULL = {f"2027-{m:02d}-01": f / (s + f) for m, s, f in zip(range(1, 12), _SHARE_SPX, _SHARE_FULL)}


def realizado_by_step():
    """By Step realizado: histórico + meses antigos (um arquivo ou em partes), sem repetir mês."""
    partes = [DADOS / "by_step_realizado.csv", *sorted(DADOS.glob("by_step_meses_antigos*.csv"))]
    tabelas = [pd.read_csv(p, encoding="utf-8-sig") for p in partes if p.exists()]
    r = pd.concat(tabelas, ignore_index=True)
    r["_mes"] = pd.to_datetime(r["attempt_month"]).dt.strftime("%Y-%m")
    return r.drop_duplicates(["_mes", "spx_channel", "main_route", "kpi"]).drop(columns="_mes")


def arquivo_livre(arquivo):
    """Se o Excel está aberto (o Windows não deixa gravar por cima), salva com a hora no nome."""
    if arquivo.exists():
        try:
            with open(arquivo, "a+b"):
                pass
        except PermissionError:
            novo = arquivo.with_name(f"{arquivo.stem} {datetime.now():%Hh%M}{arquivo.suffix}")
            print(f"{arquivo.name} está aberto no Excel: salvando como {novo.name}")
            return novo
    return arquivo


def main(sazonalidade=True, nome_saida="Rodagem 2027 sem melhorias.xlsx"):
    """sazonalidade=False: nada se mexe como em 2026; os meses de 2027 só mudam pelo volume do forecast."""
    with redirect_stdout(io.StringIO()):
        e = ler_inputs(DADOS / "pronto")
    # modo real × Targets: estações, fila e APT já seguem a Targets mês a mês (tendência e sazonalidade dela);
    # a sazonalidade de 2026 não entra por cima. "Igual nov/26" = fator da Targets congelado em nov/26.
    novo = modo_targets()
    saz_2026 = sazonalidade and not novo
    if novo and not sazonalidade:
        e["targets"] = congelar_depois_de(e["targets"], MES_BASE)
    estado = mapa_estados(e["estacoes_estado"])
    meses = [f"{ANO}-{m:02d}-01" for m in MESES]

    # volume de 2027 por grupo (canal × estado × estado)
    fc = pd.read_csv(DADOS / "forecast_2027_por_estado.csv", encoding="utf-8-sig")
    diag = pd.read_csv(DADOS / "forecast_2027_diagnostico.csv", encoding="utf-8-sig", keep_default_na=False)
    carga = fc["carga"].iloc[0]
    fc["mes"] = pd.to_datetime(fc["mes"]).dt.strftime("%Y-%m-01")
    fc = fc.rename(columns={"pedidos_mes": "pedidos"})
    fc = fc[fc["mes"].isin(meses)]
    fc, texto_sem_estado = distribuir_sem_estado(fc, diag, estado)
    fc = ajustar_full(fc, PCT_FULL)

    # demanda do cenário: caminhos de hoje com o volume de 2027
    base = e["demanda"][e["demanda"]["period_start"].str[:10] == MES_BASE]
    total_base = pd.to_numeric(base["forecast_ado"], errors="coerce").sum()
    nivel = nivel_por_mes(diag, PCT_FULL, total_base, MES_REF_NIVEL, meses, MES_PARCIAL)
    demanda, cobertura = demanda_do_cenario(base, fc, estado, nivel)

    # inputs: os de nov/26 em todos os meses; expressas que começam depois de nov/26 ficam fora
    e["demanda"] = demanda
    e["metas"] = {k: fixar_mes(v, MES_BASE, ANO, MESES) for k, v in e["metas"].items()}
    e["arrived_received"] = fixar_mes(e["arrived_received"], MES_BASE, ANO, MESES)
    e["expressas"], n_fora = sem_expressa_nova(e["expressas"], pd.Timestamp(MES_BASE) + pd.offsets.MonthEnd(0))

    rel = checar_inputs(e)
    print(rel.tabela().query("nivel != 'OK'")[["input", "checagem", "nivel", "qtd"]].to_string(index=False))
    if rel.tem_erro():
        raise SystemExit("Checagem com ERRO nos inputs do cenário.")
    resultados = calcular(e)

    # sazonalidade real de 2026 por etapa (mesmo mês ÷ nov/26)
    sem_saz = resultados["bwt_caminhos"]
    fatores = fatores_sazonais(realizado_by_step(), MES_BASE, meses, ANO_REF) if saz_2026 else None
    if saz_2026:
        resultados["bwt_caminhos"] = aplicar_sazonalidade(sem_saz, fatores)

    def bwt_br(c):
        c = c[(pd.to_numeric(c["cb_flag"]) != 1)]
        ado, h = pd.to_numeric(c["ADO"]), pd.to_numeric(c["bwt_total_hours"])
        mes = c["period_start"].astype(str).str[:10]
        return (h * ado).groupby(mes).sum() / ado.groupby(mes).sum()

    bwt_sem = bwt_br(sem_saz)
    full = fc[fc["canal"] == "Fulfillment"].groupby("mes")["pedidos"].sum() / fc.groupby("mes")["pedidos"].sum()
    resumo = pd.DataFrame({"mes": meses, "pct_full": [full.get(m, 0.0) for m in meses],
                           "fonte_full": [f"SPX: S&OP forecast · Full: {FONTE_FULL}" for _ in meses],
                           "pedidos_dia": [nivel[m] for m in meses], "cobertura": [cobertura[m] for m in meses],
                           "bwt_sem_saz": [bwt_sem.get(m) for m in meses]})
    if not saz_2026:
        resumo = resumo.drop(columns="bwt_sem_saz")
    if novo:
        texto_saz = ("Station times, SOC queue and APT = actual of the base month × BWT Targets factor of each month "
                     "(the Targets trend and seasonality are already in the numbers; no 2026 seasonality on top)."
                     if sazonalidade else
                     "Station times, SOC queue and APT frozen at Nov/26 (BWT Targets factor of Nov/26 in every month): "
                     "the BWT only changes with volume (weight of each path and % Full).")
        tempos = "station times = actual × BWT Targets (tabs Run vs BWT Targets and Target Factors)"
    else:
        texto_saz = ("Seasonality: the hours of each step × the leg factor of the month = 2026 actual without the "
                     "improvement trend of the year (Seasonality 2026 tab)." if sazonalidade else
                     "NO seasonality: Nov/26 times stay the same in every month; the BWT only changes with volume "
                     "(weight of each path and % Full).")
        tempos = "area targets [T], APT, dropoff and queue = Nov/26 (today's target) in every month"
    descricao = (f"2027 target with NO network improvement. Network = Nov/26 paths (today); volume = S&OP forecast "
                 f"(load {carga}) by channel x origin state x destination state; % Full = {FONTE_FULL}; {tempos}; "
                 f"routes and express = Nov/26 ({n_fora} express rows that start later were left out). {texto_saz} "
                 f"{texto_sem_estado}")
    arquivo = arquivo_livre(RAIZ / "saida" / nome_saida)
    arquivo, tabela = gerar_excel(resultados, arquivo, resumo, descricao, fatores)
    print("\n" + tabela.assign(mes=tabela["mes"].str[:7]).round(3).to_string(index=False))
    print(f"\nExcel: {arquivo}")


if __name__ == "__main__":
    main()
