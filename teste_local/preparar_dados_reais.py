"""
Monta a pasta de dados reais no mesmo formato de dados_exemplo, a partir de:
  dados_reais/Inputs Rodagem.xlsx          (planilha consolidada, baixada como Excel)
  dados_reais/0.0 Distances Available.csv  (aba de distâncias, baixada como CSV)
  dados_reais/demanda_bwt.csv              (export da tabela dev_brbi_opslgc.joao_malha_demanda_bwt)
  dados_reais/station_names.csv            (export da tabela dev_brbi_opslgc.joao_malha_station_names)
  dados_reais/lh_real_por_rota.csv         (opcional: histórico do tempo real por rota)
  dados_reais/by_step_realizado.csv        (opcional: histórico do realizado da By Step)
  dados_reais/lh_real_mes_atual.csv        (opcional: resultado de consultas/lh_real_por_rota.sql)
  dados_reais/by_step_mes_atual.csv        (opcional: resultado de consultas/by_step_realizado.sql)
  dados_reais/by_step_meses_antigos.csv    (opcional: resultado de consultas/historico_1_by_step_realizado.sql)
  dados_reais/lh_real_meses_antigos.csv    (opcional: resultado de consultas/historico_2_lh_real_por_rota.sql)
      → os "mes_atual" e "meses_antigos" entram no histórico no lugar dos mesmos meses (o histórico é regravado)
  dados_reais/initiatives.csv              (opcional: aba Nov26-27 da planilha Initiatives BWT, baixada como CSV)
  dados_reais/tempo_real_estacoes*.csv     (opcional: resultado de consultas/historico_3_tempo_real_por_estacao.sql;
                                            idade dos SOCs para a curva de SOC novo)
  dados_reais/tempo_real_etapas*.csv       (opcional: resultado de consultas/historico_4_etapas_por_estacao.sql;
                                            coleta, chegada no HUB/XPT, entrega e FBS por estação)
Saída: dados_reais/pronto/  → usar com  python -m malha rodar --dados dados_reais/pronto

Uso: python teste_local/preparar_dados_reais.py
"""
import csv
import shutil
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
ORIGEM = RAIZ / "dados_reais"
DESTINO = ORIGEM / "pronto"
MODELO = RAIZ / "teste_local" / "dados_exemplo"   # define quais abas existem e em qual pasta ficam


def nome_no_excel(aba):
    """O Excel não aceita [ ] no nome da aba e corta em 31 caracteres."""
    return aba.replace("[", "").replace("]", "")[:31]


def salvar_grade(df, arquivo):
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with open(arquivo, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(df.fillna("").astype(str).values.tolist())


def juntar_mes_atual(historico, mes_atual, coluna_mes):
    """Põe no histórico o mês que veio na consulta do mês atual, no lugar do mesmo mês (e regrava o histórico)."""
    if not mes_atual.exists():
        return
    novo = pd.read_csv(mes_atual, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    meses = pd.to_datetime(novo[coluna_mes]).dt.strftime("%Y-%m")
    if historico.exists():
        antigo = pd.read_csv(historico, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        antigo = antigo[~pd.to_datetime(antigo[coluna_mes]).dt.strftime("%Y-%m").isin(set(meses))]
        novo = pd.concat([antigo, novo], ignore_index=True).fillna("")
    novo.to_csv(historico, index=False)
    print(f"  {mes_atual.name}: mês {', '.join(sorted(set(meses)))} atualizado em {historico.name}")


def main():
    for prefixo, coluna_mes in [("by_step", "attempt_month"), ("lh_real", "mes")]:
        historico = ORIGEM / ("by_step_realizado.csv" if prefixo == "by_step" else "lh_real_por_rota.csv")
        for parte in sorted(ORIGEM.glob(f"{prefixo}_meses_antigos*.csv")):   # um arquivo só ou em partes (_1, _2...)
            juntar_mes_atual(historico, parte, coluna_mes)
        juntar_mes_atual(historico, ORIGEM / f"{prefixo}_mes_atual.csv", coluna_mes)
    excel = pd.read_excel(ORIGEM / "Inputs Rodagem.xlsx", sheet_name=None, header=None, dtype=str)
    faltando = []
    for modelo in sorted(MODELO.glob("*/*.csv")):
        pasta, aba = modelo.parent.name, modelo.stem
        if pasta == "api" or aba == "[T] 4.1 TT and SOC Packed to Transporting to SOC":
            continue   # API vem de CSV próprio; a [T] 4.1 de rotas é calculada pela ferramenta
        destino = DESTINO / pasta / modelo.name
        if aba == "0.0 Distances Available":
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ORIGEM / "0.0 Distances Available.csv", destino)
            continue
        grade = excel.get(nome_no_excel(aba))
        if grade is None or grade.iloc[0, 0] == "#REF!":
            faltando.append(f"{pasta}/{aba}")
            continue
        salvar_grade(grade, destino)

    api = DESTINO / "api"
    api.mkdir(parents=True, exist_ok=True)
    demanda = pd.read_csv(ORIGEM / "demanda_bwt.csv", dtype=str, keep_default_na=False)
    if "period_end" not in demanda.columns:   # a tabela não traz; é o último dia do mês
        fim = pd.to_datetime(demanda["period_start"]) + pd.offsets.MonthEnd(0)
        demanda.insert(1, "period_end", fim.dt.strftime("%Y-%m-%d"))
    demanda.to_csv(api / "demanda_bwt.csv", index=False)
    shutil.copyfile(ORIGEM / "station_names.csv", api / "station_names.csv")
    if (ORIGEM / "by_step_realizado.csv").exists():   # opcional: realizado da By Step para meta × realizado
        (DESTINO / "by_step").mkdir(exist_ok=True)
        shutil.copyfile(ORIGEM / "by_step_realizado.csv", DESTINO / "by_step" / "realizado.csv")
    if (ORIGEM / "lh_real_por_rota.csv").exists():   # opcional: tempo real por rota para Rotas meta x real
        (DESTINO / "lh_real").mkdir(exist_ok=True)
        shutil.copyfile(ORIGEM / "lh_real_por_rota.csv", DESTINO / "lh_real" / "realizado_rotas.csv")
    if (ORIGEM / "initiatives.csv").exists():   # opcional: aba Nov26-27 da Initiatives para as 3 visões por etapa
        (DESTINO / "initiatives").mkdir(exist_ok=True)
        shutil.copyfile(ORIGEM / "initiatives.csv", DESTINO / "initiatives" / "initiatives.csv")
    partes = sorted(ORIGEM.glob("tempo_real_estacoes*.csv"))
    if partes:   # opcional: tempo real por estação → idade dos SOCs (um arquivo só ou em partes _1, _2...)
        (DESTINO / "tempo_real").mkdir(exist_ok=True)
        juntos = pd.concat([pd.read_csv(p, dtype=str, keep_default_na=False, encoding="utf-8-sig") for p in partes])
        juntos.drop_duplicates(["estacao", "tipo", "mes"], keep="last").to_csv(
            DESTINO / "tempo_real" / "estacoes.csv", index=False)
    partes = sorted(ORIGEM.glob("tempo_real_etapas*.csv"))
    if partes:   # opcional: tempo real por etapa e estação (um arquivo só ou em partes _1, _2...)
        (DESTINO / "tempo_real").mkdir(exist_ok=True)
        juntos = pd.concat([pd.read_csv(p, dtype=str, keep_default_na=False, encoding="utf-8-sig") for p in partes])
        juntos.drop_duplicates(["estacao", "etapa", "mes"], keep="last").to_csv(
            DESTINO / "tempo_real" / "etapas.csv", index=False)

    print(f"Pronto: {DESTINO}")
    print(f"  demanda: {len(demanda)} linhas | meses: {sorted(demanda['period_start'].unique())}")
    if faltando:
        print("  FALTANDO (sem acesso ou aba vazia):")
        for f in faltando:
            print(f"    - {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
