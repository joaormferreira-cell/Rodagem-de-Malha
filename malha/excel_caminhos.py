"""
Arquivo separado "Rodagem de Malha <data> - Paths.xlsx": a meta de BWT de cada caminho, no padrão "Do it right"
(o mesmo do Excel principal, excel_padrao.py):
  Start here: README (resultado por mês em fórmula, índice, legenda) · Checks · Assumptions
  Output:     BWT by Month (mês e canal, conferido com a base da rodagem) · Paths (1 linha por mês × caminho)
  Model:      Blocks (quais etapas bwt_* entram em cada bloco)
  Inputs:     raw_run_totals (pedidos/dia e horas × pedidos por mês: a base do resultado do Excel principal)
Toda aba: A1 = nº de abas com FALSE, A2 = FALSE desta aba, B1 o que é, B2 fonte, linha 3 = um check por coluna,
linha 4 = cabeçalho (verde = vem da rodagem, cinza escuro = fórmula, dourado = check), dados a partir da linha 5.
Mesmo recorte da meta: SPX D2D + Fulfillment, sem CB, só caminhos com pedido.
Escrita direta com xlsxwriter: a Paths tem ~240 mil linhas (a excel_padrao.Tabela trata célula por célula) e as
premissas deste arquivo são outras.
"""
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import xlsxwriter

from .calculo.bwt import COLUNAS_OPERACIONAL
from .calculo.by_step_antiga import dados_by_step_antiga
from .excel_padrao import (COR, COR_SECAO, L_CAB, L_CHECK, L_DADOS, VALOR_PREMISSA, Formatos, cel, data_excel,
                           escrever_check, faixa, realcar_falso, topo)

ABA = {"leia_me": "README", "check": "Checks", "premissas": "Assumptions", "mes": "BWT by Month", "caminhos": "Paths",
       "blocos": "Blocks", "raw": "raw_run_totals"}
SECOES = [("Start here", ["leia_me", "check", "premissas"], None),
          ("Output - BWT target by path", ["mes", "caminhos"], "output"),
          ("Model - how the BWT of a path is split", ["blocos"], "model"),
          ("Inputs - data that comes ready from the run", ["raw"], "input")]
PERGUNTA = {
    "leia_me": "What is in this file and how to navigate it",
    "check": "Do all checks in the file pass? (A1 = 0 means all good)",
    "premissas": "Which assumptions do the formulas and checks use?",
    "mes": "What is the BWT target of each month (all, SPX D2D, Fulfillment), and does it match the run?",
    "caminhos": "What is the BWT target of each path, and where do its hours go?",
    "blocos": "Which steps of the legacy output go into each block of the Paths tab?",
    "raw": "Orders/day and hours of each month in the run's target base (same as the main file's README)",
}

PREMISSAS = [  # (chave, premissa, valor, formato, onde é usada)
    ("tolerancia", "Check tolerance (relative)", VALOR_PREMISSA["tolerancia"], "0.0E+00",
     "Checks that compare two numbers: |a − b| ≤ tolerance × MAX(1; |a|; |b|)"),
    ("horas_dia", "Hours per day", VALOR_PREMISSA["horas_dia"], "0", f"BWT (days) in {ABA['mes']} and {ABA['leia_me']}"),
    ("max_bwt_h", "Maximum BWT of a path (h)", VALOR_PREMISSA["max_bwt_h"], "#,##0",
     f"Value check of the hour columns of {ABA['caminhos']} and {ABA['mes']}"),
    ("canal_d2d", "Channel: SPX D2D", "SPX D2D", "@",
     f"{ABA['caminhos']}: allowed value of Channel · {ABA['mes']}: SPX D2D column"),
    ("canal_ff", "Channel: SPX Fulfillment", "SPX Fulfillment", "@",
     f"{ABA['caminhos']}: allowed value of Channel · {ABA['mes']}: SPX Fulfillment column"),
    ("sim", "Answer: yes", "Yes", "@", f"{ABA['caminhos']}: allowed value of SPM > SPM?"),
    ("nao", "Answer: no", "No", "@", f"{ABA['caminhos']}: allowed value of SPM > SPM?"),
    ("separador", "Separator between the stations of a path", ">", "@",
     f"{ABA['caminhos']}: every path starts with its Origin followed by this separator"),
]
VALOR = {chave: valor for chave, _, valor, _, _ in PREMISSAS}


def ref(chave):
    i = [p[0] for p in PREMISSAS].index(chave)
    return f"'{ABA['premissas']}'!$C${L_DADOS + 1 + i}"


# blocos do caminho do pacote → etapas bwt_* (juntos = COLUNAS_OPERACIONAL, a soma que dá o bwt_total_hours)
BLOCOS = [
    ("Seller + first mile (h)", ["bwt_apt_paid_to_dropoff", "bwt_dropoff_to_pickup", "bwt_pickup_to_received"]),
    ("FMH / FBS (h)", ["bwt_fbs_processing", "bwt_fmh_received_to_packed", "bwt_fmh_packed_to_transporting"]),
    ("SOCs (h)", [f"bwt_soc{i}_{e}" for i in range(1, 5) for e in ("received_to_packed", "packed_to_transporting")]),
    ("Linehaul (h)", ["bwt_lh_fmh_to_soc", "bwt_lh_fbs_to_soc", "bwt_lh_fmh_to_lmh_arrived", "bwt_lh_fbs_to_lmh_arrived",
                      "bwt_lh_soc1_to_soc2", "bwt_lh_soc2_to_soc3", "bwt_lh_soc3_to_soc4", "bwt_lh_soc_to_lmh",
                      "bwt_lh_soc_to_xpt_arrived", "bwt_lmh_transporting_to_xpt_arrived"]),
    ("Hub / XPT (h)", ["bwt_lh_xpt_arrived_to_xpt_received", "bwt_lh_arrived_to_transported",
                       "bwt_lh_transported_to_lmh_received", "bwt_lmh_received_to_LH_xpt_or_delivering",
                       "bwt_lh_lmh_transported_to_xpt_to_delivering"]),
    ("Last mile (h)", ["bwt_hub_delivering_to_1st_attempt", "bwt_xpt_delivering_to_1st_attempt"]),
]
assert sorted(c for _, cols in BLOCOS for c in cols) == sorted(COLUNAS_OPERACIONAL), \
    "os blocos têm que cobrir todas as etapas do BWT, uma vez só"
ETAPA = {
    "bwt_apt_paid_to_dropoff": "Seller: paid → handed over (drop-off or pickup)",
    "bwt_dropoff_to_pickup": "First mile: drop-off → pickup",
    "bwt_pickup_to_received": "First mile: pickup → received at the FMH or SOC",
    "bwt_fbs_processing": "FBS: processing",
    "bwt_fmh_received_to_packed": "FMH: received → packed",
    "bwt_fmh_packed_to_transporting": "FMH: packed → leaving",
    **{f"bwt_soc{i}_received_to_packed": f"SOC{i}: received → packed" for i in range(1, 5)},
    **{f"bwt_soc{i}_packed_to_transporting": f"SOC{i}: packed → leaving" for i in range(1, 5)},
    "bwt_lh_fmh_to_soc": "Trip FMH → SOC1", "bwt_lh_fbs_to_soc": "Trip FBS → SOC1",
    "bwt_lh_fmh_to_lmh_arrived": "Trip FMH → hub (path with no SOC)",
    "bwt_lh_fbs_to_lmh_arrived": "Trip FBS → hub (path with no SOC)",
    "bwt_lh_soc1_to_soc2": "Trip SOC1 → SOC2", "bwt_lh_soc2_to_soc3": "Trip SOC2 → SOC3",
    "bwt_lh_soc3_to_soc4": "Trip SOC3 → SOC4", "bwt_lh_soc_to_lmh": "Trip last SOC → hub",
    "bwt_lh_soc_to_xpt_arrived": "Trip last SOC → XPT (path with no hub)",
    "bwt_lmh_transporting_to_xpt_arrived": "Trip hub → XPT",
    "bwt_lh_xpt_arrived_to_xpt_received": "XPT: arrived → received",
    "bwt_lh_arrived_to_transported": "Hub: arrived → unloaded",
    "bwt_lh_transported_to_lmh_received": "Hub: unloaded → received",
    "bwt_lmh_received_to_LH_xpt_or_delivering": "Hub: received → leaving to the XPT or to delivery",
    "bwt_lh_lmh_transported_to_xpt_to_delivering": "XPT: received → leaving to delivery",
    "bwt_hub_delivering_to_1st_attempt": "Delivery by the hub: out for delivery → 1st attempt",
    "bwt_xpt_delivering_to_1st_attempt": "Delivery by the XPT: out for delivery → 1st attempt",
}

# Paths: (título, campo, largura, tipo); tipo: data | texto | input (número da rodagem) | formula
COLUNAS = ([("Month", "mes", 9, "data"), ("Channel", "canal", 15, "texto"), ("SPM > SPM?", "spm", 8, "texto"),
            ("Origin", "origem", 11, "texto"), ("Path", "caminho", 44, "texto"),
            ("Orders/day", "pedidos", 11, "input"), ("BWT (h)", "bwt", 9, "formula")]
           + [(titulo, f"b{k}", 10, "input") for k, (titulo, _) in enumerate(BLOCOS)]
           + [("Destination state", "estado", 11, "texto"), ("Destination region", "regiao", 13, "texto")])
COL = {campo: 1 + j for j, (_, campo, _, _) in enumerate(COLUNAS)}
COL_B0, COL_BN = COL["b0"], COL[f"b{len(BLOCOS) - 1}"]


def _num(s):
    return pd.to_numeric(s, errors="coerce").fillna(0.0)


def _perto(a, b):
    return abs(a - b) <= VALOR["tolerancia"] * max(1.0, abs(a), abs(b))


def _serial(mes):
    """Mês como número de data do Excel (valor guardado de uma fórmula que devolve data)."""
    return (data_excel(mes) - datetime(1899, 12, 30)).days


# ---------------- dados ----------------
def _caminhos(caminhos):
    """Uma linha por mês × caminho (recorte da meta, pedidos > 0), maiores primeiro; + horas × pedidos por etapa."""
    c = caminhos
    filtro = ((_num(c["spx_flag"]) == 1) | (_num(c["fbs_flag"]) == 1)) & (_num(c["cb_flag"]) != 1) & (_num(c["ADO"]) > 0)
    c = c[filtro]
    d = pd.DataFrame({
        "mes": c["period_start"].astype(str).str[:10],
        "canal": np.where(_num(c["fbs_flag"]) == 1, VALOR["canal_ff"], VALOR["canal_d2d"]),
        "spm": np.where((c["origin_spm"] == "SPM") & (c["dest_spm"] == "SPM"), VALOR["sim"], VALOR["nao"]),
        "origem": c["ORIGIN"].fillna("").astype(str), "caminho": c["E2E Path"].fillna("").astype(str),
        "estado": c["estado"].fillna("").astype(str).replace("nan", ""),
        "regiao": c["regional"].fillna("").astype(str).replace("nan", ""),
        "pedidos": _num(c["ADO"]), "total": _num(c["bwt_total_hours"]),
    })
    for k, (_, cols) in enumerate(BLOCOS):
        d[f"b{k}"] = sum(_num(c[col]) for col in cols).to_numpy()
    d["bwt"] = d[[f"b{k}" for k in range(len(BLOCOS))]].sum(axis=1)
    assert np.allclose(d["bwt"], d["total"], atol=1e-6), "soma dos blocos ≠ bwt_total_hours"
    assert not d.duplicated(["mes", "caminho"]).any(), "caminho repetido no mesmo mês"
    etapas = {col: float((_num(c[col]) * _num(c["ADO"])).sum()) for _, cols in BLOCOS for col in cols}
    return d.sort_values(["mes", "pedidos"], ascending=[True, False]).reset_index(drop=True), etapas


# ---------------- escrita ----------------
def _cabecalho(ws, f, colunas, checks):
    """colunas: [(título, largura, tipo)]; checks: {coluna: (fórmula, valor)} da linha 3."""
    for j, (titulo, largura, tipo) in enumerate(colunas):
        col = 1 + j
        cor = {"formula": COR["cab_formula"], "check": COR["cab_check"]}.get(tipo, COR["cab_input"])
        ws.write(L_CAB, col, titulo, f.cabecalho(cor, centro=tipo in ("input", "formula", "check")))
        ws.set_column(col, col, largura)
        if col in checks:
            texto, ok = checks[col]
            ws.write_formula(L_CHECK, col, texto, f.check(), bool(ok))
    ws.set_row(L_CAB, 30)
    realcar_falso(ws, f, L_CHECK, 1, L_CHECK, len(colunas))


class _Aba:
    def __init__(self, chave, o_que_confere):
        self.chave, self.nome, self.o_que_confere = chave, ABA[chave], o_que_confere
        self.checks = {}

    @property
    def n_falso(self):
        return sum(not ok for _, ok in self.checks.values())

    def _topo(self, ws, f, mestre, descricao, fonte, ncol, cor):
        topo(ws, f, mestre, descricao, fonte, self.n_falso, faixa(L_CHECK, 1, L_CHECK, ncol), cor)


class Raw(_Aba):
    COLS = [("Month", 10, "data"), ("Orders/day", 14, "input"), ("Hours x orders/day", 18, "input")]

    def __init__(self, caminhos):
        super().__init__("raw", "Months are unique; orders/day > 0; hours ≥ 0")
        t = dados_by_step_antiga(caminhos)   # a mesma base do resultado (README) do Excel principal
        self.meses = list(t["meses"])
        self.pedidos = [float(t["total_pedidos"][m]) for m in self.meses]
        self.horas = [float(t["total_horas"][m]) for m in self.meses]
        self.n = len(self.meses)
        R = self.rng
        self.checks = {
            1: (f"=AND(COUNTBLANK({R(1)})=0,SUMPRODUCT(--(COUNTIF({R(1)},{R(1)})>1))=0)",
                len(set(self.meses)) == self.n),
            2: (f'=AND(SUMPRODUCT(--ISERROR({R(2)}))=0,COUNTIF({R(2)},"<=0")=0)', all(p > 0 for p in self.pedidos)),
            3: (f'=AND(SUMPRODUCT(--ISERROR({R(3)}))=0,COUNTIF({R(3)},"<0")=0)', all(h >= 0 for h in self.horas)),
        }

    def rng(self, col, aba=False):
        return faixa(L_DADOS, col, L_DADOS + max(self.n, 1) - 1, col, self.nome if aba else None)

    def escrever(self, livro, f, mestre):
        ws = livro.add_worksheet(self.nome)
        self._topo(ws, f, mestre,
                   "Run's target base by month: orders/day and hours x orders/day of all paths (SPX D2D + Fulfillment, "
                   "no CB). Same numbers as the 'TOTAL paths' rows (BR - BR) of raw_legacy_steps in the main file.",
                   "Source: Rodagem de Malha 2.0 (BWT by path)", len(self.COLS), COR["aba_input"])
        _cabecalho(ws, f, self.COLS, self.checks)
        for i, m in enumerate(self.meses):
            ws.write_datetime(L_DADOS + i, 1, data_excel(m), f.dado(num_format="mmm/yy", align="left"))
            ws.write_number(L_DADOS + i, 2, self.pedidos[i], f.dado(sep=True, num_format="#,##0"))
            ws.write_number(L_DADOS + i, 3, self.horas[i], f.dado(num_format="#,##0"))
        ws.freeze_panes(L_DADOS, 0)


class Caminhos(_Aba):
    def __init__(self, caminhos, raw):
        super().__init__("caminhos", "Every column passes; orders/day and orders-weighted BWT add up to "
                                     f"{ABA['raw']}")
        self.df, self.etapas = _caminhos(caminhos)
        self.n = len(self.df)
        self.ultima = L_DADOS + max(self.n, 1) - 1
        d, R = self.df, self.rng
        rm, rp, rh = raw.rng(1, True), raw.rng(2, True), raw.rng(3, True)
        T, MX, SEP = ref("tolerancia"), ref("max_bwt_h"), ref("separador")
        sem_erro = "SUMPRODUCT(--ISERROR({r}))=0"
        horas_ok = lambda r: f'{sem_erro.format(r=r)},COUNTIF({r},"<0")=0,COUNTIF({r},">"&{MX})=0'
        ped, hor = float(d["pedidos"].sum()), float((d["pedidos"] * d["bwt"]).sum())
        ped_raw, hor_raw = sum(raw.pedidos), sum(raw.horas)
        P, B = R("pedidos"), R("bwt")
        sep = VALOR["separador"]
        self.checks = {
            COL["mes"]: (f"=AND(COUNTBLANK({R('mes')})=0,SUMPRODUCT(--(COUNTIF({rm},{R('mes')})=0))=0)",
                         set(d["mes"]) <= set(raw.meses)),
            COL["canal"]: (f"=COUNTIF({R('canal')},{ref('canal_d2d')})+COUNTIF({R('canal')},{ref('canal_ff')})"
                           f"=ROWS({R('canal')})", d["canal"].isin([VALOR["canal_d2d"], VALOR["canal_ff"]]).all()),
            COL["spm"]: (f"=COUNTIF({R('spm')},{ref('sim')})+COUNTIF({R('spm')},{ref('nao')})=ROWS({R('spm')})",
                         d["spm"].isin([VALOR["sim"], VALOR["nao"]]).all()),
            COL["origem"]: (f"=COUNTBLANK({R('origem')})=0", (d["origem"] != "").all()),
            COL["caminho"]: (f"=AND(COUNTBLANK({R('caminho')})=0,SUMPRODUCT(--(LEFT({R('caminho')},"
                             f"LEN({R('origem')})+LEN({SEP}))<>{R('origem')}&{SEP}))=0)",
                             all(p.startswith(o + sep) for p, o in zip(d["caminho"], d["origem"]))),
            COL["pedidos"]: (f'=AND({sem_erro.format(r=P)},COUNTIF({P},"<=0")=0,'
                             f"ABS(SUM({P})-SUM({rp}))<={T}*MAX(1,ABS(SUM({P})),ABS(SUM({rp}))))",
                             (d["pedidos"] > 0).all() and _perto(ped, ped_raw)),
            COL["bwt"]: (f'=AND({horas_ok(B)},COUNTIF({B},"<=0")=0,'
                         f"ABS(SUMPRODUCT({P},{B})-SUM({rh}))<={T}*MAX(1,ABS(SUMPRODUCT({P},{B})),ABS(SUM({rh}))))",
                         bool(((d["bwt"] > 0) & (d["bwt"] <= VALOR["max_bwt_h"])).all()) and _perto(hor, hor_raw)),
            COL["estado"]: (f"=COUNTBLANK({R('estado')})=0", (d["estado"] != "").all()),
            COL["regiao"]: (f"=COUNTBLANK({R('regiao')})=0", (d["regiao"] != "").all()),
        }
        for k in range(len(BLOCOS)):
            r = R(f"b{k}")
            self.checks[COL[f"b{k}"]] = (f"=AND({horas_ok(r)})",
                                         bool(((d[f"b{k}"] >= 0) & (d[f"b{k}"] <= VALOR["max_bwt_h"])).all()))
        self.sem_estado = sorted(set(d.loc[d["estado"] == "", "caminho"].str.split(sep).str[-1]))

    def rng(self, campo, aba=False):
        return faixa(L_DADOS, COL[campo], self.ultima, COL[campo], self.nome if aba else None)

    def cabecalho_blocos(self):
        return faixa(L_CAB, COL_B0, L_CAB, COL_BN, self.nome)

    def faixa_blocos(self):
        return faixa(L_DADOS, COL_B0, self.ultima, COL_BN, self.nome)

    def escrever(self, livro, f, mestre):
        ws = livro.add_worksheet(self.nome)
        aviso = (f" Destination without a state in the station list: {', '.join(self.sem_estado)}."
                 if self.sem_estado else "")
        self._topo(ws, f, mestre,
                   "BWT target of each path: one row per month x path (SPX D2D + Fulfillment, no CB), biggest paths "
                   "first. BWT (h) = sum of the 6 blocks (tab Blocks shows the steps of each block). Use the filters "
                   "in row 4 (Month, Origin, Path...).",
                   "Source: Rodagem de Malha 2.0 (BWT by path). Linehaul = trip time of each route, with the queue at "
                   "the arriving station. Destination state/region: from the XPT or hub, as in the run." + aviso,
                   len(COLUNAS), COR_SECAO["output"])
        _cabecalho(ws, f, [(t, l, tipo) for t, _, l, tipo in COLUNAS], self.checks)
        f_txt, f_txt_sep = f.dado(), f.dado(sep=True)
        f_mes = f.dado(num_format="mmm/yy", align="left")
        f_ped = f.dado(sep=True, num_format="#,##0.0")
        f_bwt = f.dado(num_format="0.0", bold=True)
        f_h, f_h_sep = f.dado(num_format="0.0"), f.dado(sep=True, num_format="0.0")
        meses = {m: data_excel(m) for m in self.df["mes"].unique()}
        textos = [(COL[c], c, f_txt_sep if c == "estado" else f_txt)
                  for _, c, _, tipo in COLUNAS if tipo == "texto"]
        for i, linha in enumerate(self.df.itertuples(index=False)):
            r = L_DADOS + i
            ws.write_datetime(r, COL["mes"], meses[linha.mes], f_mes)
            for col, campo, fmt in textos:
                ws.write_string(r, col, getattr(linha, campo), fmt)
            ws.write_number(r, COL["pedidos"], linha.pedidos, f_ped)
            ws.write_formula(r, COL["bwt"], f"=SUM({faixa(r, COL_B0, r, COL_BN, fixa=False)})", f_bwt, linha.bwt)
            for k in range(len(BLOCOS)):
                ws.write_number(r, COL[f"b{k}"], getattr(linha, f"b{k}"), f_h_sep if k == 0 else f_h)
        if self.n:
            ws.autofilter(L_CAB, 1, self.ultima, len(COLUNAS))
        ws.freeze_panes(L_DADOS, COL["pedidos"])   # rolando para a direita, mês e caminho ficam na tela


class Mes(_Aba):
    COLS = [("Month", 10, "formula"), ("Paths", 10, "formula"), ("Orders/day", 13, "formula"),
            ("BWT (h)", 10, "formula"), ("BWT (days)", 10, "formula"), ("SPX D2D BWT (h)", 11, "formula"),
            ("SPX Fulfillment BWT (h)", 12, "formula"), ("Run orders/day", 13, "formula"),
            ("Run BWT (h)", 10, "formula"), ("Same as run?", 10, "check")]

    def __init__(self, cam, raw):
        super().__init__("mes", f"Every month of {ABA['raw']} is here, every path is counted, and orders/day and BWT "
                                "match the run")
        self.cam, self.raw, self.n = cam, raw, raw.n
        d, hd, mx = cam.df, VALOR["horas_dia"], VALOR["max_bwt_h"]
        self.linhas = []
        for i, m in enumerate(raw.meses):
            g = d[d["mes"] == m]
            ped = float(g["pedidos"].sum())
            bwt = float((g["pedidos"] * g["bwt"]).sum() / ped) if ped else ""
            canal = {}
            for chave in ("canal_d2d", "canal_ff"):
                h = g[g["canal"] == VALOR[chave]]
                canal[chave] = float((h["pedidos"] * h["bwt"]).sum() / h["pedidos"].sum()) if len(h) else ""
            run_bwt = raw.horas[i] / raw.pedidos[i] if raw.pedidos[i] else ""
            igual = _perto(ped, raw.pedidos[i]) and bwt != "" and run_bwt != "" and _perto(bwt, run_bwt)
            self.linhas.append({"mes": m, "n": len(g), "ped": ped, "bwt": bwt, "dias": bwt / hd if bwt != "" else "",
                                "d2d": canal["canal_d2d"], "ff": canal["canal_ff"], "run_ped": raw.pedidos[i],
                                "run_bwt": run_bwt, "igual": igual})
        R, L = self.rng, self.linhas
        num = lambda campo: [x[campo] for x in L if x[campo] != ""]
        sem_erro = "SUMPRODUCT(--ISERROR({r}))=0"
        horas = lambda r, teto: f'=AND({sem_erro.format(r=r)},COUNTIF({r},"<0")=0,COUNTIF({r},">"&{teto})=0)'
        self.checks = {
            1: (f"=AND(COUNTBLANK({R(1)})=0,ROWS({R(1)})=COUNT({raw.rng(1, True)}))", self.n == len(raw.meses)),
            2: (f"=AND({sem_erro.format(r=R(2))},SUM({R(2)})=ROWS({cam.rng('mes', True)}))",
                sum(x["n"] for x in L) == cam.n),
            3: (f'=AND({sem_erro.format(r=R(3))},COUNTIF({R(3)},"<=0")=0)', all(v > 0 for v in num("ped"))),
            4: (horas(R(4), ref("max_bwt_h")), all(0 <= v <= mx for v in num("bwt"))),
            5: (horas(R(5), f"{ref('max_bwt_h')}/{ref('horas_dia')}"), all(0 <= v <= mx / hd for v in num("dias"))),
            6: (horas(R(6), ref("max_bwt_h")), all(0 <= v <= mx for v in num("d2d"))),
            7: (horas(R(7), ref("max_bwt_h")), all(0 <= v <= mx for v in num("ff"))),
            8: (f'=AND({sem_erro.format(r=R(8))},COUNTIF({R(8)},"<=0")=0)', all(v > 0 for v in num("run_ped"))),
            9: (horas(R(9), ref("max_bwt_h")), all(0 <= v <= mx for v in num("run_bwt"))),
            10: (f"=COUNTIF({R(10)},FALSE)=0", all(x["igual"] for x in L)),
        }

    def rng(self, col, aba=False):
        return faixa(L_DADOS, col, L_DADOS + max(self.n, 1) - 1, col, self.nome if aba else None)

    def escrever(self, livro, f, mestre):
        ws = livro.add_worksheet(self.nome)
        self._topo(ws, f, mestre,
                   f"BWT target by month, calculated from the {ABA['caminhos']} tab (orders-weighted average of the "
                   f"paths), all channels and by channel. Run columns: the same numbers in the run's base "
                   f"({ABA['raw']}); 'Same as run?' = TRUE when both match.",
                   f"Source: tabs {ABA['caminhos']} and {ABA['raw']} (formulas)", len(self.COLS), COR_SECAO["output"])
        _cabecalho(ws, f, self.COLS, self.checks)
        c = self.cam
        M, O, B, C = (c.rng(k, True) for k in ("mes", "pedidos", "bwt", "canal"))
        rm, rp, rh = (self.raw.rng(k, True) for k in (1, 2, 3))
        T = ref("tolerancia")
        for i, x in enumerate(self.linhas):
            r = L_DADOS + i
            m, d_ = cel(r, 1), lambda col: cel(r, col)
            por_canal = lambda chave: (f"=IFERROR(SUMPRODUCT(({M}={m})*({C}={ref(chave)})*{O}*{B})"
                                       f"/SUMIFS({O},{M},{m},{C},{ref(chave)}),\"\")")
            formulas = [
                (f"='{self.raw.nome}'!{cel(r, 1)}", data_excel(x["mes"]), f.dado(num_format="mmm/yy", align="left")),
                (f"=COUNTIF({M},{m})", x["n"], f.dado(sep=True, num_format="#,##0")),
                (f"=SUMIFS({O},{M},{m})", x["ped"], f.dado(num_format="#,##0")),
                (f'=IF({d_(3)}=0,"",SUMPRODUCT(({M}={m})*{O}*{B})/{d_(3)})', x["bwt"],
                 f.dado(num_format="0.00", bold=True)),
                (f'=IF({d_(4)}="","",{d_(4)}/{ref("horas_dia")})', x["dias"], f.dado(num_format="0.00")),
                (por_canal("canal_d2d"), x["d2d"], f.dado(num_format="0.00")),
                (por_canal("canal_ff"), x["ff"], f.dado(num_format="0.00")),
                (f"=SUMIFS({rp},{rm},{m})", x["run_ped"], f.dado(sep=True, num_format="#,##0")),
                (f'=IF({d_(8)}=0,"",SUMIFS({rh},{rm},{m})/{d_(8)})', x["run_bwt"], f.dado(num_format="0.00")),
                (f"=AND(ABS({d_(3)}-{d_(8)})<={T}*MAX(1,ABS({d_(3)}),ABS({d_(8)})),"
                 f"ABS({d_(4)}-{d_(9)})<={T}*MAX(1,ABS({d_(4)}),ABS({d_(9)})))", x["igual"],
                 f.dado(sep=True, italic=True, font_color=COR["check"], align="center")),
            ]
            for j, (formula, valor, fmt) in enumerate(formulas):
                if j == 0:
                    ws.write_formula(r, 1, formula, fmt, _serial(x["mes"]))
                else:
                    ws.write_formula(r, 1 + j, formula, fmt, valor)
        realcar_falso(ws, f, L_DADOS, 10, L_DADOS + max(self.n, 1) - 1, 10)
        ws.freeze_panes(L_DADOS, 2)


class Blocos(_Aba):
    COLS = [("Block", 22, "texto"), ("Step (legacy output column)", 42, "texto"), ("What it is", 50, "texto"),
            ("Hours x orders/day (all months)", 18, "input"), ("Block adds up in Paths?", 12, "check")]

    def __init__(self, cam):
        super().__init__("blocos", f"Every block is a column of {ABA['caminhos']}, each step once, and the hours "
                                   f"of the steps add up to the blocks of {ABA['caminhos']}")
        self.cam = cam
        self.linhas = [(titulo, col, ETAPA[col], cam.etapas[col]) for titulo, cols in BLOCOS for col in cols]
        self.n = len(self.linhas)
        d = cam.df
        por_bloco = {titulo: sum(cam.etapas[c] for c in cols) for titulo, cols in BLOCOS}
        no_paths = {titulo: float((d["pedidos"] * d[f"b{k}"]).sum()) for k, (titulo, _) in enumerate(BLOCOS)}
        self.ok_linha = [_perto(por_bloco[b], no_paths[b]) for b, *_ in self.linhas]
        R, P, B = self.rng, cam.rng("pedidos", True), cam.rng("bwt", True)
        T = ref("tolerancia")
        total = sum(cam.etapas.values())
        total_paths = float((d["pedidos"] * d["bwt"]).sum())
        self.checks = {
            1: (f"=SUMPRODUCT(--(COUNTIF({cam.cabecalho_blocos()},{R(1)})=0))=0", True),
            2: (f"=AND(COUNTBLANK({R(2)})=0,SUMPRODUCT(--(COUNTIF({R(2)},{R(2)})>1))=0)",
                len({x[1] for x in self.linhas}) == self.n),
            3: (f"=COUNTBLANK({R(3)})=0", all(x[2] for x in self.linhas)),
            4: (f'=AND(SUMPRODUCT(--ISERROR({R(4)}))=0,COUNTIF({R(4)},"<0")=0,'
                f"ABS(SUM({R(4)})-SUMPRODUCT({P},{B}))<={T}*MAX(1,ABS(SUM({R(4)})),ABS(SUMPRODUCT({P},{B}))))",
                all(x[3] >= 0 for x in self.linhas) and _perto(total, total_paths)),
            5: (f"=COUNTIF({R(5)},FALSE)=0", all(self.ok_linha)),
        }

    def rng(self, col):
        return faixa(L_DADOS, col, L_DADOS + max(self.n, 1) - 1, col)

    def escrever(self, livro, f, mestre):
        ws = livro.add_worksheet(self.nome)
        self._topo(ws, f, mestre,
                   f"Which steps of the legacy output (bwt_* columns of the CSV) go into each block of the "
                   f"{ABA['caminhos']} tab. Hours x orders/day = sum over all paths and months; 'Block adds up in "
                   f"Paths?' = the steps of the block give the same hours as the block column of {ABA['caminhos']}.",
                   "Source: Rodagem de Malha 2.0 (BWT by path, malha/calculo/bwt.py)", len(self.COLS), None)
        _cabecalho(ws, f, self.COLS, self.checks)
        cam, T = self.cam, ref("tolerancia")
        P, cab, blocos = cam.rng("pedidos", True), cam.cabecalho_blocos(), cam.faixa_blocos()
        anterior = None
        for i, (bloco, etapa, texto, horas) in enumerate(self.linhas):
            r = L_DADOS + i
            novo = bloco != anterior
            ws.write_string(r, 1, bloco, f.dado(bold=novo))
            ws.write_string(r, 2, etapa, f.dado())
            ws.write_string(r, 3, texto, f.dado())
            ws.write_number(r, 4, horas, f.dado(sep=True, num_format="#,##0"))
            soma = f"SUMIF({self.rng(1)},{cel(r, 1)},{self.rng(4)})"
            no_paths = f"SUMPRODUCT({P},INDEX({blocos},0,MATCH({cel(r, 1)},{cab},0)))"
            ws.write_formula(r, 5, f"=ABS({soma}-{no_paths})<={T}*MAX(1,ABS({soma}),ABS({no_paths}))",
                             f.dado(sep=True, italic=True, font_color=COR["check"], align="center"), self.ok_linha[i])
            anterior = bloco
        realcar_falso(ws, f, L_DADOS, 5, L_DADOS + max(self.n, 1) - 1, 5)
        ws.freeze_panes(L_DADOS, 0)


def _premissas(livro, f, mestre):
    ws = livro.add_worksheet(ABA["premissas"])
    n = len(PREMISSAS)
    topo(ws, f, mestre, "Assumptions used by the formulas and checks in this file (changing a value here changes "
                        "every calculation).", "Source: Rodagem de Malha 2.0 (tool default values)", 0,
         faixa(L_CHECK, 1, L_CHECK, 3), COR["aba_premissa"])
    R = lambda col: faixa(L_DADOS, col, L_DADOS + n - 1, col)
    ws.write_formula(L_CHECK, 1, f"=AND(COUNTBLANK({R(1)})=0,SUMPRODUCT(--(COUNTIF({R(1)},{R(1)})>1))=0)", f.check(),
                     len({p[1] for p in PREMISSAS}) == n)
    ws.write_formula(L_CHECK, 2, f"=COUNTBLANK({R(2)})=0", f.check(), True)
    ws.write_formula(L_CHECK, 3, f"=COUNTBLANK({R(3)})=0", f.check(), all(p[4] for p in PREMISSAS))
    realcar_falso(ws, f, L_CHECK, 1, L_CHECK, 3)
    ws.write_row(L_CAB, 1, ["Assumption", "Value", "Where it is used"], f.cabecalho(COR["cab_premissa"]))
    caixa = {"border": 1, "border_color": COR["separador"], "align": "center"}   # valor que se pode mudar: caixa
    for i, (_, nome, valor, fmt, uso) in enumerate(PREMISSAS):
        ws.write(L_DADOS + i, 1, nome, f.dado())
        if isinstance(valor, str):
            ws.write_string(L_DADOS + i, 2, valor, f(**caixa))
        else:
            ws.write_number(L_DADOS + i, 2, valor, f(num_format=fmt, **caixa))
        ws.write(L_DADOS + i, 3, uso, f.dado(italic=True))
    ws.set_column(1, 1, 40)
    ws.set_column(2, 2, 16)
    ws.set_column(3, 3, 90)
    ws.freeze_panes(L_DADOS, 0)


def _readme(livro, f, mestre, mes, principal):
    ws = livro.add_worksheet(ABA["leia_me"])
    meses = mes.raw.meses
    periodo = f"{data_excel(meses[0]):%m/%Y} to {data_excel(meses[-1]):%m/%Y}" if meses else "-"
    topo(ws, f, mestre, "", f"Generated on {datetime.now():%d/%m/%Y %H:%M} · months {periodo}", 0, None)
    ws.write(0, 1, "Network Run 2.0 (Rodagem de Malha): BWT target by path", f(bold=True, font_size=14))
    ws.write(2, 1, "Checks with FALSE in the file (0 = all good)", f(bold=True))
    ws.write_formula(2, 2, f"='{ABA['check']}'!A1", f(bold=True, align="left"), mestre)

    lin = 4
    ws.write(lin, 1, "1. Result: BWT target by month (Brazil, SPX D2D + Fulfillment, sum of all paths)",
             f(bold=True, font_size=12))
    lin += 1
    ws.write(lin, 1, "Month", f.cabecalho(COR["cab_formula"]))
    ws.write_row(lin, 2, ["Paths", "Orders/day", "BWT target (h)", "BWT target (days)"],
                 f.cabecalho(COR["cab_formula"], centro=True))
    fmts = [f.dado(num_format="mmm/yy", align="left"), f.dado(sep=True, num_format="#,##0"),
            f.dado(num_format="#,##0"), f.dado(num_format="#,##0.00", bold=True), f.dado(num_format="#,##0.00")]
    for i, x in enumerate(mes.linhas):
        lin += 1
        valores = [_serial(x["mes"]), x["n"], x["ped"], x["bwt"], x["dias"]]
        for j, valor in enumerate(valores):   # colunas Month, Paths, Orders/day, BWT (h), BWT (days) da BWT by Month
            ws.write_formula(lin, 1 + j, f"='{mes.nome}'!{cel(L_DADOS + i, 1 + j)}", fmts[j], valor)

    lin += 3
    ws.write(lin, 1, "2. Index: click the tab name to open it", f(bold=True, font_size=12))
    lin += 1
    ws.write_row(lin, 1, ["Section", "Tab", "Question it answers"], f.cabecalho(COR["cab_formula"]))
    for descricao, chaves, _ in SECOES:
        for i, chave in enumerate(chaves):
            lin += 1
            ws.write(lin, 1, descricao if i == 0 else "", f.dado(bold=True))
            ws.write_url(lin, 2, f"internal:'{ABA[chave]}'!A1", f.dado(underline=1), string=ABA[chave])
            ws.write(lin, 3, PERGUNTA[chave], f.dado())

    lin += 3
    ws.write(lin, 1, "3. Color code: color goes on the tab and on the header fill; text is always black",
             f(bold=True, font_size=12))
    for cor, texto in [(COR["aba_check"], "Yellow tab: Checks · yellow header: check column"),
                       (COR["aba_premissa"], "Blue tab: Assumptions (limits and tolerances used by the formulas)"),
                       (COR_SECAO["output"], "Purple tab: output (the answers)"),
                       (None, "No color tab: model (how the BWT of a path is split)"),
                       (COR["aba_input"], "Green tab: inputs (data from the run) · green header: input column"),
                       (COR["cab_formula"], "Dark grey header: column calculated by formula")]:
        lin += 1
        ws.write_blank(lin, 1, None, f(bg_color=cor) if cor else f(border=1))
        ws.write(lin, 2, texto, f())

    lin += 3
    ws.write(lin, 1, "4. How to read", f(bold=True, font_size=12))
    for texto in [f"{ABA['caminhos']}: one row per month x path, biggest paths first. To find a path, use the "
                  "filters in row 4 (e.g. Month = Nov/26 and Origin = SOC-SP8).",
                  f"BWT (h) of a path = sum of its 6 blocks. The {ABA['blocos']} tab shows which steps go into each "
                  "block. Linehaul = trip time of each route, with the queue at the arriving station.",
                  "Same scope as the BWT target of the main file: SPX D2D + Fulfillment, no CB, paths with orders. "
                  "Average = sum(hours x orders/day) / sum(orders/day).",
                  "Top of every tab: A1 = tabs with a FALSE check (Checks tab) · A2 = FALSE checks in this tab · "
                  "B1 = what the tab shows · B2 = source · row 3 = one check per column · table starts at B4.",
                  "A check shows TRUE when it passes; FALSE is shown in bold.",
                  f"Main file: '{principal}' (By Step and the other tabs). Every bwt_* step of each path: "
                  "'BWT por caminho - todos os meses.csv'."]:
        lin += 1
        ws.write(lin, 1, "·", f(align="right"))
        ws.write(lin, 2, texto, f())
    ws.set_column(1, 1, 40)
    ws.set_column(2, 2, 30)
    ws.set_column(3, 6, 16)
    ws.activate()


def gerar_excel_caminhos(resultados, arquivo_principal):
    """Arquivo '<principal> - Paths.xlsx' ao lado do Excel principal. Devolve o caminho do arquivo."""
    principal = Path(arquivo_principal)
    arquivo = principal.with_name(f"{principal.stem} - Paths.xlsx")
    caminhos = resultados["bwt_caminhos"]
    raw = Raw(caminhos)
    cam = Caminhos(caminhos, raw)
    mes = Mes(cam, raw)
    blocos = Blocos(cam)
    abas = [mes, cam, blocos, raw]   # na ordem do arquivo, depois de README, Checks e Assumptions
    linhas_check = [(ABA["premissas"], True, "All assumptions filled in")] + \
                   [(a.nome, a.n_falso == 0, a.o_que_confere) for a in abas]
    mestre = sum(not ok for _, ok, _ in linhas_check)
    with xlsxwriter.Workbook(arquivo) as livro:
        f = Formatos(livro)
        _readme(livro, f, mestre, mes, principal.name)
        escrever_check(livro, f, linhas_check, mestre)
        _premissas(livro, f, mestre)
        for a in abas:
            a.escrever(livro, f, mestre)
    return arquivo
