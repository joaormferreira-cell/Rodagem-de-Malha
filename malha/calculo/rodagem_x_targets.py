"""
Rodagem × BWT Targets, mês a mês, por canal e rota, e o check de direção.

  Rodagem (h) = BWT médio dos caminhos do grupo (com o XD), da Rodagem
  Targets (h) = BWT da Targets no mês × 24
  Direção: a Rodagem andou para o mesmo lado da Targets em relação ao mês anterior?
    - mês em que a Targets muda menos que [targets] tolerancia_direcao: não conta (Targets quase parada);
    - lado contrário: o motivo sai da quebra da variação da Rodagem em duas partes
        fator da Targets = o que mudaria só pelo fator (estações, fila de chegada no SOC, processamento no FBS e APT
                           do mês anterior × a mudança do fator da rota de cada caminho)
        malha e volume   = o resto (rotas, expressas, SOC novo, peso de cada caminho, % de Full).
"""
import numpy as np
import pandas as pd

from ..configuracao import premissas
from .bwt import COMPONENTES
from .targets import serie
from .tempo_real import APT, FBS, canal_e_rota, fila_das_viagens

GRUPOS_CANAL = {   # canal da Targets → caminhos da Rodagem
    "SPX D2D + Full D2D + BSC": lambda c: pd.Series(True, index=c.index),
    "SPX D2D": lambda c: c["canal_k"] == "SPX",
    "Fulfillment D2D": lambda c: c["canal_k"] == "FBS",
}
GRUPOS_ROTA = {    # rota da Targets → caminhos da Rodagem
    "BR>BR": lambda c: pd.Series(True, index=c.index),
    "BR>SPM": lambda c: c["rota_t"].isin(["BR>SPM", "SPM>SPM"]),
    "BR>not SPM": lambda c: c["rota_t"] == "BR>not SPM",
    "SPM>SPM": lambda c: c["rota_t"] == "SPM>SPM",
}
_VIAGENS = {col for col, _, fonte in COMPONENTES if fonte.startswith("TTFinal da rota")}
ESTACOES = [col for col, _, _ in COMPONENTES if col not in _VIAGENS | {APT, FBS} and not col.endswith("_full")]
ESTACOES_XD = [col for col, _, _ in COMPONENTES if col not in _VIAGENS | {APT, FBS}
               and not (col.endswith("_received_to_packed") and col.startswith("bwt_soc"))]   # usa o _full (com XD)


def _num(s):
    return pd.to_numeric(s, errors="coerce").fillna(0.0)


def comparar(caminhos, rotas, longo, fatores_rota):
    """Uma linha por mês × canal × rota: Rodagem, Targets, variação, direção e motivo."""
    tol = float(premissas()["targets"].get("tolerancia_direcao", 0.01))
    c = caminhos.copy()
    c["canal_k"], c["rota_t"] = canal_e_rota(c)
    c["mes"] = c["period_start"].astype(str).str[:10]
    c["ado"] = _num(c["ADO"])
    c["h_total"] = _num(c["bwt_total_hours_XD"])
    c["h_apt"] = _num(c[APT])
    c["h_fbs"] = _num(c[FBS])
    c["h_oper"] = sum(_num(c[col]) for col in ESTACOES_XD) + sum(fila_das_viagens(c, rotas).values())
    f = fatores_rota.set_index(["mes", "canal", "rota"])
    linhas = []
    for canal, filtro_c in GRUPOS_CANAL.items():
        for rota, filtro_r in GRUPOS_ROTA.items():
            g = c[filtro_c(c) & filtro_r(c)]
            alvo = serie(longo, "BWT", canal, rota) * 24
            anterior = None
            for mes, x in g.groupby("mes"):
                w = x["ado"].sum()
                if w <= 0:
                    continue
                sub = x.groupby(["canal_k", "rota_t"]).apply(lambda s: pd.Series({
                    "ado": s["ado"].sum(), **{k: float((s[k] * s["ado"]).sum() / s["ado"].sum())
                                              for k in ["h_oper", "h_fbs", "h_apt"]}}), include_groups=False)
                linha = {"mes": mes, "canal": canal, "rota": rota, "pedidos_dia": w,
                         "rodagem_h": float((x["h_total"] * x["ado"]).sum() / w), "targets_h": alvo.get(mes, np.nan)}
                linha["dif_h"] = linha["rodagem_h"] - linha["targets_h"]
                if anterior is not None:
                    a, sa = anterior
                    efeito = 0.0
                    for (k, r), s in sa.iterrows():   # cada pedaço (canal × rota) do mês anterior × mudança do fator
                        antes, agora = f.loc[(a["mes"], k, r)], f.loc[(mes, k, r)]
                        r_op = agora["fator_rota"] / antes["fator_rota"] if antes["fator_rota"] == antes["fator_rota"] \
                            else agora["fator_brasil"] / antes["fator_brasil"]
                        r_apt = agora["apt_h"] / antes["apt_h"] if antes["apt_h"] else 1.0
                        efeito += s["ado"] / sa["ado"].sum() * ((s["h_oper"] + s["h_fbs"]) * (r_op - 1)
                                                                 + s["h_apt"] * (r_apt - 1))
                    var_r = linha["rodagem_h"] - a["rodagem_h"]
                    var_t = linha["targets_h"] - a["targets_h"]
                    pct_t = var_t / a["targets_h"] if a["targets_h"] else np.nan
                    linha.update({"rodagem_var_h": var_r, "targets_var_h": var_t, "targets_var_pct": pct_t,
                                  "efeito_fator_h": efeito, "efeito_malha_volume_h": var_r - efeito})
                    if pct_t != pct_t:
                        direcao, ok, motivo = "no Targets in the month", True, ""
                    elif abs(pct_t) < tol:
                        direcao, ok, motivo = f"Targets almost flat (less than {tol:.0%}): not counted", True, ""
                    elif np.sign(var_r) == np.sign(var_t):
                        direcao, ok, motivo = "same direction", True, ""
                    else:
                        direcao, ok = "opposite direction", False
                        lado = "rose" if var_r > 0 else "fell"
                        motivo = (f"Targets {'rose' if var_t > 0 else 'fell'} {abs(var_t):.1f}h and the run "
                                  f"{lado} {abs(var_r):.1f}h: the Targets factor moved it {efeito:+.1f}h and network "
                                  f"and volume {var_r - efeito:+.1f}h (routes, express, new SOC, path mix, "
                                  "% of Full).")
                    linha.update({"direcao": direcao, "direcao_ok": ok, "motivo": motivo})
                linhas.append(linha)
                anterior = (linha, sub)
    return pd.DataFrame(linhas)
