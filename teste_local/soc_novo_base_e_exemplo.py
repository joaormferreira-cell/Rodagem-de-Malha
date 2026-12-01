"""
Excel simples do SOC novo: só a base e o exemplo de um SOC.

  - aba Base: tempo real de cada SOC por mês (dados_reais/pronto/tempo_real/estacoes.csv, consulta historico_3);
  - aba Exemplo: um SOC novo, mês a mês desde que abriu: tempo dele ÷ tempo médio dos SOCs antigos no mesmo mês,
    ao lado do fator da regra (malha/config/premissas.toml, [soc_novo]). Tudo em fórmula sobre a aba Base;
  - aba Quem recebe o fator: os SOCs sem meta própria na [T] 4.0 / 4.2 na última rodada e o tempo que cada um recebeu
    (média da aba × fator).

Uso: python teste_local/soc_novo_base_e_exemplo.py
Saída: saida/SOC novo - base e exemplo.xlsx
"""
import sys
from pathlib import Path

import pandas as pd
import xlsxwriter

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from racional_soc_novo import CHAVES_SOC, arquivo_livre, ler_bases, socs_sem_meta  # noqa: E402

from malha.configuracao import premissas  # noqa: E402

SAIDA = RAIZ / "saida" / "SOC novo - base e exemplo.xlsx"
SOC_EXEMPLO = "SOC-RJ4"
MESES_DE_VIDA = 8
MIN_PACOTES = 50000   # mínimo de pacotes no mês para o SOC novo entrar na conta do fator


def gerar():
    r = pd.read_csv(RAIZ / "dados_reais" / "pronto" / "tempo_real" / "estacoes.csv", encoding="utf-8-sig")
    r["soc"] = r["estacao"].str.replace(r"\[.*?\]$", "", regex=True).str.strip()
    r = r[r["soc"].str.startswith("SOC-") & (r["pacotes"] > 0) & r["recebido_saida_h"].notna()].copy()
    r["mes"] = pd.to_datetime(r["mes"])
    r = r.sort_values(["soc", "mes"]).reset_index(drop=True)
    fatores = premissas()["soc_novo"]["fatores_por_mes"]
    fatores = (fatores + [1.0] * MESES_DE_VIDA)[:MESES_DE_VIDA]
    n = len(r)

    # SOCs sem meta própria na última rodada: média da aba no mês e fator que a ferramenta aplicou
    _, metas, caminhos = ler_bases()
    sem_meta, _ = socs_sem_meta(caminhos, metas)
    mt = metas[metas["chave"].isin(CHAVES_SOC)].assign(aba=lambda d: d["chave"].map(CHAVES_SOC),
                                                       mes=lambda d: pd.to_datetime(d["mes"]))
    media = mt.groupby(["mes", "aba"])["valor"].mean().rename("media").reset_index()
    q = sem_meta.merge(media, on=["mes", "aba"]).sort_values(["mes", "soc", "aba"]).reset_index(drop=True)
    q["fator"] = (q["usado"] / q["media"]).round(1)

    saida = arquivo_livre(SAIDA)
    wb = xlsxwriter.Workbook(str(saida), {"use_future_functions": True})
    base = {"font_name": "Calibri", "font_size": 11, "valign": "vcenter"}
    f = lambda **k: wb.add_format({**base, **k})   # noqa: E731
    cab = f(bold=True, font_color="#FFFFFF", bg_color="#1F3864", align="center", text_wrap=True, border=1)
    borda = {"border": 1, "border_color": "#BFBFBF"}
    txt, data = f(**borda), f(num_format="mmm/yy", align="center", **borda)
    num, hora = f(num_format="#,##0", **borda), f(num_format="0.0", align="center", **borda)
    razao = f(num_format="0.00", align="center", bold=True, **borda)
    entrada = f(bold=True, align="center", bg_color="#DDEBF7", **borda)
    fator = f(num_format="0.0", align="center", bold=True, bg_color="#DDEBF7", **borda)

    # ---------- Exemplo (1ª aba) ----------
    ex = wb.add_worksheet("Exemplo")
    cf = wb.add_worksheet("Como sai o fator")
    qf = wb.add_worksheet("Quem recebe o fator")
    b = wb.add_worksheet("Base")
    for w in (ex, cf, qf, b):
        w.hide_gridlines(2)
    u = n + 1   # última linha da base
    SOC, MES, PAC, TEMPO, TIPO = (f"Base!${c}$2:${c}${u}" for c in "ABCDE")

    ex.set_column("A:A", 2)
    ex.set_column("B:B", 14)
    ex.set_column("C:H", 17)
    ex.write("B1", "SOC novo: exemplo de um SOC, mês a mês desde que abriu", f(bold=True, font_size=14))
    ex.write("B2", "Razão = tempo real do SOC ÷ tempo médio dos SOCs antigos no mesmo mês. Acima de 1,00 = mais lento que os "
                   "antigos. Tempo = do recebimento até sair do SOC.", f(italic=True, font_color="#595959"))
    ex.write("B4", "SOC", cab)
    ex.write("C4", SOC_EXEMPLO, entrada)
    ex.write("D4", "← escolha na lista (só SOCs novos)", f(italic=True, font_color="#595959"))
    novos = sorted(r.loc[r.groupby("soc")["mes"].transform("min") > r["mes"].min(), "soc"].unique())
    ex.data_validation("C4", {"validate": "list", "source": novos, "show_error": False})
    ex.write("B5", "Abriu em", cab)
    ex.write_formula("C5", f"=MINIFS({MES},{SOC},$C$4)", f(num_format="mmm/yy", align="center", bold=True, **borda))
    ex.write("B6", "Novo ou antigo?", cab)
    ex.write_formula("C6", f'=IFERROR(INDEX({TIPO},MATCH($C$4,{SOC},0)),"fora da base")', f(bold=True, align="center", **borda))
    ex.write_formula("D6", '=IF($C$6="novo","",IF($C$6="antigo","SOC ANTIGO: já tinha volume no 1º mês da base. Não é SOC novo: '
                           'se ficar sem meta, recebe só a média da aba (fator 1,0).","Esse SOC não está na aba Base."))',
                     f(bold=True, font_color="#C00000"))

    ex.set_row(7, 48)
    ex.write_row("B8", ["Mês de vida do SOC", "Mês", "Pacotes do SOC", "Tempo do SOC (h)",
                        "Tempo médio dos SOCs antigos (h)", "Razão\nSOC ÷ antigos", "Fator da regra"], cab)
    for k in range(MESES_DE_VIDA):
        L = 9 + k
        tem = f"COUNTIFS({SOC},$C$4,{MES},$C{L})>0"
        ex.write_number(f"B{L}", k + 1, f(align="center", **borda))
        ex.write_formula(f"C{L}", f"=EDATE($C$5,B{L}-1)", data)
        ex.write_formula(f"D{L}", f'=IF({tem},SUMIFS({PAC},{SOC},$C$4,{MES},$C{L}),"")', num)
        ex.write_formula(f"E{L}", f'=IF({tem},SUMIFS({TEMPO},{SOC},$C$4,{MES},$C{L}),"")', hora)
        ex.write_formula(f"F{L}", f'=IF({tem},SUMIFS(Base!$F$2:$F${u},{MES},$C{L},{TIPO},"antigo")'
                                  f'/SUMIFS({PAC},{MES},$C{L},{TIPO},"antigo"),"")', hora)
        ex.write_formula(f"G{L}", f'=IF({tem},E{L}/F{L},"")', razao)
        ex.write_formula(f"H{L}", f'=IF($C$6="novo",{fatores[k]},1)', f(num_format="0.0", align="center", bold=True, **borda))
    fim = 9 + MESES_DE_VIDA
    nota = f(italic=True, font_color="#595959")
    ex.write(f"B{fim + 1}", "Como ler: no 1º mês o SOC novo demora bem mais que os antigos; com o tempo a razão vai chegando perto de 1.", nota)
    ex.write(f"B{fim + 2}", "O fator da regra não sai só deste SOC: é a média dessa mesma razão em todos os SOCs novos de 2026, "
                            "arredondada (1,4 nos meses 1 a 4; 1,3 nos meses 5 e 6; 1,2 no mês 7; depois 1,0).", nota)
    ex.write(f"B{fim + 3}", "Uso na meta: SOC SEM meta própria na [T] 4.0 / 4.2 recebe a média da aba no mês × o fator da idade dele.", nota)
    ex.write(f"B{fim + 4}", "Azul = você escolhe. O resto é fórmula sobre a aba Base. Fator da regra: malha/config/premissas.toml.", nota)

    # ---------- Base ----------
    b.set_row(0, 32)
    b.write_row("A1", ["SOC", "Mês", "Pacotes", "Tempo real: recebido → saída (h)", "Novo ou antigo?", "Pacotes × tempo"], cab)
    b.set_column("A:A", 13)
    b.set_column("B:B", 10)
    b.set_column("C:C", 13)
    b.set_column("D:F", 17)
    for i, (soc, mes, pac, tempo) in enumerate(zip(r["soc"], r["mes"], r["pacotes"], r["recebido_saida_h"])):
        L = i + 2
        b.write_string(f"A{L}", soc, txt)
        b.write_datetime(f"B{L}", mes.to_pydatetime(), data)
        b.write_number(f"C{L}", float(pac), num)
        b.write_number(f"D{L}", float(tempo), hora)
        b.write_formula(f"E{L}", f'=IF(MINIFS($B$2:$B${u},$A$2:$A${u},A{L})=MIN($B$2:$B${u}),"antigo","novo")',
                        f(align="center", **borda))
        b.write_formula(f"F{L}", f"=C{L}*D{L}", num)
    b.autofilter(0, 0, n, 5)
    b.freeze_panes(1, 1)
    b.write("H1", "Fonte: consulta historico_3 (Data Studio) → dados_reais/tempo_real_estacoes.csv. Amostra de 5% dos pacotes.",
            f(italic=True, font_color="#595959"))
    b.write("H2", "Antigo = já tinha volume no 1º mês da base. Novo = abriu depois.", f(italic=True, font_color="#595959"))
    # conferência: média do que está filtrado (a conta do Exemplo usa a ponderada por pacotes)
    b.set_column("H:H", 44)
    b.set_column("I:I", 12)
    b.write("H4", "Do que está no filtro", cab)
    b.write("I4", "Tempo (h)", cab)
    b.write("H5", "Média ponderada por pacotes (a que a conta usa)", f(bold=True, **borda))
    b.write_formula("I5", f"=SUBTOTAL(109,$F$2:$F${u})/SUBTOTAL(109,$C$2:$C${u})", f(num_format="0.0", align="center", bold=True, **borda))
    b.write("H6", "Média simples (a que o Excel mostra no rodapé)", txt)
    b.write_formula("I6", f"=SUBTOTAL(101,$D$2:$D${u})", hora)
    b.write("H7", "Ponderada = soma de (pacotes × tempo) ÷ soma dos pacotes. SOC grande pesa mais que SOC pequeno.",
            f(italic=True, font_color="#595959"))

    # ---------- Como sai o fator: todos os SOCs novos × mês de vida ----------
    K = MESES_DE_VIDA
    col = lambda j: xlsxwriter.utility.xl_col_to_name(j)   # noqa: E731
    R0, P0 = 3, 3 + K + 1                                  # 1ª coluna da razão (D) e dos pacotes
    l1, l2 = 5, 4 + len(novos)                             # linhas dos SOCs
    cinza = f(italic=True, font_color="#595959")
    cf.set_column("A:A", 2)
    cf.set_column("B:B", 44)
    cf.set_column("C:C", 10)
    cf.set_column(R0, R0 + K - 1, 8)
    cf.set_column(R0 + K, R0 + K, 3)
    cf.set_column(P0, P0 + K - 1, 11)
    cf.write("B1", "Como sai o fator: todos os SOCs novos, por mês de vida", f(bold=True, font_size=14))
    cf.write("B2", f"Razão = tempo real do SOC ÷ tempo médio (ponderado) dos SOCs antigos no mesmo mês. Só entra mês com "
                   f"{MIN_PACOTES:,} pacotes ou mais.".replace(",", "."), cinza)
    cf.merge_range(2, R0, 2, R0 + K - 1, "Razão, por mês de vida do SOC", cab)
    cf.merge_range(2, P0, 2, P0 + K - 1, "Pacotes do SOC no mês (é o peso da média)", cab)
    cf.write_row("B4", ["SOC novo", "Abriu em"], cab)
    for k in range(K):
        cf.write_number(3, R0 + k, k + 1, cab)
        cf.write_number(3, P0 + k, k + 1, cab)
    for i, soc in enumerate(novos):
        L = l1 + i
        cf.write_string(f"B{L}", soc, txt)
        cf.write_formula(f"C{L}", f"=MINIFS({MES},{SOC},$B{L})", data)
        for k in range(K):
            rc, pc = col(R0 + k), col(P0 + k)
            mes = f"EDATE($C{L},{rc}$4-1)"
            pac = f"SUMIFS({PAC},{SOC},$B{L},{MES},{mes})"
            cf.write_formula(f"{pc}{L}", f'=IF({pac}>={MIN_PACOTES},{pac},"")', num)
            cf.write_formula(f"{rc}{L}", f'=IF({pc}{L}="","",SUMIFS({TEMPO},{SOC},$B{L},{MES},{mes})'
                                         f'/(SUMIFS(Base!$F$2:$F${u},{MES},{mes},{TIPO},"antigo")'
                                         f'/SUMIFS({PAC},{MES},{mes},{TIPO},"antigo")))', razao)
    cf.conditional_format(l1 - 1, R0, l2 - 1, R0 + K - 1, {"type": "3_color_scale", "min_type": "num", "min_value": 0.7,
                                                           "mid_type": "num", "mid_value": 1, "max_type": "num",
                                                           "max_value": 2, "min_color": "#C6E0B4", "mid_color": "#FFFFFF",
                                                           "max_color": "#F8CBAD"})
    grupos = [("meses 1 a 4", 0, 3), ("meses 5 e 6", 4, 5), ("mês 7", 6, 6), ("mês 8", 7, 7)]
    t = l2 + 2
    rot = f(bold=True, **borda)
    for j, nome in enumerate(["SOCs na conta", "Média do mês (ponderada por pacotes)", "Grupo de idade",
                              "Média do grupo (ponderada por pacotes)", "Fator = média do grupo arredondada",
                              "Fator usado na ferramenta"]):
        cf.write(f"B{t + j}", nome, rot)
    for k in range(K):
        rc, pc = col(R0 + k), col(P0 + k)
        g, de, ate = next(x for x in grupos if x[1] <= k <= x[2])
        rr = f"${col(R0 + de)}${l1}:${col(R0 + ate)}${l2}"
        pp = f"${col(P0 + de)}${l1}:${col(P0 + ate)}${l2}"
        cf.write_formula(f"{rc}{t}", f"=COUNT({rc}{l1}:{rc}{l2})", f(align="center", **borda))
        cf.write_formula(f"{rc}{t + 1}", f"=SUMPRODUCT({rc}{l1}:{rc}{l2},{pc}{l1}:{pc}{l2})/SUM({pc}{l1}:{pc}{l2})", razao)
        cf.write_string(f"{rc}{t + 2}", g.replace("meses ", "").replace("mês ", ""), f(align="center", **borda))
        cf.write_formula(f"{rc}{t + 3}", f"=SUMPRODUCT({rr},{pp})/SUM({pp})", razao)
        cf.write_formula(f"{rc}{t + 4}", f"=ROUND({rc}{t + 3},1)",
                         f(num_format="0.0", align="center", bold=True, bg_color="#FFE699", **borda))
        cf.write_number(f"{rc}{t + 5}", fatores[k], f(num_format="0.0", align="center", **borda))
    cf.write(f"B{t + 7}", "Verde = mais rápido que os antigos; vermelho = mais lento. Vazio = o SOC ainda não chegou nesse mês "
                          "de vida (a base vai até nov/26) ou teve menos pacotes que o mínimo.", cinza)
    cf.write(f"B{t + 8}", "Atenção: meses 7 e 8 têm só 3 SOCs, nenhum de SP. O 1,0 a partir do mês 8 é premissa com pouca base.", cinza)
    cf.freeze_panes(4, 2)

    # ---------- Quem recebe o fator ----------
    nota = f(italic=True, font_color="#595959")
    qf.set_column("A:A", 2)
    qf.set_column("B:H", 17)
    qf.write("B1", "Quem recebe o fator: SOCs SEM meta própria na [T] 4.0 / 4.2 na última rodada", f(bold=True, font_size=14))
    qf.write("B2", "Tempo usado na meta = média da aba no mês × fator pela idade do SOC. SOC com meta própria não entra "
                   "aqui: usa a própria meta.", nota)
    qf.set_row(3, 48)
    qf.write_row("B4", ["Mês", "SOC sem meta própria", "Aba da meta", "Pedidos/dia que passam", "Média da aba no mês (h)",
                        "Fator", "Tempo usado na meta (h)"], cab)
    h2 = f(num_format="0.00", align="center", **borda)
    for i, x in q.iterrows():
        L = 5 + i
        qf.write_datetime(f"B{L}", x["mes"].to_pydatetime(), data)
        qf.write_string(f"C{L}", x["soc"], txt)
        qf.write_string(f"D{L}", x["aba"], f(align="center", **borda))
        qf.write_number(f"E{L}", float(x["ped"]), num)
        qf.write_number(f"F{L}", float(x["media"]), h2)
        qf.write_number(f"G{L}", float(x["fator"]), fator)
        qf.write_formula(f"H{L}", f"=F{L}*G{L}", f(num_format="0.00", align="center", bold=True, **borda))
    qf.autofilter(3, 1, 3 + len(q), 7)
    qf.freeze_panes(4, 0)
    qf.write(f"B{6 + len(q)}", "[T] 4.0 = recebido → embalado. [T] 4.2 = embalado → saída. Fonte: saída da última rodada "
                               "e abas [T] 4.0 / 4.2 da Inputs Rodagem.", nota)
    wb.close()
    return saida, q


if __name__ == "__main__":
    caminho, q = gerar()
    print(q.assign(mes=q["mes"].dt.strftime("%Y-%m"), conta=(q["media"] * q["fator"]).round(2)).round(2)[
        ["mes", "soc", "aba", "ped", "media", "fator", "conta", "usado"]].to_string(index=False))
    print("Gerado:", caminho)
