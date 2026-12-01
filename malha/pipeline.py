"""Rodagem completa: lê os inputs → monta a malha → calcula as rotas → salva os resultados."""
import time
from datetime import datetime
from pathlib import Path

from .calculo.ajuste_expressas import aplicar_ajuste, ler_lista
from .calculo.bwt import calcular_bwt, primeiro_mes_dos_socs
import pandas as pd

from .calculo.by_step import dropoff_pelo_target_share, meta_by_step
from .calculo.meta_x_real import comparar as comparar_meta_real
from .calculo.rotas_x_real import comparar_rotas
from .calculo.initiatives import tres_visoes
from .calculo.ponte import onde_atacar, ponte_etapas
from .calculo.simulador import ler_simulador
from .calculo.simulador_malha import expressa_pelo_real, simular_malha
from .calculo.calibracao import calibracao
from .calculo.variacao import metas_por_estacao
from .checagens import checar_inputs, checar_resultados
from .gravar import exportar_para_botao
from .relatorio import gerar_excel
from .excel_caminhos import gerar_excel_caminhos
from .calculo.malha import montar_malha
from .calculo.rotas import calcular_rotas, preparar_new_tt
from .calculo.rodagem_x_targets import comparar as comparar_targets
from .calculo.targets import ler_mes_base, ler_targets
from .calculo.tempo_real import ajustar_por_rota
from .calculo.tempo_real import montar as montar_tempo_real
from .configuracao import premissas
from .leitura import ler_api, ler_aba


METAS = ["meta_1_0", "meta_2_0", "meta_2_1", "meta_3_0_1", "meta_3_0_2", "meta_3_1", "meta_4_0", "meta_4_2",
         "meta_4_9", "meta_5_0", "meta_5_1_0", "meta_5_1_1", "meta_5_9", "meta_6_0", "meta_7_0", "meta_7_1", "meta_8"]


def modo_targets():
    """True no modo novo: tempo real de cada estação × fator da BWT Targets (sem as metas das áreas)."""
    return premissas().get("targets", {}).get("fonte_tempos", "metas_areas") == "real_x_targets"


def _ler_aba_opcional(pasta_dados, nome):
    try:
        return ler_aba(pasta_dados, nome)
    except FileNotFoundError:
        return None


def ler_inputs(pasta_dados):
    pasta = Path(pasta_dados)
    targets = _ler_aba_opcional(pasta_dados, "targets")
    mes_base = _ler_aba_opcional(pasta_dados, "targets_mes_base")
    comum = {
        # BWT Targets (aba Target + mês-base) e as bases de tempo real: obrigatórias só no modo real × Targets
        "targets": ler_targets(targets) if targets is not None else None,
        "targets_mes_base": ler_mes_base(mes_base),
        "lh_real": _ler_opcional(pasta / "lh_real" / "realizado_rotas.csv"),
        "by_step_realizado": _ler_opcional(pasta / "by_step" / "realizado.csv"),
    }
    if modo_targets():   # as metas das áreas não entram na conta; a fila e as metas são montadas em calcular()
        return {**_ler_inputs_comuns(pasta_dados), **comum, "metas": {}, "arrived_received": None}
    return {
        "metas": {m: ler_aba(pasta_dados, m) for m in METAS},
        "arrived_received": ler_aba(pasta_dados, "arrived_received"),
        **_ler_inputs_comuns(pasta_dados), **comum,
    }


def _ler_inputs_comuns(pasta_dados):
    return {
        "estacoes_subregiao": ler_aba(pasta_dados, "estacoes_subregiao"),
        "spx_info": ler_aba(pasta_dados, "spx_info"),
        "estacoes_estado": ler_api(pasta_dados, "estacoes_estado"),
        "demanda": ler_api(pasta_dados, "demanda"),
        "distancias": ler_aba(pasta_dados, "distancias"),
        "estacoes_historico": ler_aba(pasta_dados, "estacoes_historico"),
        "estacoes_base": ler_aba(pasta_dados, "estacoes_base"),
        "expressas": ler_aba(pasta_dados, "expressas"),
        "new_tt": ler_aba(pasta_dados, "new_tt"),
        "spr": ler_aba(pasta_dados, "spr"),
        "tempos_soc": ler_aba(pasta_dados, "tempos_soc"),
        "air_lh": ler_aba(pasta_dados, "air_lh"),
        "ajuste_expressas": ler_aba(pasta_dados, "ajuste_expressas"),
        # opcional: tempo real por estação (consultas/historico_3) → idade dos SOCs para a curva de SOC novo
        "tempo_real_estacoes": _ler_opcional(Path(pasta_dados) / "tempo_real" / "estacoes.csv"),
        # opcional: tempo real por etapa e estação (consultas/historico_4) → coleta, chegada, entrega e FBS
        "tempo_real_etapas": _ler_opcional(Path(pasta_dados) / "tempo_real" / "etapas.csv"),
    }


def _ler_opcional(arquivo):
    return pd.read_csv(arquivo, encoding="utf-8-sig") if Path(arquivo).exists() else None


def calcular(entradas):
    malha = montar_malha(entradas["demanda"], entradas["distancias"],
                         entradas["estacoes_historico"], entradas["estacoes_base"])
    extra = {}
    if modo_targets():   # abas de meta e fila montadas com tempo real × fator da Targets (formato das áreas)
        t = montar_tempo_real(entradas, malha)
        entradas["metas"], entradas["arrived_received"] = t["metas"], t["arrived_received"]
        entradas["avisos_targets"] = t["avisos"]
        extra = {k: t[k] for k in ["tempo_por_estacao", "fatores_targets", "fatores_targets_rota",
                                   "curva_soc_novo", "curva_soc_novo_detalhe"]}
    rotas_padrao = calcular_rotas(malha, entradas["expressas"], entradas["new_tt"], entradas["spr"],
                                  entradas["tempos_soc"], entradas["arrived_received"], entradas["air_lh"])
    rotas, _ = aplicar_ajuste(rotas_padrao, ler_lista(entradas.get("ajuste_expressas")),
                              entradas["expressas"], preparar_new_tt(entradas["new_tt"]))
    primeiro_mes = primeiro_mes_dos_socs(entradas.get("tempo_real_estacoes"))   # idade dos SOCs (SOC novo)
    bwt = calcular_bwt(malha, rotas, entradas["metas"], entradas["estacoes_subregiao"],
                       entradas["spx_info"], entradas["estacoes_estado"], primeiro_mes)
    if modo_targets():   # cada caminho com o fator da sua rota da Targets (as abas de estação usam o fator Brasil)
        bwt = ajustar_por_rota(bwt, rotas, extra["fatores_targets_rota"])
    # M07: o LT*Share da [T] 2.0 aberto em Target LT × Target Share (como a By Step conta); BWT igual
    meta = dropoff_pelo_target_share(meta_by_step(bwt["bwt_caminhos"], entradas["spx_info"]),
                                     entradas["metas"]["meta_2_0"])
    if modo_targets():   # Rodagem × BWT Targets por canal e rota, com o check de direção
        extra["rodagem_x_targets"] = comparar_targets(bwt["bwt_caminhos"], rotas, entradas["targets"],
                                                      extra["fatores_targets_rota"])
    return {"malha": malha, "rotas_padrao": rotas_padrao, "rotas": rotas, **bwt, "by_step_meta": meta,
            "metas_estacoes": metas_por_estacao(entradas["metas"]),
            "socs_primeiro_mes": pd.DataFrame(sorted(primeiro_mes.items()), columns=["soc", "primeiro_mes"]),
            **extra}


def salvar(resultados, pasta_saida):
    """Parquet de cada tabela (completo, para sistemas) + um Excel único para pessoas."""
    pasta = Path(pasta_saida)
    pasta.mkdir(parents=True, exist_ok=True)
    arquivos = []
    for nome, tabela in resultados.items():
        tabela.astype(str).to_parquet(pasta / f"{nome}.parquet", index=False)
        arquivos.append(pasta / f"{nome}.parquet")
    if "bwt_caminhos" in resultados:
        principal = gerar_excel(resultados, pasta / f"Rodagem de Malha {datetime.now():%Y-%m-%d}.xlsx")
        arquivos += [principal, gerar_excel_caminhos(resultados, principal)]   # caminhos: arquivo próprio ao lado
        arquivos += exportar_para_botao(resultados, pasta)   # CSVs para o botão da planilha
    else:   # rodagem interrompida: só as checagens
        resultados["checagens"].to_excel(pasta / "checagens.xlsx", index=False)
        arquivos.append(pasta / "checagens.xlsx")
    return arquivos


def _checar_curva(resultados, pasta_saida, rel):
    """Modo real × Targets: avisa quando a curva do SOC novo mudou desde a rodada anterior (mesma pasta de saída)."""
    curva = resultados.get("curva_soc_novo")
    anterior = Path(pasta_saida) / "curva_soc_novo.parquet"
    if curva is None:
        return
    if not anterior.exists():
        rel.add("results", "New SOC curve", "curve changed since the previous run", "OK",
                acao="1st run with the automatic curve in this folder: nothing to compare.")
        return
    antes = pd.read_parquet(anterior).set_index("de")["fator_usado"].astype(float)
    agora = curva.set_index("de")["fator_usado"].astype(float)
    mudou = [f"{g}: {antes.get(g, float('nan')):.1f} → {v:.1f}" for g, v in agora.items()
             if not abs(antes.get(g, float("nan")) - v) < 1e-9]
    rel.conferir("results", "New SOC curve", "curve changed since the previous run", mudou, "WARNING",
                 "The curve is recalculated with the actual time. Check the New SOC Curve tab; to lock it, "
                 "[soc_novo] curva_automatica = false in premissas.toml.")


def rodar(pasta_dados, pasta_saida):
    inicio = time.perf_counter()
    entradas = ler_inputs(pasta_dados)
    rel = checar_inputs(entradas)
    if rel.tem_erro():
        rel.imprimir()
        salvar({"checagens": rel.tabela()}, pasta_saida)
        raise SystemExit(f"\nRodagem interrompida: corrija os ERROS acima (lista em {Path(pasta_saida) / 'checagens.xlsx'}).")
    resultados = calcular(entradas)
    resultados.update(simular_malha(resultados, entradas["metas"]))   # simulador de malha (aba com fórmulas)
    realizado = Path(pasta_dados) / "by_step" / "realizado.csv"
    bruto, ultimo_dia = None, {}
    if realizado.exists():   # opcional: compara a meta com o realizado da By Step
        bruto = pd.read_csv(realizado, dtype={"bwt_n": float, "bwt_d": float})
        if "ultimo_dia" in bruto.columns:   # vem da consulta do mês atual: até que dia o mês tem dado
            dias = bruto.dropna(subset=["ultimo_dia"])
            mes = pd.to_datetime(dias["attempt_month"]).dt.strftime("%Y-%m-%d")
            ultimo_dia = dias.groupby(mes)["ultimo_dia"].max().to_dict()
            bruto = bruto.drop(columns="ultimo_dia")
        resultados["meta_x_realizado"] = comparar_meta_real(resultados["by_step_meta"], bruto)
    initiatives = Path(pasta_dados) / "initiatives" / "initiatives.csv"
    if initiatives.exists():   # opcional: meta da Initiatives (aba Nov26-27) para as 3 visões por etapa
        grade = pd.read_csv(initiatives, header=None, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        visoes = tres_visoes(resultados["by_step_meta"], grade, bruto)
        if visoes is not None:
            resultados["tres_visoes"] = visoes
        sim = ler_simulador(grade)
        if sim is not None:   # simulador de iniciativas (aba com fórmulas no Excel)
            resultados["simulador_resumo"] = pd.DataFrame([sim["resumo"]])
            resultados["simulador_etapas"] = sim["etapas"]
            resultados["simulador_iniciativas"] = sim["iniciativas"]
    lh_real = Path(pasta_dados) / "lh_real" / "realizado_rotas.csv"
    if lh_real.exists():   # opcional: tempo real de estrada por rota (consultas/lh_real_por_rota.sql)
        resultados["rotas_x_real"] = comparar_rotas(resultados["rotas"], pd.read_csv(lh_real, encoding="utf-8-sig"))
        calib = calibracao(resultados["rotas_x_real"])
        if calib is not None:
            resultados["calibracao"] = calib
        resultados.update(expressa_pelo_real(resultados))   # 'virar expressa' do simulador com a velocidade real
    if bruto is not None:   # ponte: real do mês em andamento e do último mês fechado × meta; e onde atacar
        ponte = ponte_etapas(resultados["by_step_meta"], bruto, ultimo_dia)
        if ponte is not None:
            resultados["ponte_bwt"] = ponte
        if "rotas_x_real" in resultados:
            atacar = onde_atacar(resultados["rotas_x_real"], bruto)
            if atacar is not None:
                resultados["onde_atacar"] = atacar
    checar_resultados(resultados, entradas, rel)
    _checar_curva(resultados, pasta_saida, rel)
    rel.imprimir()
    arquivos = salvar({**resultados, "checagens": rel.tabela()}, pasta_saida)
    print(f"\nRodagem concluída em {time.perf_counter() - inicio:.1f}s. Arquivos:")
    for a in arquivos:
        print(f"  {a}")
    return resultados
