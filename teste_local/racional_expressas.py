"""
Excel do racional das rotas expressas: de onde vem o tempo de viagem de cada rota e quem ganha o selo de expressa.

  - bases: planilha oficial de expressas, planilha New TT, lista de ajuste manual (express_route_mngmt) e as rotas
    do último mês da rodada (saida/rotas.parquet);
  - conta, toda em fórmula: a rota está na oficial e já vale no mês? → senão está na New TT (ATIVA / A INICIAR)? →
    senão fórmula por km (normal ou expressa); selo = está na oficial ou tem 750 km ou mais (menos origem 3PL e
    destino XPT); depois o ajuste manual e a rota de tempo fixo. Cada linha é comparada com o que a ferramenta deu;
  - calculadora da fórmula por km (normal × expressa) e comparação com o tempo real das rotas.

Uso: python teste_local/racional_expressas.py   (precisa de dados_reais/pronto e da pasta saida da última rodada)
Saída: saida/Racional - Rotas expressas.xlsx
"""
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from racional_base import (ABA_CHECK, ABA_LEIA, ABA_PREMISSAS, COR, FMT_DATA, L_CAB, L_CHECK, L_DADOS, RAIZ,  # noqa: E402
                           Col, Livro, Tabela, conferir_no_excel, faixa, ref)

from malha.calculo.ajuste_expressas import ler_lista   # noqa: E402
from malha.configuracao import premissas               # noqa: E402
from malha.pipeline import ler_inputs                  # noqa: E402

SAIDA = RAIZ / "saida" / "Racional - Rotas expressas.xlsx"
H, H1, N0, PCT, KM = "0.00", "0.0", "#,##0", "0.0%", "#,##0"

A_RESUMO, A_CALC, A_REAL, A_MODELO = "Resumo", "Calculadora por km", "Real x Meta", "Rotas - racional"
A_OF, A_NT, A_AJ = "Expressas oficiais", "New TT", "raw_ajuste_manual"
ORDEM = [(ABA_LEIA, None), (ABA_CHECK, COR["aba_check"]), (ABA_PREMISSAS, COR["aba_premissa"]),
         (A_RESUMO, None), (A_CALC, None), (A_REAL, None), (A_MODELO, None),
         (A_OF, COR["aba_input"]), (A_NT, COR["aba_input"]), (A_AJ, COR["aba_input"])]
N_CALC = 30   # linhas da tabela de distâncias da calculadora


def _num(s):
    return pd.to_numeric(s, errors="coerce")


def ler_bases():
    with redirect_stdout(io.StringIO()):
        e = ler_inputs(RAIZ / "dados_reais" / "pronto")
    rotas = pd.read_parquet(RAIZ / "saida" / "rotas.parquet")
    mes = sorted(rotas["period_start"].astype(str).str[:10].unique())[-1]
    r = rotas[rotas["period_start"].astype(str).str[:10] == mes].copy()
    for c in ["ADO", "Distance", "TTFinal", "TT with Express", "TT Queue and Unloading"]:
        r[c] = _num(r[c])
    r["selo"] = r["LHExpress Ident."].astype(str).str.strip().str.upper().isin(["TRUE", "1", "1.0"])
    r = r.sort_values("ADO", ascending=False).reset_index(drop=True)

    of = e["expressas"][["Rota atualizada com movings", "Transit time atualizado", "Status", "Data de ramp-up",
                         "Data da última alteração"]].copy()
    of.columns = ["rota", "tt", "status", "rampup", "ultalt"]
    for c in ["rampup", "ultalt"]:
        of[c] = pd.to_datetime(of[c], format="%d/%b/%y", errors="coerce")
    for c in ["rota", "tt", "status"]:
        of[c] = of[c].fillna("").astype(str)

    nt = e["new_tt"][["ORIGEM", "DESTINO", "KM", "TT HRS", "STATUS DA ROTA"]].copy()
    nt.columns = ["origem", "destino", "km", "tt", "status"]
    for c in ["origem", "destino", "tt", "status"]:
        nt[c] = nt[c].fillna("").astype(str)
    nt["km"] = _num(nt["km"])

    lista = ler_lista(e.get("ajuste_expressas"))
    aj = pd.DataFrame(sorted(lista.items()), columns=["rota", "selo"])

    real = pd.read_parquet(RAIZ / "saida" / "rotas_x_real.parquet")
    real = real[real["mes"].astype(str).str[:10] == mes].copy()
    for c in ["pedidos_dia_meta", "real_pacotes", "km", "meta_viagem_h", "meta_fila_h", "real_estrada_h", "real_fila_h"]:
        real[c] = _num(real[c])
    real = real[real["meta_viagem_h"].notna() & real["real_estrada_h"].notna()]
    real = real.sort_values("pedidos_dia_meta", ascending=False).reset_index(drop=True)
    return pd.Timestamp(mes), r, of, nt, aj, real


def gerar():
    mes, r, of_, nt_, aj_, real_ = ler_bases()
    p = premissas()
    pn, pe, pr = p["tempo_viagem"]["normal"], p["tempo_viagem"]["expressa"], p["rotas"]
    (rota_fixa, tt_fixo), = pr["tt_final_fixo"].items()
    L = Livro(SAIDA, ORDEM)
    nomes = [a for a, _ in ORDEM]

    # ---------------- bases ----------------
    hhmm = lambda t: (   # noqa: E731  "42:30:00" → 42,5 (horas + minutos ÷ 60)
        f'VALUE(LEFT({t},FIND(P_DOIS_PONTOS,{t})-1))+VALUE(MID({t},FIND(P_DOIS_PONTOS,{t})+1,P_DIGITOS))/P_MIN_POR_HORA')
    of = Tabela(L, A_OF, len(of_), [
        Col("bruta", "Rota (como está na planilha)", valores=of_["rota"].tolist(), largura=30),
        Col("tt", "Transit time (como está)", valores=of_["tt"].tolist(), largura=12),
        Col("status", "Status", valores=of_["status"].tolist(), largura=14),
        Col("rampup", "Data de ramp-up", fmt="dd/mm/yy", valores=of_["rampup"].tolist(), largura=11),
        Col("ultalt", "Data da última alteração", fmt="dd/mm/yy", valores=of_["ultalt"].tolist(), largura=11),
        Col("rota", "Rota (origem>destino)", "formula", largura=30,
            formula=lambda c, i: f'=SUBSTITUTE({c("bruta")},P_SEP_PLANILHA,P_SEP_ROTA)'),
        Col("tt_h", "Tempo oficial (h)", "formula", H1, 10,
            formula=lambda c, i: f'=IFERROR({hhmm(c("tt"))},"")'),
        Col("ativa", "Ativa?", "formula", largura=8, check=None,
            formula=lambda c, i: f'=NOT(OR({c("status")}=P_ST_INATIVA,{c("status")}=P_ST_EXP_INATIVA,'
                                 f'ISNUMBER(SEARCH(P_ST_A_ATIVAR,{c("status")}))))'),
        Col("inicio", "Vale a partir de", "formula", "dd/mm/yy", 11,
            formula=lambda c, i: f'=IF({c("ativa")},IF(COUNT({c("rampup")},{c("ultalt")})=0,"",'
                                 f'MIN({c("rampup")},{c("ultalt")})),IF({c("rampup")}="","",{c("rampup")}))'),
        Col("chave", "Rota válida (com tempo)", "formula", largura=30,
            formula=lambda c, i: f'=IF(AND({c("rota")}<>"",ISNUMBER({c("tt_h")}),N({c("tt_h")})>0),{c("rota")},"")'),
        Col("vale", "Já vale no mês da rodada?", "formula", largura=11, check=None,
            formula=lambda c, i: f'=AND({c("chave")}<>"",ISNUMBER({c("inicio")}),P_MES>=N({c("inicio")}))'),
        Col("na_malha", "Rotas da malha do mês com esse nome", "formula", "0", 12,
            formula=lambda c, i: f'=COUNTIF({m.R("rota")},{c("rota")})'),
    ])
    nt = Tabela(L, A_NT, len(nt_), [
        Col("origem", "Origem", valores=nt_["origem"].tolist(), largura=14),
        Col("destino", "Destino", valores=nt_["destino"].tolist(), largura=18),
        Col("km", "Km (planilha)", fmt=KM, valores=nt_["km"].tolist(), largura=9),
        Col("tt", "TT HRS (como está)", valores=nt_["tt"].tolist(), largura=11),
        Col("status", "Status da rota", valores=nt_["status"].tolist(), largura=11),
        Col("rota", "Rota (origem>destino)", "formula", largura=26,
            formula=lambda c, i: f'=TRIM({c("origem")})&P_SEP_ROTA&TRIM(RIGHT(SUBSTITUTE({c("destino")},P_SEP_PLANILHA,'
                                 f'REPT(P_ESPACO,P_LARGURA)),P_LARGURA))'),
        Col("status_ok", "Status vale?", "formula", largura=9, check=None,
            formula=lambda c, i: f'=OR(UPPER(TRIM({c("status")}))=P_NTT_ATIVA,UPPER(TRIM({c("status")}))=P_NTT_A_INICIAR)'),
        Col("tt_h", "Tempo New TT (h)", "formula", H1, 10,
            formula=lambda c, i: f'=IFERROR({hhmm(c("tt"))}+IFERROR(VALUE(MID({c("tt")},FIND(P_DOIS_PONTOS,{c("tt")},'
                                 f'FIND(P_DOIS_PONTOS,{c("tt")})+1)+1,P_DIGITOS)),0)/P_SEG_POR_HORA,"")'),
        Col("chave", "Rota válida (status e tempo ok)", "formula", largura=26,
            formula=lambda c, i: f'=IF(AND({c("status_ok")},ISNUMBER({c("tt_h")})),{c("rota")},"")'),
    ])
    aj = Tabela(L, A_AJ, len(aj_), [
        Col("rota", "Rota", valores=aj_["rota"].tolist(), largura=26),
        Col("selo", "Selo de expressa pedido", valores=aj_["selo"].tolist(), largura=12, check=None),
        Col("na_malha", "Está na malha do mês?", "formula", "0", 11,
            formula=lambda c, i: f'=COUNTIF({m.R("rota")},{c("rota")})'),
    ])

    # ---------------- a conta, rota a rota ----------------
    n = len(r)
    p1 = lambda c: f'AND({c("pedido")},{c("p1")})'   # noqa: E731  no ajuste manual, a oficial só vale se o pedido é expressa
    escolha_ajuste = lambda c, a, b, d, e: (   # noqa: E731
        f'IF({p1(c)},{a},IF({c("new_ok")},{b},IF({c("pedido")},{d},{e})))')
    m = Tabela(L, A_MODELO, n, [
        Col("rota", "Rota", valores=r["Route"].tolist(), largura=26),
        Col("origem", "Origem", valores=r["Origin"].tolist(), largura=13),
        Col("destino", "Destino", valores=r["Dest"].tolist(), largura=13),
        Col("tipo", "Tipo de rota", valores=r["route_type"].tolist(), largura=9),
        Col("km", "Distância (km)", fmt=KM, valores=r["Distance"].tolist(), largura=9),
        Col("ped", "Pedidos/dia", fmt=N0, valores=r["ADO"].tolist(), largura=10),
        Col("fila", "Fila no destino (h)", fmt=H, valores=r["TT Queue and Unloading"].tolist(), largura=9),
        # 1º: planilha oficial
        Col("tt_of", "Tempo na oficial (h)", "formula", H1, 9,
            formula=lambda c, i: f'=XLOOKUP({c("rota")},{of.R("chave")},{of.R("tt_h")},"")'),
        Col("ini_of", "Oficial vale a partir de", "formula", "dd/mm/yy", 10,
            formula=lambda c, i: f'=XLOOKUP({c("rota")},{of.R("chave")},{of.R("inicio")},"")'),
        Col("ativa_of", "Ativa na oficial?", "formula", largura=9, check=None,
            formula=lambda c, i: f'=XLOOKUP({c("rota")},{of.R("chave")},{of.R("ativa")},"")'),
        Col("p1", "1º Usa a oficial?", "formula", largura=9, check=None,
            formula=lambda c, i: f'=AND(ISNUMBER({c("tt_of")}),ISNUMBER({c("ini_of")}),P_MES>=N({c("ini_of")}))'),
        # 2º: New TT
        Col("tt_new", "Tempo na New TT (h)", "formula", H1, 9,
            formula=lambda c, i: f'=XLOOKUP({c("rota")},{nt.R("chave")},{nt.R("tt_h")},"")'),
        Col("new_ok", "Tem tempo na New TT?", "formula", largura=9, check=None,
            formula=lambda c, i: f'=AND(ISNUMBER({c("tt_new")}),N({c("tt_new")})>0)'),
        Col("p2", "2º Usa a New TT?", "formula", largura=9, check=None,
            formula=lambda c, i: f'=AND(NOT({c("p1")}),{c("new_ok")})'),
        # selo
        Col("longa", "Longa? (750 km+, origem não 3PL, destino não XPT)", "formula", largura=13, check=None,
            formula=lambda c, i: f'=AND(ISERROR(FIND(P_SEM_SELO_ORIGEM,{c("origem")})),'
                                 f'ISERROR(FIND(P_SEM_SELO_DESTINO,{c("destino")})),{c("km")}>=P_KM_EXPRESSA)'),
        Col("selo_regra", "Selo pela regra", "formula", largura=9, check=None,
            formula=lambda c, i: f'=OR({c("p1")},{c("longa")})'),
        # 3º: fórmula por km
        Col("dirig", "Horas dirigindo", "formula", H, 9,
            formula=lambda c, i: f'=MIN({c("km")},P_KM_INICIO)/P_VEL_INICIO+MAX({c("km")}-P_KM_INICIO,0)/P_VEL_ESTRADA'),
        Col("n_longa", "Paradas longas (nº)", "formula", "0", 8, formula=lambda c, i: f'=INT({c("dirig")}/P_LONGA_CADA_H)'),
        Col("n_curta", "Paradas curtas (nº)", "formula", "0", 8, formula=lambda c, i: f'=INT({c("dirig")}/P_CURTA_CADA_H)'),
        Col("tt_normal", "Fórmula normal (h)", "formula", H, 9,
            formula=lambda c, i: f'=IF({c("km")}<P_KM_MIN,P_TT_MIN,{c("dirig")}+{c("n_longa")}*P_LONGA_NORMAL_H'
                                 f'+{c("n_curta")}*P_CURTA_H)'),
        Col("tt_exp", "Fórmula expressa (h)", "formula", H, 9,
            formula=lambda c, i: f'={c("dirig")}+{c("n_longa")}*P_TROCA_EXPRESSA_H+{c("n_curta")}*P_CURTA_H'),
        Col("fonte_regra", "Fonte pela regra", "formula", largura=22,
            formula=lambda c, i: f'=IF({c("p1")},P_F_OFICIAL,IF({c("p2")},P_F_NEWTT,IF({c("selo_regra")},P_F_KM_EXP,P_F_KM)))'),
        Col("viagem_regra", "Viagem pela regra (h)", "formula", H, 9,
            formula=lambda c, i: f'=IF({c("p1")},{c("tt_of")},IF({c("p2")},{c("tt_new")},IF({c("selo_regra")},'
                                 f'{c("tt_exp")},{c("tt_normal")})))'),
        # ajuste manual e rota fixa
        Col("pedido", "Selo pedido na lista de ajuste", "formula", largura=10, check=None,
            formula=lambda c, i: f'=XLOOKUP({c("rota")},{aj.R("rota")},{aj.R("selo")},"")'),
        Col("muda", "O ajuste muda a rota?", "formula", largura=9, check=None,
            formula=lambda c, i: f'=AND({c("pedido")}<>"",{c("pedido")}<>{c("selo_regra")})'),
        Col("fixa", "Rota de tempo fixo?", "formula", largura=9, check=None,
            formula=lambda c, i: f'={c("rota")}=P_ROTA_FIXA'),
        # resultado
        Col("selo", "Selo de expressa", "formula", largura=9, check=None,
            formula=lambda c, i: f'=IF({c("fixa")},FALSE,IF({c("muda")},{c("pedido")},{c("selo_regra")}))'),
        Col("fonte", "De onde vem o tempo", "formula", largura=28,
            formula=lambda c, i: f'=IF({c("fixa")},P_F_FIXO,IF({c("muda")},P_F_AJUSTE&'
                                 f'{escolha_ajuste(c, "P_FA_OFICIAL", "P_FA_NEWTT", "P_FA_KM_EXP", "P_FA_KM")},'
                                 f'{c("fonte_regra")}))'),
        Col("viagem", "Tempo de viagem (h)", "formula", H, 9,
            formula=lambda c, i: f'=IF({c("fixa")},"",IF({c("muda")},'
                                 f'{escolha_ajuste(c, c("tt_of"), c("tt_new"), c("tt_exp"), c("tt_normal"))},'
                                 f'{c("viagem_regra")}))'),
        Col("final", "Tempo final da rota: fila + viagem (h)", "formula", H, 11,
            formula=lambda c, i: f'=IF({c("fixa")},P_TT_FIXO,{c("fila")}+{c("viagem")})'),
        Col("ganho", "Fórmula normal − viagem (h), só rota com selo", "formula", H, 12, negativo=True,
            formula=lambda c, i: f'=IF({c("selo")},{c("tt_normal")}-{c("viagem")},0)'),
        Col("pxv", "Pedidos × viagem", "formula", N0, 11,
            formula=lambda c, i: f'={c("ped")}*N({c("viagem")})'),
        # ferramenta
        Col("selo_f", "Selo (ferramenta)", valores=r["selo"].tolist(), largura=10, check=None),
        Col("fonte_f", "Fonte (ferramenta)", valores=r["fonte_tt"].tolist(), largura=26),
        Col("viagem_f", "Viagem (ferramenta) (h)", fmt=H, valores=r["TT with Express"].tolist(), largura=10),
        Col("final_f", "Tempo final (ferramenta) (h)", fmt=H, valores=r["TTFinal"].tolist(), largura=10),
        Col("ok_selo", "Selo igual?", "check", largura=8, formula=lambda c, i: f'={c("selo")}={c("selo_f")}'),
        Col("ok_fonte", "Fonte igual?", "check", largura=8, formula=lambda c, i: f'={c("fonte")}={c("fonte_f")}'),
        Col("ok_viagem", "Viagem igual?", "check", largura=8,
            formula=lambda c, i: f'=IF({c("viagem_f")}="",{c("viagem")}="",ABS(N({c("viagem")})-{c("viagem_f")})<=P_TOL_H)'),
        Col("ok_final", "Tempo final igual?", "check", largura=8,
            formula=lambda c, i: f'=ABS({c("final")}-{c("final_f")})<=P_TOL_H'),
    ])
    M = m.R   # faixa do modelo com o nome da aba

    # ---------------- Resumo ----------------
    fontes = [("P_F_OFICIAL", "Sim. O tempo está digitado na planilha oficial de expressas; a ferramenta copia."),
              ("P_F_NEWTT", "Sim. O tempo está digitado na planilha New TT (rota ATIVA ou A INICIAR); a ferramenta copia."),
              ("P_F_KM_EXP", "Não. A ferramenta calcula pela distância, com a fórmula expressa (troca de motorista)."),
              ("P_F_KM", "Não. A ferramenta calcula pela distância, com a fórmula normal (descanso de 13h)."),
              ("P_F_AJUSTE&P_FA_OFICIAL", "Ajuste manual pediu selo e a rota está na oficial: tempo da oficial."),
              ("P_F_AJUSTE&P_FA_NEWTT", "Ajuste manual mudou o selo e a rota está na New TT: tempo da New TT."),
              ("P_F_AJUSTE&P_FA_KM_EXP", "Ajuste manual pediu selo e a rota não está em planilha: fórmula expressa."),
              ("P_F_AJUSTE&P_FA_KM", "Ajuste manual tirou o selo e a rota não está em planilha: fórmula normal."),
              ("P_F_FIXO", "Sim. Tempo final fixo no arquivo de premissas da ferramenta (provisório).")]
    res = Tabela(L, A_RESUMO, len(fontes), [
        Col("fonte", "De onde vem o tempo de viagem", "formula", largura=34, formula=lambda c, i: f"={fontes[i][0]}"),
        Col("pronto", "O valor já vem pronto?", valores=[t for _, t in fontes], largura=70),
        Col("rotas", "Rotas", "formula", N0, 8, formula=lambda c, i: f'=COUNTIFS({M("fonte")},{c("fonte")})'),
        Col("pct", "% das rotas", "formula", PCT, 8, formula=lambda c, i: f'={c("rotas")}/ROWS({M("rota")})'),
        Col("selo", "Com selo de expressa", "formula", N0, 9,
            formula=lambda c, i: f'=COUNTIFS({M("fonte")},{c("fonte")},{M("selo")},TRUE)'),
        Col("ped", "Pedidos/dia (soma das rotas)", "formula", N0, 12,
            formula=lambda c, i: f'=SUMIFS({M("ped")},{M("fonte")},{c("fonte")})'),
        Col("pct_ped", "% dos pedidos", "formula", PCT, 9, formula=lambda c, i: f'={c("ped")}/SUM({M("ped")})'),
        Col("km", "Distância média (km)", "formula", KM, 9,
            formula=lambda c, i: f'=IF({c("rotas")}=0,"",AVERAGEIFS({M("km")},{M("fonte")},{c("fonte")}))'),
        Col("viagem", "Viagem média, ponderada (h)", "formula", H1, 10,
            formula=lambda c, i: f'=IF({c("ped")}=0,"",SUMIFS({M("pxv")},{M("fonte")},{c("fonte")})/{c("ped")})'),
    ])
    indicadores = [
        ("Rotas no mês da rodada", f'=ROWS({M("rota")})', N0),
        ("Rotas com selo de expressa", f'=COUNTIF({M("selo")},TRUE)', N0),
        ("% das rotas com selo", f'=COUNTIF({M("selo")},TRUE)/ROWS({M("rota")})', PCT),
        ("% dos pedidos/dia em rota com selo", f'=SUMIFS({M("ped")},{M("selo")},TRUE)/SUM({M("ped")})', PCT),
        ("Selo porque está na planilha oficial", f'=COUNTIFS({M("selo")},TRUE,{M("p1")},TRUE)', N0),
        ("Selo por ter 750 km ou mais, com tempo da New TT", f'=COUNTIFS({M("selo")},TRUE,{M("p1")},FALSE,{M("p2")},TRUE)', N0),
        ("Selo por ter 750 km ou mais, com tempo pela fórmula expressa",
         f'=COUNTIFS({M("selo")},TRUE,{M("p1")},FALSE,{M("p2")},FALSE)', N0),
        ("Rotas de 750 km ou mais SEM selo (origem 3PL, destino XPT ou ajuste manual)",
         f'=COUNTIFS({M("km")},">="&P_KM_EXPRESSA,{M("selo")},FALSE)', N0),
        ("Rotas que usam a oficial mas estão com status inativo na planilha",
         f'=COUNTIFS({M("fonte")},P_F_OFICIAL,{M("ativa_of")},FALSE)', N0),
        ("Rotas na lista de ajuste manual", f'=ROWS({aj.R("rota")})', N0),
        ("Rotas que o ajuste manual mudou no mês", f'=COUNTIF({M("muda")},TRUE)', N0),
        ("Horas que o selo tira, média das rotas com selo (fórmula normal − viagem), ponderada",
         f'=SUMPRODUCT({M("ganho")},{M("ped")})/SUMIFS({M("ped")},{M("selo")},TRUE)', H1),
    ]
    ind = Tabela(L, A_RESUMO, len(indicadores), [
        Col("nome", "Indicador", valores=[x[0] for x in indicadores], largura=62),
        Col("valor", "Valor", "formula", None, 12, formula=lambda c, i: indicadores[i][1], check=None),
    ], col0=1 + 9 + 1)

    # ---------------- Real x Meta ----------------
    rx = Tabela(L, A_REAL, len(real_), [
        Col("rota", "Rota", valores=real_["rota"].tolist(), largura=26),
        Col("km", "Distância (km)", fmt=KM, valores=real_["km"].tolist(), largura=9),
        Col("ped", "Pedidos/dia (meta)", fmt=N0, valores=real_["pedidos_dia_meta"].tolist(), largura=10),
        Col("pac", "Pacotes no real", fmt=N0, valores=real_["real_pacotes"].tolist(), largura=10),
        Col("meta", "Viagem da meta (h)", fmt=H1, valores=real_["meta_viagem_h"].tolist(), largura=9),
        Col("real", "Viagem real: estrada (h)", fmt=H1, valores=real_["real_estrada_h"].tolist(), largura=9),
        Col("fonte", "De onde vem o tempo", "formula", largura=28,
            formula=lambda c, i: f'=XLOOKUP({c("rota")},{M("rota")},{M("fonte")},"")'),
        Col("selo", "Selo de expressa", "formula", largura=9, check=None,
            formula=lambda c, i: f'=XLOOKUP({c("rota")},{M("rota")},{M("selo")},"")'),
        Col("erro", "Meta − real (h)", "formula", H1, 9, negativo=True, formula=lambda c, i: f'={c("meta")}-{c("real")}'),
        Col("abs", "Erro sem sinal (h)", "formula", H1, 9, formula=lambda c, i: f'=ABS({c("erro")})'),
        Col("ok", "Erro até o limite?", "formula", largura=9, check=None,
            formula=lambda c, i: f'={c("abs")}<=P_ERRO_OK_H'),
        Col("p_erro", "Pedidos × erro", "formula", N0, 11, negativo=True, formula=lambda c, i: f'={c("ped")}*{c("erro")}'),
        Col("p_abs", "Pedidos × erro sem sinal", "formula", N0, 11, formula=lambda c, i: f'={c("ped")}*{c("abs")}'),
        Col("bate", "Meta igual à da aba de rotas?", "check", largura=10,
            formula=lambda c, i: f'=ABS({c("meta")}-N(XLOOKUP({c("rota")},{M("rota")},{M("viagem")},"")))<=P_TOL_REAL_H'),
    ])
    rr = Tabela(L, A_REAL, len(fontes), [
        Col("fonte", "De onde vem o tempo", "formula", largura=34, formula=lambda c, i: f"={fontes[i][0]}"),
        Col("rotas", "Rotas com real", "formula", N0, 9,
            formula=lambda c, i: f'=COUNTIFS({rx.R("fonte", False)},{c("fonte")})'),
        Col("ped", "Pedidos/dia", "formula", N0, 11,
            formula=lambda c, i: f'=SUMIFS({rx.R("ped", False)},{rx.R("fonte", False)},{c("fonte")})'),
        Col("abs", "Erro médio sem sinal (h)", "formula", H1, 10,
            formula=lambda c, i: f'=IF({c("ped")}=0,"",SUMIFS({rx.R("p_abs", False)},{rx.R("fonte", False)},{c("fonte")})/{c("ped")})'),
        Col("vies", "Viés: meta − real (h)", "formula", H1, 10, negativo=True,
            formula=lambda c, i: f'=IF({c("ped")}=0,"",SUMIFS({rx.R("p_erro", False)},{rx.R("fonte", False)},{c("fonte")})/{c("ped")})'),
        Col("dentro", "% dos pedidos com erro até o limite", "formula", PCT, 11,
            formula=lambda c, i: f'=IF({c("ped")}=0,"",SUMIFS({rx.R("ped", False)},{rx.R("fonte", False)},{c("fonte")},'
                                 f'{rx.R("ok", False)},TRUE)/{c("ped")})'),
    ], col0=1 + 14 + 1)

    # ---------------- Premissas ----------------
    L.premissas([
        ("P_MES", "Mês da rodada (rotas deste arquivo)", mes, FMT_DATA,
         "A rota da oficial só vale se o mês da rodada for igual ou depois da data 'vale a partir de'"),
        ("P_KM_EXPRESSA", "Distância mínima para ganhar o selo (km)", pr["dist_min_expressa_km"], KM,
         "Selo de expressa: rota com esta distância ou mais (menos origem 3PL e destino XPT)"),
        ("P_SEM_SELO_ORIGEM", "Origem que não ganha selo pela distância", "3PL", None, "Coluna 'Longa?'"),
        ("P_SEM_SELO_DESTINO", "Destino que não ganha selo pela distância", "XPT", None, "Coluna 'Longa?'"),
        ("P_KM_INICIO", "Trecho inicial, saída da cidade (km)", pn["km_inicio"], KM, "Fórmula por km: horas dirigindo"),
        ("P_VEL_INICIO", "Velocidade no trecho inicial (km/h)", pn["vel_inicio_kmh"], "0", "Fórmula por km: horas dirigindo"),
        ("P_VEL_ESTRADA", "Velocidade na estrada (km/h)", pn["vel_estrada_kmh"], "0", "Fórmula por km: horas dirigindo"),
        ("P_LONGA_CADA_H", "Parada longa a cada quantas horas dirigindo", pn["descanso_longo_a_cada_h"], "0",
         "Normal: descanso do motorista. Expressa: troca de motorista"),
        ("P_LONGA_NORMAL_H", "Rota normal: horas de cada parada longa (descanso)", pn["descanso_longo_h"], H1, "Fórmula normal"),
        ("P_TROCA_EXPRESSA_H", "Rota expressa: horas de cada parada longa (troca de motorista)", pe["troca_motorista_h"], H1,
         "Fórmula expressa: é a única diferença para a normal"),
        ("P_CURTA_CADA_H", "Parada curta a cada quantas horas dirigindo", pn["descanso_curto_a_cada_h"], "0", "As duas fórmulas"),
        ("P_CURTA_H", "Horas de cada parada curta", pn["descanso_curto_h"], H1, "As duas fórmulas"),
        ("P_KM_MIN", "Rota mais curta que isto usa o tempo mínimo (km)", pr["dist_min_tt_km"], "0", "Fórmula normal"),
        ("P_TT_MIN", "Tempo mínimo de viagem (h)", pr["tt_min_h"], H1, "Fórmula normal, rota muito curta"),
        ("P_ROTA_FIXA", "Rota com tempo final fixo", rota_fixa, None, "Exceção provisória (marcada [TEMP] no processo antigo)"),
        ("P_TT_FIXO", "Tempo final fixo dessa rota (h)", tt_fixo, H1, "Substitui fila + viagem"),
        ("P_ST_INATIVA", "Planilha oficial: status que tira a rota (1)", "Inativa", None, "Aba Expressas oficiais, coluna 'Ativa?'"),
        ("P_ST_EXP_INATIVA", "Planilha oficial: status que tira a rota (2)", "Expressa inativa", None, "Coluna 'Ativa?'"),
        ("P_ST_A_ATIVAR", "Planilha oficial: status que tira a rota (contém)", "Expressa a ativar", None, "Coluna 'Ativa?'"),
        ("P_NTT_ATIVA", "New TT: status que vale (1)", "ATIVA", None, "Aba New TT, coluna 'Status vale?'"),
        ("P_NTT_A_INICIAR", "New TT: status que vale (2)", "A INICIAR", None, "Aba New TT, coluna 'Status vale?'"),
        ("P_SEP_PLANILHA", "Separador de rota nas planilhas", "|", None, "Vira '>' para casar com o nome da rota na malha"),
        ("P_SEP_ROTA", "Separador de rota na malha", ">", None, "Nome da rota = origem>destino"),
        ("P_DOIS_PONTOS", "Separador de hora e minuto", ":", None, "Converte '42:30:00' em 42,5 horas"),
        ("P_DIGITOS", "Dígitos dos minutos e dos segundos", 2, "0", "Converte o texto de hora em número"),
        ("P_MIN_POR_HORA", "Minutos por hora", 60, "0", "Converte o texto de hora em número"),
        ("P_SEG_POR_HORA", "Segundos por hora", 3600, N0, "Converte o texto de hora em número (New TT)"),
        ("P_ESPACO", "Espaço (auxiliar de texto)", " ", None, "New TT: pega o destino depois do último '|'"),
        ("P_LARGURA", "Largura auxiliar de texto", 100, "0", "New TT: pega o destino depois do último '|'"),
        ("P_F_OFICIAL", "Nome da fonte: planilha oficial", "Expressa oficial", None, "Coluna 'De onde vem o tempo'"),
        ("P_F_NEWTT", "Nome da fonte: New TT", "New TT", None, "Coluna 'De onde vem o tempo'"),
        ("P_F_KM_EXP", "Nome da fonte: fórmula expressa", "Cálculo por km (expressa)", None, "Coluna 'De onde vem o tempo'"),
        ("P_F_KM", "Nome da fonte: fórmula normal", "Cálculo por km", None, "Coluna 'De onde vem o tempo'"),
        ("P_F_FIXO", "Nome da fonte: tempo fixo", "Valor fixo", None, "Coluna 'De onde vem o tempo'"),
        ("P_F_AJUSTE", "Nome da fonte: começo do ajuste manual", "Ajuste manual: ", None, "Coluna 'De onde vem o tempo'"),
        ("P_FA_OFICIAL", "Ajuste manual: foi para a oficial", "expressa oficial", None, "Coluna 'De onde vem o tempo'"),
        ("P_FA_NEWTT", "Ajuste manual: foi para a New TT", "New TT", None, "Coluna 'De onde vem o tempo'"),
        ("P_FA_KM_EXP", "Ajuste manual: foi para a fórmula expressa", "cálculo por km (expressa)", None, "Coluna 'De onde vem o tempo'"),
        ("P_FA_KM", "Ajuste manual: foi para a fórmula normal", "cálculo por km", None, "Coluna 'De onde vem o tempo'"),
        ("P_TOL_H", "Tolerância para comparar horas com a ferramenta", 0.001, "0.000", "Checks da aba Rotas - racional"),
        ("P_TOL_REAL_H", "Tolerância para comparar com a base do real (1 casa)", 0.051, "0.000",
         "Aba Real x Meta: a base do real guarda a viagem da meta com 1 casa"),
        ("P_ERRO_OK_H", "Erro aceito entre meta e real (h)", 3, H1, "Aba Real x Meta: '% dos pedidos com erro até o limite'"),
        ("P_CALC_KM", "Calculadora: distância do exemplo (km)", 1000, KM, "Aba Calculadora por km (troque por qualquer distância)"),
        ("P_CALC_INICIO", "Calculadora: 1ª distância da tabela (km)", 100, KM, "Aba Calculadora por km, tabela da direita"),
        ("P_CALC_PASSO", "Calculadora: passo da tabela (km)", 100, KM, "Aba Calculadora por km, tabela da direita"),
    ], "Fonte: malha/config/premissas.toml ([tempo_viagem] e [rotas]) e regras de malha/calculo/rotas.py e "
       "ajuste_expressas.py")

    # ---------------- escrita ----------------
    def topo(tab, descricao, fonte, confere, extras=(), congelar=2):
        L.topo(tab.aba, descricao, fonte, [tab.checks_ref()] + [t.checks_ref() for t in extras], confere)
        tab.escrever()
        for t in extras:
            t.escrever(filtro=False)
        L.ws[tab.aba].freeze_panes(L_DADOS, congelar)

    topo(res, "De onde vem o tempo de viagem das rotas do mês: quantas rotas em cada fonte, quantas têm selo e quanto "
              "volume passa. À direita, os números do selo de expressa.",
         f"Fonte: aba '{A_MODELO}' (uma linha por rota)", "A soma das fontes é igual ao total de rotas e de pedidos",
         extras=[ind])
    L.check(A_RESUMO, L_CHECK, res.pos["rotas"], f'=SUM({res.R("rotas", False)})=ROWS({M("rota")})')
    L.check(A_RESUMO, L_CHECK, res.pos["ped"], f'=ABS(SUM({res.R("ped", False)})-SUM({M("ped")}))<=P_TOL_H')
    L.check(A_RESUMO, L_CHECK, ind.pos["valor"],
            f'={ind.cel("valor", 4, False)}+{ind.cel("valor", 5, False)}+{ind.cel("valor", 6, False)}'
            f'={ind.cel("valor", 1, False)}')
    w = L.ws[A_RESUMO]
    for i, (_, _, fmt) in enumerate(indicadores):   # cada indicador com o formato dele
        w.write_formula(L_DADOS + i, ind.pos["valor"], indicadores[i][1], L.f.dado(num_format=fmt, bold=True, align="center"))

    topo(rx, "A viagem da meta bate com a viagem real? Só o tempo de estrada (sem fila), nas rotas que rodaram no mês. "
             "À direita, o erro por fonte do tempo.",
         "Source: saída da última rodada (saida/rotas_x_real.parquet; real = consulta lh_real_por_rota). "
         "Atualizar: a cada rodada",
         "A viagem da meta desta base é a mesma da aba de rotas; sem erro", extras=[rr])
    topo(m, "A conta, rota a rota: 1º planilha oficial → 2º New TT → 3º fórmula por km; selo; ajuste manual; resultado. "
            "As 4 colunas verdes '(ferramenta)' são o que a ferramenta deu; os checks comparam com a conta do Excel.",
         f"Fonte: saída da última rodada (rotas do mês) + abas '{A_OF}', '{A_NT}' e '{A_AJ}'",
         "Selo, fonte, viagem e tempo final de cada rota iguais aos da ferramenta", congelar=2)
    topo(of, "Base: planilha oficial de expressas. Colunas cinza = como a ferramenta lê cada linha (rota, tempo em "
             "horas, se está ativa e a partir de quando vale).",
         "Source: planilha oficial de expressas (197nob…), como a ferramenta leu na última rodada. Datas convertidas de "
         "texto (dd/Mmm/aa). Atualizar: a cada rodada. Owner: time de expressas",
         "Nenhuma rota válida repetida; sem erro")
    L.check(A_OF, L_CHECK, of.pos["chave"], f'=SUMPRODUCT(--(COUNTIF({of.R("chave", False)},{of.R("chave", False)})>1)'
                                            f'*({of.R("chave", False)}<>""))=0')
    topo(nt, "Base: planilha New TT. Colunas cinza = como a ferramenta lê cada linha. Rota repetida: vale a 1ª linha "
             "com status ATIVA / A INICIAR e tempo preenchido.",
         "Source: planilha New TT (1mwx37…), como a ferramenta leu na última rodada. Atualizar: a cada rodada. "
         "Owner: time de LH", "Sem erro nem negativo")
    topo(aj, "Base: lista de ajuste manual do selo (express_route_mngmt). Só muda a rota quando o selo pedido é "
             "diferente do selo pela regra.",
         "Source: planilha Inputs Rodagem, aba express_route_mngmt. Atualizar: a cada rodada. Owner: BWT",
         "Sem erro")

    # ---------------- Calculadora ----------------
    tab = Tabela(L, A_CALC, N_CALC, [
        Col("km", "Distância (km)", "formula", KM, 10,
            formula=lambda c, i: "=P_CALC_INICIO" if i == 0 else f"={ref(L_DADOS + i - 1, 6, fixa=False)}+P_CALC_PASSO"),
        Col("dirig", "Horas dirigindo", "formula", H, 10,
            formula=lambda c, i: f'=MIN({c("km")},P_KM_INICIO)/P_VEL_INICIO+MAX({c("km")}-P_KM_INICIO,0)/P_VEL_ESTRADA'),
        Col("n_longa", "Paradas longas (nº)", "formula", "0", 9, formula=lambda c, i: f'=INT({c("dirig")}/P_LONGA_CADA_H)'),
        Col("n_curta", "Paradas curtas (nº)", "formula", "0", 9, formula=lambda c, i: f'=INT({c("dirig")}/P_CURTA_CADA_H)'),
        Col("normal", "Rota normal (h)", "formula", H1, 10,
            formula=lambda c, i: f'={c("dirig")}+{c("n_longa")}*P_LONGA_NORMAL_H+{c("n_curta")}*P_CURTA_H'),
        Col("expressa", "Rota expressa (h)", "formula", H1, 10,
            formula=lambda c, i: f'={c("dirig")}+{c("n_longa")}*P_TROCA_EXPRESSA_H+{c("n_curta")}*P_CURTA_H'),
        Col("ganho", "Expressa economiza (h)", "formula", H1, 10, formula=lambda c, i: f'={c("normal")}-{c("expressa")}'),
        Col("selo", "Ganha o selo pela distância?", "formula", largura=11, check=None,
            formula=lambda c, i: f'={c("km")}>=P_KM_EXPRESSA'),
    ], col0=6)
    w, f = L.ws[A_CALC], L.f
    L.topo(A_CALC, "Calculadora da fórmula por km: o tempo de viagem de uma distância, passo a passo, na rota normal e na "
                   "expressa (troque a distância na aba Premissas). À direita, a mesma conta para várias distâncias.",
           "Fonte: aba Premissas (velocidades e paradas da ferramenta)", [faixa(L_CHECK, 1, L_CHECK, 4), tab.checks_ref()],
           "O exemplo dá o mesmo número da tabela de distâncias; a expressa nunca é mais lenta que a normal")
    w.write_row(L_CAB, 1, ["Passo", "Rota normal", "Rota expressa", "Como sai o número"], f.cabecalho(COR["cab_formula"]))
    c_ = lambda i, col: ref(L_DADOS + i, col, fixa=False)   # noqa: E731
    passos = [
        ("Distância (km)", "=P_CALC_KM", "=P_CALC_KM", KM, "Vem da aba Premissas."),
        ("1. Horas no trecho inicial", "=MIN({0},P_KM_INICIO)/P_VEL_INICIO", None, H,
         "Os primeiros km (saída da cidade) na velocidade do trecho inicial."),
        ("2. Horas na estrada", "=MAX({0}-P_KM_INICIO,0)/P_VEL_ESTRADA", None, H, "O resto da distância na velocidade de estrada."),
        ("3. Horas dirigindo = 1 + 2", "={1}+{2}", None, H, "Igual nas duas rotas."),
        ("4. Paradas longas (nº)", "=INT({3}/P_LONGA_CADA_H)", None, "0", "Uma a cada bloco completo de horas dirigindo."),
        ("5. Horas de cada parada longa", "=P_LONGA_NORMAL_H", "=P_TROCA_EXPRESSA_H", H1,
         "Normal: o motorista descansa. Expressa: troca de motorista. É a única diferença."),
        ("6. Paradas curtas (nº)", "=INT({3}/P_CURTA_CADA_H)", None, "0", "Uma a cada bloco completo de horas dirigindo."),
        ("7. Horas de cada parada curta", "=P_CURTA_H", "=P_CURTA_H", H1, "Igual nas duas rotas."),
        ("8. Tempo de viagem = 3 + 4 × 5 + 6 × 7", "={3}+{4}*{5}+{6}*{7}", None, H, "Horas dirigindo + paradas."),
    ]
    for i, (rotulo, normal, expressa, fmt, texto) in enumerate(passos):
        w.write(L_DADOS + i, 1, rotulo, f.dado())
        for col in (2, 3):
            modelo = normal if col == 2 or expressa is None else expressa
            w.write_formula(L_DADOS + i, col, modelo.format(*[c_(k, col) for k in range(len(passos))]),
                            f.dado(num_format=fmt, align="center", bold=i in (0, 8)))
        w.write(L_DADOS + i, 4, texto, f.dado())
    i = len(passos)
    w.write(L_DADOS + i, 1, "9. Horas que a expressa economiza", f.dado(bold=True))
    w.write_formula(L_DADOS + i, 2, f"={c_(8, 2)}-{c_(8, 3)}", f.dado(num_format=H, align="center", bold=True))
    w.write(L_DADOS + i, 3, "", f.dado())
    w.write(L_DADOS + i, 4, "Tempo da rota normal − tempo da rota expressa.", f.dado())
    w.write(L_DADOS + i + 1, 1, "10. Essa distância ganha o selo sozinha?", f.dado(bold=True))
    w.write_formula(L_DADOS + i + 1, 2, f"={c_(0, 2)}>=P_KM_EXPRESSA", f.dado(align="center", bold=True))
    w.write(L_DADOS + i + 1, 3, "", f.dado())
    w.write(L_DADOS + i + 1, 4, "Só pela distância (750 km ou mais). Rota na planilha oficial tem selo com qualquer distância.", f.dado())
    w.set_column(1, 1, 42)
    w.set_column(2, 3, 14)
    w.set_column(4, 4, 78)
    tab.escrever(filtro=False)
    # o exemplo tem que dar o mesmo número da tabela (quando a distância do exemplo está na tabela)
    L.check(A_CALC, L_CHECK, 2, f'=IFERROR(ABS(XLOOKUP(P_CALC_KM,{tab.R("km", False)},{tab.R("normal", False)})'
                                f'-{ref(L_DADOS + 8, 2)})<=P_TOL_H,TRUE)')
    L.check(A_CALC, L_CHECK, 3, f'={ref(L_DADOS + 8, 3)}<={ref(L_DADOS + 8, 2)}')
    L.check(A_CALC, L_CHECK, tab.pos["ganho"], f'=COUNTIF({tab.R("ganho", False)},"<0")=0')
    w.freeze_panes(L_DADOS, 0)

    # ---------------- Check e capa ----------------
    L.aba_check(nomes)
    L.leia_me(
        "Racional das rotas expressas: de onde vem o tempo de viagem de cada rota e quem ganha o selo de expressa.",
        "Pergunta: o tempo da rota expressa já vem definido? Resposta: depende da rota. Em duas fontes o tempo vem "
        "digitado em planilha; na terceira a ferramenta calcula pela distância. Este arquivo mostra a conta de cada rota.",
        [("Rotas no mês da rodada", f"={ind.cel('valor', 0)}", N0, "Todas as rotas, expressas e normais (aba Rotas - racional)."),
         ("Rotas com selo de expressa", f"={ind.cel('valor', 1)}", N0, "Selo = está na planilha oficial ou tem 750 km ou mais."),
         ("% das rotas com selo", f"={ind.cel('valor', 2)}", PCT, "Rotas com selo ÷ todas as rotas."),
         ("% dos pedidos/dia em rota com selo", f"={ind.cel('valor', 3)}", PCT, "Soma dos pedidos/dia das rotas (um pedido passa em mais de uma rota)."),
         ("Rotas com tempo da planilha oficial", f"={res.cel('rotas', 0)}", N0, "1ª opção: o tempo é copiado da planilha."),
         ("Rotas com tempo da New TT", f"={res.cel('rotas', 1)}", N0, "2ª opção: o tempo é copiado da planilha."),
         ("Rotas pela fórmula por km, expressa", f"={res.cel('rotas', 2)}", N0, "3ª opção, rota com selo: troca de motorista."),
         ("Rotas pela fórmula por km, normal", f"={res.cel('rotas', 3)}", N0, "3ª opção, rota sem selo: descanso longo."),
         ("Exemplo: horas que a expressa economiza na distância da calculadora", f"={ref(L_DADOS + 9, 2, A_CALC)}", H1,
          "Aba Calculadora por km (a distância do exemplo fica na aba Premissas)."),
         ("Checks com problema no arquivo", f"='{ABA_CHECK}'!A1", "0", "0 = todos os checks fecharam.")],
        ["Para cada rota, a ferramenta usa a primeira fonte de tempo que existir, nesta ordem: planilha oficial de "
         "expressas → New TT → fórmula por km.",
         "1º Planilha oficial: a rota precisa estar lá com tempo e o mês da rodada tem que ser igual ou depois da data "
         "'vale a partir de'. O tempo é copiado.",
         "2º New TT: a rota precisa estar lá com status ATIVA ou A INICIAR e tempo maior que zero. O tempo é copiado.",
         "Selo de expressa: a rota usa a planilha oficial OU tem 750 km ou mais (menos origem 3PL e destino XPT).",
         "3º Fórmula por km: horas dirigindo (trecho inicial + estrada) + paradas. Rota com selo usa a fórmula expressa "
         "(troca de motorista em vez do descanso longo); sem selo, a normal.",
         "Ajuste manual: se a rota está na lista express_route_mngmt e o selo pedido é diferente do da regra, o selo "
         "muda e o tempo é escolhido de novo (oficial só se pediu selo → New TT → fórmula).",
         "Tempo final da rota = fila no destino + tempo de viagem (uma rota tem tempo final fixo, na aba Premissas)."],
        nomes,
        avisos=["O selo sozinho não muda o tempo de quem está na oficial ou na New TT: nessas rotas o tempo é o digitado. "
                "O selo só muda a conta nas rotas que caem na fórmula por km.",
                "Rota com status inativo na planilha oficial ainda entra pelo histórico (data de ramp-up): veja o "
                "indicador na aba Resumo.",
                "As velocidades e paradas da fórmula são premissas herdadas do software antigo (aba Premissas).",
                "Na aba Real x Meta, a fórmula expressa é a que mais erra contra o real; ela pega poucas rotas."])
    return L.fechar()


if __name__ == "__main__":
    caminho = gerar()
    print("Gerado:", caminho)
    print(conferir_no_excel(caminho, [f"{A_RESUMO}!D{5 + i}" for i in range(9)] + [f"{A_RESUMO}!M{5 + i}" for i in range(12)]
                            + [f"{A_CALC}!C13", f"{A_CALC}!D13", f"{A_CALC}!C14"]
                            + [f"{A_REAL}!{c}{5 + i}" for i in range(4) for c in "RSTUV"]))
