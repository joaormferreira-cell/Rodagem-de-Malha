"""
Aba "Variação mês a mês": por que cada step (formato do output antigo, bwt_*) mudou de um mês para o outro.

Para um step, a média do mês é a média das estações (ou rotas) por onde ele passa, ponderada pelos pedidos:
    média = Σ tempo(onde) × peso(onde),   peso = pedidos/dia que passam ali ÷ pedidos/dia do step
A variação entre dois meses se separa exatamente em duas partes:
    o tempo mudou   = Σ (tempo no mês − tempo no mês anterior) × peso no mês
    o volume mudou  = Σ tempo no mês anterior × (peso no mês − peso no mês anterior)
Estação/rota que só existe num dos meses: o tempo do outro mês é o mesmo (entra toda na parte de volume).
Mesmo recorte das abas By Step antigo: SPX D2D + FF D2D, sem CB, BR > BR e SPM > SPM.

Aba "Variação - responsáveis" (responsaveis): a mesma conta, mas no BWT total e por estação/rota, para achar quem
fez o BWT subir ou cair; cada linha diz a causa e de onde vem o número (meta [T] própria ou média da aba; fonte
da viagem, km e fila da rota).
"""
import re

import numpy as np
import pandas as pd

from .by_step_antiga import ETAPAS_ANTIGAS, FULL

RECORTES = [("BR - BR", False), ("SPM - SPM", True)]
_UNICO = {"bwt_apt_paid_to_dropoff", "bwt_dropoff_to_pickup"}


def _num(s):
    return pd.to_numeric(s, errors="coerce").fillna(0.0)


def _onde(c, step):
    """Estação ou rota de cada caminho naquele step (é onde está o tempo da meta)."""
    s = lambda col: c[col].fillna("").astype(str).str.replace("(XD)", "", regex=False)
    if step in _UNICO:
        return pd.Series("Brasil (valor único)", index=c.index)
    if step == "bwt_pickup_to_received":
        return s("FMH").where(s("FMH") != "", s("SOC1"))
    if step in ("bwt_fbs_processing", "bwt_fmh_received_to_packed", "bwt_fmh_packed_to_transporting"):
        return s("FMH")
    if step in ("bwt_lh_fmh_to_soc", "bwt_lh_fbs_to_soc"):
        return s("FMH") + ">" + s("SOC1")
    if step in ("bwt_lh_fmh_to_lmh_arrived", "bwt_lh_fbs_to_lmh_arrived"):
        return s("FMH") + ">" + s("LMH")
    m = re.match(r"bwt_lh_soc(\d)_to_soc(\d)$", step)
    if m:
        return s(f"SOC{m.group(1)}") + ">" + s(f"SOC{m.group(2)}")
    m = re.match(r"bwt_soc(\d)_", step)
    if m:
        return s(f"SOC{m.group(1)}")
    if step in ("bwt_lh_soc_to_lmh", "bwt_lh_soc_to_xpt_arrived"):
        ultimo = s("SOC1")
        for est in ["SOC2", "SOC3", "SOC4"]:
            ultimo = ultimo.where(s(est) == "", s(est))
        return ultimo + ">" + (s("LMH") if step == "bwt_lh_soc_to_lmh" else s("XPT"))
    if step in ("bwt_lh_arrived_to_transported", "bwt_lh_transported_to_lmh_received",
                "bwt_lmh_received_to_LH_xpt_or_delivering", "bwt_hub_delivering_to_1st_attempt"):
        return s("LMH")
    if step == "bwt_lmh_transporting_to_xpt_arrived":
        return s("LMH") + ">" + s("XPT")
    return s("XPT")


def _br(x):
    return f"{x:+.2f}".replace(".", ",")


def _texto(tempo, volume, t):
    """Explicação curta: quem mais mexeu no tempo e no volume (ou quantos mexeram, se o efeito está espalhado)."""
    partes = []
    ef = (t.h1 - t.h0) * t.w1
    top = ef[ef.abs() >= 0.05].sort_values(key=abs, ascending=False)
    lista = "; ".join(f"{o} {t.h0[o]:.1f}→{t.h1[o]:.1f}h ({t.w1[o]:.1%} do volume)".replace(".", ",")
                      for o in top.head(3).index)
    if not lista and abs(tempo) >= 0.05:
        subiu, caiu = int((t.h1 > t.h0 + 1e-9).sum()), int((t.h1 < t.h0 - 1e-9).sum())
        lista = f"espalhado: o tempo subiu em {subiu} e caiu em {caiu} de {len(t)} estações/rotas"
    partes.append(f"Tempo {_br(tempo)}h" + (f": {lista}" if lista else ""))
    ef = t.h0 * (t.w1 - t.w0)
    top = ef[ef.abs() >= 0.05].sort_values(key=abs, ascending=False)
    lista = "; ".join(f"{o} {t.w0[o]:.1%}→{t.w1[o]:.1%} do volume ({t.h0[o]:.1f}h)".replace(".", ",")
                      for o in top.head(2).index)
    if not lista and abs(volume) >= 0.05:
        lista = f"espalhado: o volume mudou de lugar entre {int((t.w1 != t.w0).sum())} estações/rotas"
    partes.append(f"Volume {_br(volume)}h" + (f": {lista}" if lista else ""))
    return " · ".join(partes)


def variacao_mes_a_mes(caminhos):
    """Uma linha por recorte × step × par de meses seguidos, com a variação separada em tempo e volume."""
    c = caminhos
    base = ((_num(c["spx_flag"]) == 1) | (_num(c["fbs_flag"]) == 1)) & (_num(c["cb_flag"]) != 1)
    status = {col: st for col, _, _, st in ETAPAS_ANTIGAS}
    linhas = []
    for rota, spm in RECORTES:
        filtro = base & ((c["origin_spm"] == "SPM") & (c["dest_spm"] == "SPM") if spm else True)
        x = c[filtro]
        mes = x["period_start"].astype(str).str[:10]
        ado = _num(x["ADO"])
        total = ado.groupby(mes).sum()
        meses = sorted(mes.unique())
        for step, *_ in ETAPAS_ANTIGAS:
            horas_col = FULL.get(step, step)          # With Transshipment: horas da Non-transshipment
            onde = _onde(x, step)
            ped = ado.where(_num(x[step]) > 0, 0.0)
            hor = _num(x[horas_col]) * ado
            g = pd.DataFrame({"mes": mes, "onde": onde, "ped": ped, "hor": hor}).groupby(["mes", "onde"]).sum()
            for m0, m1 in zip(meses, meses[1:]):
                a = g.loc[m0] if m0 in g.index.get_level_values(0) else pd.DataFrame(columns=["ped", "hor"])
                b = g.loc[m1] if m1 in g.index.get_level_values(0) else pd.DataFrame(columns=["ped", "hor"])
                a, b = a[a.ped > 0], b[b.ped > 0]
                if a.ped.sum() <= 0 or b.ped.sum() <= 0:
                    continue
                t = pd.DataFrame({"h0": a.hor / a.ped, "w0": a.ped / a.ped.sum()}).join(
                    pd.DataFrame({"h1": b.hor / b.ped, "w1": b.ped / b.ped.sum()}), how="outer")
                t["h0"], t["h1"] = t.h0.fillna(t.h1), t.h1.fillna(t.h0)
                t[["w0", "w1"]] = t[["w0", "w1"]].fillna(0.0)
                tempo = float(((t.h1 - t.h0) * t.w1).sum())
                volume = float((t.h0 * (t.w1 - t.w0)).sum())
                media0, media1 = a.hor.sum() / a.ped.sum(), b.hor.sum() / b.ped.sum()
                linhas.append({"recorte": rota, "step": step, "status": status[step], "mes0": m0, "mes1": m1,
                               "media0": media0, "media1": media1, "share1": b.ped.sum() / total[m1],
                               "var_h": media1 - media0, "var_pct": (media1 - media0) / media0 if media0 else np.nan,
                               "tempo": tempo, "volume": volume, "explicacao": _texto(tempo, volume, t)})
    return pd.DataFrame(linhas, columns=["recorte", "step", "status", "mes0", "mes1", "media0", "media1", "share1",
                                         "var_h", "var_pct", "tempo", "volume", "explicacao"])


# ---------------- Ponte do BWT mês a mês: quem são os responsáveis ----------------
# step → aba de meta [T] que dá o tempo da estação (os steps de viagem vêm das rotas)
STEP_META = {
    "bwt_apt_paid_to_dropoff": ["meta_1_0"], "bwt_dropoff_to_pickup": ["meta_2_0"],
    "bwt_pickup_to_received": ["meta_2_1"], "bwt_fbs_processing": ["meta_3_1"],
    "bwt_fmh_received_to_packed": ["meta_3_0_1"], "bwt_fmh_packed_to_transporting": ["meta_3_0_2"],
    **{f"bwt_soc{i}_received_to_packed": ["meta_4_0"] for i in range(1, 5)},
    **{f"bwt_soc{i}_packed_to_transporting": ["meta_4_2"] for i in range(1, 5)},
    "bwt_lh_arrived_to_transported": ["meta_4_9"], "bwt_lh_transported_to_lmh_received": ["meta_5_0"],
    "bwt_lmh_received_to_LH_xpt_or_delivering": ["meta_5_1_0", "meta_5_1_1"],
    "bwt_lh_xpt_arrived_to_xpt_received": ["meta_5_9"], "bwt_lh_lmh_transported_to_xpt_to_delivering": ["meta_6_0"],
    "bwt_hub_delivering_to_1st_attempt": ["meta_7_0"], "bwt_xpt_delivering_to_1st_attempt": ["meta_7_1"],
}
_VALOR_UNICO = {"meta_1_0", "meta_2_0"}
_MES = re.compile(r"^\d{4}-\d{2}-01$")
MIN_EFEITO_H = 0.001   # estação/rota com efeito menor que isso no BWT entra em "outros"


def metas_por_estacao(metas):
    """Metas [T] já preparadas (zero = vazio) em formato longo: chave da aba, mês, estação, valor."""
    from .bwt import preparar_metas
    linhas = []
    for chave, df in preparar_metas(metas).items():
        if chave in _VALOR_UNICO or df.empty or "code" not in df.columns:
            continue
        if "period_start" in df.columns:
            v = df.assign(mes=df["period_start"].astype(str).str[:10],
                          valor=pd.to_numeric(df["Target Received to Transporting"], errors="coerce"))
            linhas.append(v[["mes", "code", "valor"]].assign(chave=chave))
        else:
            meses = [c for c in df.columns if _MES.match(str(c))]
            v = df.melt(id_vars=["code"], value_vars=meses, var_name="mes", value_name="valor")
            v["valor"] = pd.to_numeric(v["valor"], errors="coerce")
            linhas.append(v.assign(chave=chave))
    if not linhas:
        return pd.DataFrame(columns=["chave", "mes", "code", "valor"])
    t = pd.concat(linhas, ignore_index=True)
    t["code"] = t["code"].astype(str).str.strip()
    return t[t["valor"].notna() & (t["code"] != "")][["chave", "mes", "code", "valor"]].reset_index(drop=True)


def _nome_aba(chave):
    from ..configuracao import fontes
    return fontes()["planilhas"].get(chave, {}).get("aba", chave)


def _h1(x):
    return f"{x:.1f}h".replace(".", ",")


def _origem_estacao(step, onde, mes, propria, primeiro_mes=None):
    chaves = STEP_META.get(step, [])
    if not chaves:
        return ""
    abas = " / ".join(_nome_aba(k) for k in chaves)
    if chaves[0] in _VALOR_UNICO:
        return f"{abas} (valor único Brasil)"
    codigo = re.sub(r"-X$", "", onde)
    valores = [propria.get((k, mes, codigo)) for k in chaves]
    valores = [v for v in valores if v is not None]
    if valores:
        return f"{abas}: meta própria ({_h1(valores[0])})"
    from .bwt import fator_soc_novo
    fator = fator_soc_novo(codigo, mes, primeiro_mes) if chaves[0] in ("meta_4_0", "meta_4_2") else 1.0
    if fator != 1.0:
        vezes = f"{fator:.1f}".replace(".", ",")
        return f"{abas}: SOC sem meta própria → média do mês da aba × {vezes} (curva de SOC novo)"
    return f"{abas}: estação sem meta própria → média do mês da aba"


def _origem_rota(rota, mes, rotas_mes):
    r = rotas_mes.get((mes, rota))
    if r is None:
        return "rota fora da lista de rotas do mês (cálculo por km)"
    km, tt, fila = r.get("Distance"), r.get("TT with Express"), r.get("TT Queue and Unloading")
    partes = [str(r.get("fonte_tt", "") or "fonte da viagem não informada")]
    if km is not None and pd.notna(km):
        partes.append(f"{km:,.0f} km".replace(",", "."))
    if tt is not None and pd.notna(tt):
        partes.append(f"viagem {tt:.1f}h".replace(".", ","))
    if fila is not None and pd.notna(fila) and fila > 0:
        partes.append(f"fila {fila:.1f}h ({r.get('fonte_fila', '')})".replace(".", ","))
    elif (tt is None or pd.isna(tt)) and pd.notna(r.get("TTFinal")):
        partes.append(f"tempo total {r['TTFinal']:.1f}h".replace(".", ","))
    return " · ".join(partes)


def responsaveis(caminhos, rotas, metas_estacao, primeiro_mes=None):
    """
    Ponte do BWT total de um mês para o seguinte, por estação/rota de cada step (sem as linhas With Transshipment,
    que repetem o BWT). Para cada uma:
        q = pedidos/dia que passam ali ÷ pedidos/dia do recorte;  h = tempo médio ali
        efeito do tempo  = (h no mês − h antes) × q no mês      (a meta/o tempo mudou)
        efeito do volume = h antes × (q no mês − q antes)        (o volume mudou de lugar)
    A soma de todos os efeitos de um recorte e par de meses é a variação do BWT total.
    """
    c = caminhos
    base = ((_num(c["spx_flag"]) == 1) | (_num(c["fbs_flag"]) == 1)) & (_num(c["cb_flag"]) != 1)
    info = {col: (leg, st) for col, leg, _, st in ETAPAS_ANTIGAS}
    propria = {(k, m, cod): v for k, m, cod, v in metas_estacao[["chave", "mes", "code", "valor"]].itertuples(index=False)}
    r = rotas.assign(mes=rotas["period_start"].astype(str).str[:10])
    for col in ["Distance", "TT with Express", "TT Queue and Unloading", "TTFinal"]:
        if col in r.columns:
            r[col] = pd.to_numeric(r[col], errors="coerce")
    rotas_mes = {(m, rota): linha for m, rota, linha in zip(r["mes"], r["Route"], r.to_dict("records"))}
    linhas = []
    for rota_nome, spm in RECORTES:
        filtro = base & ((c["origin_spm"] == "SPM") & (c["dest_spm"] == "SPM") if spm else True)
        x = c[filtro]
        mes = x["period_start"].astype(str).str[:10]
        ado = _num(x["ADO"])
        total = ado.groupby(mes).sum()
        meses = sorted(mes.unique())
        for step, *_ in ETAPAS_ANTIGAS:
            if step in FULL:
                continue
            onde = _onde(x, step)
            ped = ado.where(_num(x[step]) > 0, 0.0)
            hor = _num(x[step]) * ado
            g = pd.DataFrame({"mes": mes, "onde": onde, "ped": ped, "hor": hor}).groupby(["mes", "onde"]).sum()
            rota_step = step not in STEP_META
            leg, status = info[step]
            for m0, m1 in zip(meses, meses[1:]):
                a = g.loc[m0] if m0 in g.index.get_level_values(0) else pd.DataFrame(columns=["ped", "hor"])
                b = g.loc[m1] if m1 in g.index.get_level_values(0) else pd.DataFrame(columns=["ped", "hor"])
                a, b = a[a.ped > 0], b[b.ped > 0]
                if a.empty and b.empty:
                    continue
                t = pd.DataFrame({"h0": a.hor / a.ped, "q0": a.ped / total[m0]}).join(
                    pd.DataFrame({"h1": b.hor / b.ped, "q1": b.ped / total[m1]}), how="outer")
                novo, saiu = t.h0.isna(), t.h1.isna()
                t["h0"], t["h1"] = t.h0.fillna(t.h1), t.h1.fillna(t.h0)
                t[["q0", "q1"]] = t[["q0", "q1"]].fillna(0.0)
                t["ef_t"] = (t.h1 - t.h0) * t.q1
                t["ef_v"] = t.h0 * (t.q1 - t.q0)
                grande = (t.ef_t.abs() + t.ef_v.abs()) >= MIN_EFEITO_H
                for o, e in t[grande].iterrows():
                    if novo[o]:
                        causa = "entrou no mês (estação/rota nova nos caminhos)"
                    elif saiu[o]:
                        causa = "saiu no mês (não aparece mais nos caminhos)"
                    elif abs(e.ef_t) >= abs(e.ef_v):
                        causa = "o tempo da rota mudou" if rota_step else "a meta da estação mudou"
                    else:
                        causa = "o volume mudou de lugar"
                    if rota_step:
                        antes, depois = _origem_rota(o, m0, rotas_mes), _origem_rota(o, m1, rotas_mes)
                    else:
                        antes = _origem_estacao(step, o, m0, propria, primeiro_mes)
                        depois = _origem_estacao(step, o, m1, propria, primeiro_mes)
                    linhas.append({"recorte": rota_nome, "mes0": m0, "mes1": m1, "leg": leg, "step": step,
                                   "status": status, "onde": o, "tipo": "rota" if rota_step else "estação",
                                   # entrou: sem tempo antes; saiu: sem tempo no mês (a conta usa o tempo do outro mês)
                                   "h0": np.nan if novo[o] else e.h0, "h1": np.nan if saiu[o] else e.h1,
                                   "q0": e.q0, "q1": e.q1, "ef_t": e.ef_t, "ef_v": e.ef_v,
                                   "ef": e.ef_t + e.ef_v, "causa": causa,
                                   "origem": antes if antes == depois else f"{antes}  →  {depois}"})
                resto = t[~grande]
                if len(resto):
                    linhas.append({"recorte": rota_nome, "mes0": m0, "mes1": m1, "leg": leg, "step": step,
                                   "status": status, "onde": f"outros ({len(resto)} com efeito pequeno)",
                                   "tipo": "outros", "h0": np.nan, "h1": np.nan, "q0": np.nan, "q1": np.nan,
                                   "ef_t": resto.ef_t.sum(), "ef_v": resto.ef_v.sum(),
                                   "ef": resto.ef_t.sum() + resto.ef_v.sum(), "causa": "vários pequenos", "origem": ""})
    colunas = ["recorte", "mes0", "mes1", "leg", "step", "status", "onde", "tipo", "h0", "h1", "q0", "q1", "ef_t",
               "ef_v", "ef", "causa", "origem"]
    d = pd.DataFrame(linhas, columns=colunas)
    if d.empty:
        return d
    return d.assign(_abs=d["ef"].abs()).sort_values(["recorte", "mes1", "_abs"], ascending=[True, True, False]) \
            .drop(columns="_abs").reset_index(drop=True)


def estacoes_sem_meta(caminhos, metas_estacao):
    """
    Estações por onde a demanda passa e que NÃO têm meta própria na aba [T] do step (a Rodagem usa a média do mês da
    aba). Uma linha por mês × aba × estação, com os pedidos/dia que passam ali (SPX + FBS, sem CB), do maior para o menor.
    """
    c = caminhos
    base = ((_num(c["spx_flag"]) == 1) | (_num(c["fbs_flag"]) == 1)) & (_num(c["cb_flag"]) != 1)
    x = c[base]
    mes, ado = x["period_start"].astype(str).str[:10], _num(x["ADO"])
    propria = set(zip(metas_estacao["chave"], metas_estacao["mes"], metas_estacao["code"]))
    linhas = []
    for step, chaves in STEP_META.items():
        if chaves[0] in _VALOR_UNICO:
            continue
        passa = _num(x[step]) > 0
        if not passa.any():
            continue
        onde = _onde(x, step).str.replace(r"-X$", "", regex=True)
        g = pd.DataFrame({"mes": mes, "estacao": onde, "ped": ado})[passa].groupby(["mes", "estacao"])["ped"].sum()
        for (m, est), ped in g.items():
            if est and not any((k, m, est) in propria for k in chaves):
                linhas.append({"mes": m, "aba": " / ".join(_nome_aba(k) for k in chaves), "estacao": est,
                               "step": step, "pedidos_dia": ped})
    d = pd.DataFrame(linhas, columns=["mes", "aba", "estacao", "step", "pedidos_dia"])
    if d.empty:
        return d
    d = d.groupby(["mes", "aba", "estacao"], as_index=False).agg(pedidos_dia=("pedidos_dia", "sum"),
                                                                 steps=("step", ", ".join))
    return d.sort_values("pedidos_dia", ascending=False).reset_index(drop=True)
