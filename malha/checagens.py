"""
Checagens de qualidade: conferem os INPUTS antes de calcular e os RESULTADOS depois.
Não mudam nenhum número; só dizem o que está errado ou merece atenção, em português, com exemplos.

Níveis:
  ERRO  → o resultado sairia errado ou a rodagem quebraria. A rodagem para.
  AVISO → roda, mas é ponto de atenção (ex.: estação sem meta usa a média).
  OK    → conferido, sem problema.
"""
import re

import numpy as np
import pandas as pd

from .calculo.initiatives import _rotulo
from .calculo.malha import COLUNAS_DISTANCIA
from .configuracao import fontes, premissas

ERRO, AVISO, OK = "ERROR", "WARNING", "OK"
LIMITE_LAT = (-34.5, 5.5)       # Brasil
LIMITE_LON = (-74.5, -28.5)
MAX_HORAS_ETAPA = 240           # meta de uma etapa acima de 10 dias é suspeita
MAX_BWT_TOTAL = 720             # BWT de um caminho acima de 30 dias é suspeito
_MES = re.compile(r"^\d{4}-\d{2}-01$")


class Relatorio:
    def __init__(self):
        self.linhas = []

    def add(self, fase, input_, checagem, nivel, qtd=0, exemplos=(), acao=""):
        self.linhas.append({"fase": fase, "input": input_, "checagem": checagem, "nivel": nivel,
                            "qtd": int(qtd), "exemplos": ", ".join(str(e) for e in list(exemplos)[:5]),
                            "o_que_fazer": acao})

    def conferir(self, fase, input_, checagem, problemas, nivel, acao):
        """problemas = lista/Series com o que está errado. Vazio → OK."""
        problemas = list(problemas)
        self.add(fase, input_, checagem, nivel if problemas else OK, len(problemas), problemas, acao if problemas else "")

    def tabela(self):
        return pd.DataFrame(self.linhas, columns=["fase", "input", "checagem", "nivel", "qtd", "exemplos", "o_que_fazer"])

    def tem_erro(self):
        return any(l["nivel"] == ERRO for l in self.linhas)

    def imprimir(self):
        t = self.tabela()
        n = t["nivel"].value_counts()
        print(f"\nChecagens: {n.get(OK, 0)} OK | {n.get(AVISO, 0)} aviso(s) | {n.get(ERRO, 0)} erro(s)")
        for _, l in t[t["nivel"] != OK].sort_values("nivel").iterrows():
            print(f"  [{l['nivel']}] {l['input']}: {l['checagem']} ({l['qtd']}) ex.: {l['exemplos']}")
            print(f"          → {l['o_que_fazer']}")


# ---------------- ajudantes ----------------
def _preenchido(s):
    return s.notna() & s.astype(str).str.strip().ne("")


def _nao_numerico(s):
    """Células preenchidas que não são número (ex.: '1,5', 'n/a', '#REF!')."""
    s = s.astype(str).str.strip()
    return s[_preenchido(s) & pd.to_numeric(s, errors="coerce").isna()].unique()


def _num(s):
    return pd.to_numeric(s, errors="coerce")


def _faltam_colunas(df, colunas):
    return [c for c in colunas if c not in df.columns]


# ---------------- inputs ----------------
def checar_inputs(e, rel=None):
    rel = rel or Relatorio()
    f = "inputs"

    # demanda
    d = e["demanda"]
    falta = _faltam_colunas(d, ["period_start", "origin", "destination", "path", "forecast_ado"])
    rel.conferir(f, "demand", "required columns", falta, ERRO, "Export the demand with all columns.")
    if not falta:
        rel.conferir(f, "demand", "invalid month date", d.loc[pd.to_datetime(d["period_start"], errors="coerce").isna(),
                                                                "period_start"].unique(), ERRO,
                     "period_start must be a date (YYYY-MM-DD).")
        rel.conferir(f, "demand", "orders/day (ADO) not numeric", _nao_numerico(d["forecast_ado"]), ERRO,
                     "Fix forecast_ado in the demand base.")
        ado = _num(d["forecast_ado"])
        rel.conferir(f, "demand", "negative ADO", d.loc[ado < 0, "path"].unique(), ERRO,
                     "Negative volume distorts the weighted averages.")
        zeros = int((ado == 0).sum())
        rel.add(f, "demand", "rows with ADO = 0 (for information)", AVISO if zeros else OK, zeros,
                acao=f"{zeros / len(d):.0%} of the rows have no volume: they enter the network but do not weigh on the average."
                if zeros else "")
        rel.conferir(f, "demand", "path empty or with '>>'",
                     d.loc[~d["path"].astype(str).str.fullmatch(r"[^>]+(>[^>]+)*"), "path"].unique(), ERRO,
                     "Path must be STATION>STATION>...")
        validos = d[d["destination"] != "3PL"]   # destino 3PL sai da malha
        dup = validos[validos.duplicated(["period_start", "path"], keep=False)]
        rel.conferir(f, "demand", "path repeated in the same month", dup["path"].unique(), AVISO,
                     "The same path appears twice in the month; the volume is counted twice on the routes.")

    # distâncias
    dist = e["distancias"]
    if not dist.empty:
        rel.conferir(f, "distances", "km not numeric", _nao_numerico(dist["distance_km"]), ERRO,
                     "Fix the distance in tab 0.0 Distances Available.")
        km = _num(dist["distance_km"])
        rel.conferir(f, "distances", "km zero or negative", dist.loc[km <= 0, "route"].unique(), AVISO,
                     "Leg with distance 0: the trip uses the minimum time (assumption tt_min_h), never 0h.")
        rel.conferir(f, "distances", "km above 6,000", dist.loc[km > 6000, "route"].unique(), AVISO,
                     "More than the longest road distance in Brazil; check.")

    # coordenadas
    for nome, cod, lat, lon in [("estacoes_historico", "station_code", "latitude", "longitude"),
                                ("estacoes_base", "Code", "Lat", "Lon")]:
        t = e[nome]
        if t.empty or _faltam_colunas(t, [cod, lat, lon]):
            rel.add(f, nome, "tab empty or without coordinate columns", ERRO if nome == "estacoes_historico" else AVISO,
                    acao="Without this tab, stations with no registered distance have no coordinates (ask for access).")
            continue
        la, lo = _num(t[lat]), _num(t[lon])
        fora = t.loc[la.notna() & lo.notna() & ~(la.between(*LIMITE_LAT) & lo.between(*LIMITE_LON)), cod]
        rel.conferir(f, nome, "coordinate outside Brazil (lat/lon swapped?)", fora.unique(), AVISO,
                     "Check the latitude and longitude of the station.")
        rel.conferir(f, nome, "coordinate not numeric", np.concatenate([_nao_numerico(t[lat]), _nao_numerico(t[lon])]),
                     AVISO, "Use a dot as the decimal separator.")

    # rotas: expressas, New TT, SPR, tempos de SOC, fila, aéreo
    ex = e["expressas"]
    if "Transit time atualizado" in ex.columns:
        tt = ex["Transit time atualizado"].astype(str).str.strip()
        rel.conferir(f, "express routes", "time not in HH:MM format", tt[_preenchido(tt) & ~tt.str.fullmatch(r"\d+:\d{2}(:\d{2})?")].unique(),
                     ERRO, "Transit time atualizado must be HH:MM.")
    nt = e["new_tt"]
    if "TT HRS" in nt.columns:
        tt = nt["TT HRS"].astype(str).str.strip()
        invalido = _preenchido(tt) & ~tt.str.fullmatch(r"\d+(\.\d+)?|\d+:\d{2}(:\d{2})?")
        rel.conferir(f, "new_tt", "TT in the wrong format (number or HH:MM)", tt[invalido].unique(), AVISO,
                     "Check column TT HRS.")
    spr = e["spr"]
    for col in ["carreta_cap", "truck_cap"]:
        if col in spr.columns:
            cap = _num(spr[col])
            rel.conferir(f, "spr", f"{col} zero or negative (division by zero)", spr.loc[cap <= 0, "route_code"].unique(),
                         ERRO, "Capacity 0 makes the vehicle calculation divide by zero.")
            rel.conferir(f, "spr", f"{col} not numeric", _nao_numerico(spr[col]), AVISO,
                         "Use a number without thousands separator.")
    ts = e["tempos_soc"]
    if "Loading" in ts.columns:
        rel.conferir(f, "tempos_soc", "Loading not numeric", _nao_numerico(ts["Loading"]), AVISO, "Check tab [I] 1.0.")
    datas = pd.to_datetime(d["period_start"], errors="coerce") if "period_start" in d.columns else pd.Series(dtype="datetime64[ns]")
    meses = sorted({p.strftime("%Y-%m-01") for p in datas.dropna()})
    ar = e["arrived_received"]
    if ar is not None:   # no modo real × Targets a fila é montada depois, com a fila real × fator
        rel.conferir(f, "arrived_received", "demand month with no queue at destination",
                     [m for m in meses if m not in ar.columns], AVISO,
                     "Without the month, the queue at destination is 0 for all SOCs.")
    _checar_targets(e, meses, rel, f)
    al = e["air_lh"]
    if "TT (hours)" in al.columns:
        rel.conferir(f, "air_lh", "TT not numeric", _nao_numerico(al["TT (hours)"]), AVISO, "Check tab [I] 2.")

    # metas
    for nome, m in e.get("metas", {}).items():
        if m.empty:
            rel.add(f, nome, "target tab empty", ERRO, acao="Check the tab in the targets sheet.")
            continue
        colunas_mes = [c for c in m.columns if _MES.match(str(c))]
        if nome in ("meta_3_0_1", "meta_3_0_2"):
            valores = m.get("Target Received to Transporting", pd.Series(dtype=str))
            sem_mes = [x for x in meses if x not in set(m.get("period_start", pd.Series(dtype=str)))]
        else:
            linhas = m.iloc[:1] if nome == "meta_2_0" else m   # [T] 2.0: só a 1ª linha (LT*Share) é tempo do BWT
            valores = pd.concat([linhas[c] for c in colunas_mes if c in meses]) if colunas_mes else pd.Series(dtype=str)
            sem_mes = [x for x in meses if x not in colunas_mes]
        rel.conferir(f, nome, "demand month with no target", sem_mes, ERRO, "Add the month column to the target tab.")
        rel.conferir(f, nome, "target not numeric", _nao_numerico(valores), AVISO, "Use a number with a decimal dot.")
        v = _num(valores)
        rel.conferir(f, nome, "negative target", v[v < 0].unique(), ERRO, "A time target cannot be negative.")
        rel.conferir(f, nome, f"target above {MAX_HORAS_ETAPA}h", v[v > MAX_HORAS_ETAPA].unique(), AVISO,
                     "Unlikely value for one leg; check the unit (hours).")
        if nome in ("meta_2_1", "meta_3_1"):
            vazios = sum(int((~_preenchido(m[c]) & _preenchido(m.iloc[:, 0])).sum()) for c in colunas_mes if c in meses)
            rel.add(f, nome, "empty cell (breaks the current process)", AVISO if vazios else OK, vazios,
                    acao="Fill it in; the legacy process stops with an error on this tab." if vazios else "")
    if "tempo_real_estacoes" in e and e["tempo_real_estacoes"] is None:
        rel.add(f, "tempo_real_estacoes", "actual time by station base missing (SOC age)", AVISO,
                acao="A SOC with no own target uses only the tab average, without the new SOC curve. Run "
                     "consultas/historico_3_tempo_real_por_estacao.sql and save to dados_reais/tempo_real_estacoes.csv.")
    m20 = e.get("metas", {}).get("meta_2_0")
    if m20 is not None and not m20.empty:
        rel.conferir(f, "meta_2_0", "LT*Share ≠ Target LT × Target Share", _aba_2_0_nao_fecha(m20, meses), AVISO,
                     "The rows of tab [T] 2.0 moved or the tab calculation does not close. The By Step target of M07 "
                     "uses the rows [by_step] linha_target_lt / linha_target_share of premissas.toml.")
    return rel


def modo_targets():
    return premissas().get("targets", {}).get("fonte_tempos", "metas_areas") == "real_x_targets"


def _checar_targets(e, meses, rel, f):
    """Modo real × Targets: a Targets foi lida, tem o mês-base, e o real de cada base tem esse mesmo mês."""
    if not modo_targets():
        return
    t, base = e.get("targets"), e.get("targets_mes_base")
    lida = t is not None and not t.empty
    rel.add(f, "BWT Targets", "Target tab of BWT Targets read", OK if lida else ERRO,
            acao="" if lida else "Add the 'BWT Targets' tab to Inputs Rodagem (IMPORTRANGE of Target!B5:AG from BWT "
                                 "Targets) and download Inputs Rodagem again.")
    rel.add(f, "BWT Targets", "base month (last actual month of Targets)", OK if base else ERRO, 0 if base else 1,
            [base[:7]] if base else [], "" if base else "Put in cell AH2 of the 'BWT Targets' tab the IMPORTRANGE of "
                                                         "Projection!C5 from BWT Targets.")
    if not (lida and base):
        return
    for nome, df, col, nivel, consulta in [
            ("tempo_real_estacoes", e.get("tempo_real_estacoes"), "mes", ERRO,
             "consultas/historico_3_tempo_real_por_estacao.sql → dados_reais/tempo_real_estacoes.csv"),
            ("lh_real", e.get("lh_real"), "mes", ERRO, "consultas/lh_real_por_rota.sql → dados_reais/lh_real_mes_atual.csv"),
            ("by_step_realizado", e.get("by_step_realizado"), "attempt_month", AVISO,
             "consultas/by_step_realizado.sql → dados_reais/by_step_mes_atual.csv"),
            ("tempo_real_etapas", e.get("tempo_real_etapas"), "mes", AVISO,
             "consultas/historico_4_etapas_por_estacao.sql → dados_reais/tempo_real_etapas.csv")]:
        tem = df is not None and base in set(pd.to_datetime(df[col], errors="coerce").dt.strftime("%Y-%m-01"))
        rel.add(f, nome, f"actual month = Targets base month ({base[:7]})", OK if tem else nivel, 0 if tem else 1,
                [] if tem else [base[:7]],
                "" if tem else f"The {base[:7]} actual is missing: run {consulta} in Data Studio and run again.")
    meses_t = set(t.dropna(subset=["dias"])["mes"])
    rel.conferir(f, "BWT Targets", "run month not in Targets", [m[:7] for m in meses if m not in meses_t], AVISO,
                 "Targets does not have the month: the factor uses the last month it has.")


# ---------------- resultados ----------------
def checar_resultados(r, e, rel=None):
    rel = rel or Relatorio()
    f = "results"
    for checagem, itens, acao in e.get("avisos_targets", []):   # modo real × Targets
        rel.conferir(f, "actual time × Targets", checagem, itens, AVISO, acao)
    if r.get("rodagem_x_targets") is not None:
        d = r["rodagem_x_targets"]
        contra = d[d["direcao_ok"].eq(False)] if "direcao_ok" in d.columns else d.iloc[0:0]
        rel.conferir(f, "Run vs BWT Targets", "Run moved in the opposite direction of Targets in the month",
                     [f"{_rotulo(l.mes)} · {l.canal} · {l.rota}: {l.motivo}" for l in contra.itertuples()], AVISO,
                     "See the Run vs BWT Targets tab: the reason splits what came from the Targets factor and what came "
                     "from the network and the volume. If it is network or volume, it is expected (e.g. new SOC, more Full).")
    malha = r["malha"]
    erro = malha["ERRO"].fillna("").astype(str).str.strip() != ""
    rel.conferir(f, "network", "path with ERROR (not in BWT)",
                 (malha.loc[erro, "E2E Path"] + " [" + malha.loc[erro, "ERRO"].astype(str) + "]").unique(), AVISO,
                 "Reason in brackets: outside the standard (e.g. more than 4 SOCs) or station with no distance/coordinates.")
    menos1 = (_num(malha[COLUNAS_DISTANCIA].stack()).unstack() == -1).any(axis=1)
    rel.conferir(f, "network", "leg with no distance (-1)", malha.loc[menos1, "E2E Path"].unique(), AVISO,
                 "Station with no coordinates and no registered distance: the path is left out of BWT.")

    rotas = r["rotas"]
    ttf = _num(rotas["TTFinal"])
    rel.conferir(f, "routes", "route with no final time", rotas.loc[ttf.isna(), "Route"].unique(), AVISO,
                 "Route with no time: the trip stays blank in the BWT of the paths that use it.")
    rel.conferir(f, "routes", "negative final time", rotas.loc[ttf < 0, "Route"].unique(), ERRO, "Check the route inputs.")

    bwt = r["bwt_caminhos"]
    tot = _num(bwt["bwt_total_hours"])
    rel.conferir(f, "bwt", "BWT total zero", bwt.loc[tot <= 0, "E2E Path"].unique(), AVISO, "Path with no time at all.")
    rel.conferir(f, "bwt", f"BWT total above {MAX_BWT_TOTAL}h", bwt.loc[tot > MAX_BWT_TOTAL, "E2E Path"].unique(),
                 AVISO, "More than 30 days: check the targets and routes of the path.")
    viagens = [c for c in bwt.columns if c.startswith("bwt_lh_")]
    sem_tt = bwt[viagens].apply(_num).isna().any(axis=1)
    rel.conferir(f, "bwt", "trip with no route time (counts as 0 in the total)", bwt.loc[sem_tt, "E2E Path"].unique(),
                 AVISO,
                 "The route is not in the month's route table; the total of this path ends up lower than it should be.")

    # o volume tem que fechar: demanda → malha → BWT
    d = e["demanda"]
    ado_malha = _num(malha["ADO"]).sum()
    ado_bwt = _num(bwt["ADO"]).sum()
    rel.add(f, "volume", "orders/day: network → BWT", OK if ado_bwt <= ado_malha + 1e-6 else ERRO,
            acao=f"network {ado_malha:,.0f} | BWT {ado_bwt:,.0f} ({ado_bwt / ado_malha:.1%}; the rest left by error, -1 or CB)"
            if ado_malha else "")
    if "by_step_meta" in r:
        m = r["by_step_meta"]
        br = m[m["main_route"] == "BR - BR"]
        kpis = br[br["kpi"] != "FLOW BWT TOT"].groupby(["attempt_month", "spx_channel"])["bwt_n"].sum()
        tot_bs = br[br["kpi"] == "FLOW BWT TOT"].set_index(["attempt_month", "spx_channel"])["bwt_n"]
        dif = (kpis.reindex(tot_bs.index) - tot_bs).abs() > 1e-6 * tot_bs.abs().clip(lower=1)
        rel.conferir(f, "by_step", "sum of the legs ≠ BWT total", list(tot_bs.index[dif]), ERRO,
                     "Some target time was not mapped to a KPI.")
    rel.conferir(f, "targets", "zero target at a station used by the demand", _metas_zero(e.get("metas", {}), bwt), AVISO,
                 "There is no zero time: the run treated 0 as blank and used the tab month average. Ask the "
                 "tab owner to fill in the right target (or leave it blank).")
    if r.get("metas_estacoes") is not None and not modo_targets():   # no modo novo toda estação tem tempo
        from .calculo.variacao import estacoes_sem_meta
        sem = estacoes_sem_meta(bwt, r["metas_estacoes"])
        textos = [f"{l.estacao} · {l.aba} · {_rotulo(l.mes)} · {l.pedidos_dia:,.0f} orders/day"
                  for l in sem.itertuples()]
        rel.conferir(f, "targets", "station with no own target (uses the tab month average)", textos, AVISO,
                     "The run uses the tab average for these stations; a SOC uses the average × new SOC curve "
                     "([soc_novo] in premissas.toml: 1.4× in the first 4 months). Ask the tab owner for the target.")
    return rel


ESTACOES_DO_CAMINHO = ["ORIGIN", "FMH", "SOC1", "SOC2", "SOC3", "SOC4", "LMH", "XPT"]


def _metas_zero(metas, bwt):
    """
    Estação × aba × mês com meta = 0 por onde a demanda passa, da que tem mais pedidos/dia para a que tem menos.
    Texto: 'SOC-SP26 · [T] 4.2 SOC Packed to LH Transporting · Nov/26 · 181.713 pedidos/dia'.
    """
    cols = [c for c in ESTACOES_DO_CAMINHO if c in bwt.columns]
    if not cols:
        return []
    longa = bwt[cols].assign(mes=bwt["period_start"].astype(str).str[:10], ADO=_num(bwt["ADO"]).fillna(0.0)) \
                     .melt(id_vars=["mes", "ADO"], value_name="code", ignore_index=False)
    longa["code"] = longa["code"].fillna("").astype(str).str.replace("(XD)", "", regex=False).str.strip()
    longa = longa[longa["code"] != ""].reset_index().drop_duplicates(["index", "code"])   # cada caminho conta 1 vez
    pedidos = longa.groupby(["mes", "code"])["ADO"].sum()
    meses = sorted(longa["mes"].unique())

    achados = []
    for nome, m in metas.items():
        if m.empty or "code" not in m.columns:
            continue
        aba = fontes()["planilhas"].get(nome, {}).get("aba", nome)
        for mes in meses:
            if "period_start" in m.columns:      # FMH (3.0.1 / 3.0.2): uma linha por mês
                valor = m[m["period_start"] == mes].drop_duplicates("code") \
                         .set_index("code").get("Target Received to Transporting")
            elif mes in m.columns:
                valor = m.drop_duplicates("code").set_index("code")[mes]
            else:
                continue
            if valor is None:
                continue
            for code in valor.index[_num(valor) == 0]:
                if (mes, code) in pedidos.index:
                    achados.append((pedidos[(mes, code)], f"{code} · {aba} · {_rotulo(mes)} · "
                                    + f"{pedidos[(mes, code)]:,.0f} orders/day"))
    return [texto for _, texto in sorted(achados, reverse=True)]


def _aba_2_0_nao_fecha(meta_2_0, meses, tol_h=0.02):
    """Meses em que a 1ª linha (LT*Share) da [T] 2.0 difere de Target LT × Target Share em mais de tol_h horas."""
    from .calculo.by_step import _horas, _pct, linha_da_aba_2_0
    achados = []
    for mes in meses:
        if mes not in meta_2_0.columns:
            continue
        lt, de_lt = linha_da_aba_2_0(meta_2_0, "linha_target_lt", mes, _horas)
        share, de_share = linha_da_aba_2_0(meta_2_0, "linha_target_share", mes, _pct)
        total = _horas(meta_2_0[mes].iloc[0])
        if de_lt != mes or de_share != mes or pd.isna(total):
            continue   # mês sem a abertura: a meta By Step usa o último mês com valor (fonte na raw_meta_by_step)
        if abs(lt * share - total) > tol_h:
            achados.append(f"{_rotulo(mes)}: {total:.2f}h × {lt:.2f}h × {share:.0%}")
    return achados
