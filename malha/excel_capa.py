"""
Capa (Leia-me) e abas divisórias do Excel de saída, como na frente de um modelo de consultoria:
  Leia-me: status (data, meses, checks), o resultado principal em fórmula (BWT meta por mês, Brasil BR - BR, puxado
           da aba raw_legacy_steps, linha TOTAL paths),
           índice com link para cada aba e a pergunta que ela responde, legenda de cores e como ler.
  Divisórias ("META >>", "REAL x META >>", "SIMULADORES >>", "BASES >>"): uma antes de cada seção, com as abas dela.
Cor só no fundo (cabeçalho e amostra da legenda); letras pretas; links sublinhados.
"""
from datetime import datetime

from .excel_padrao import ABA, ABA_CHECK, COR, COR_SECAO, PERGUNTA, SECOES, VALOR_PREMISSA, cel, data_excel, ref_premissa, topo


def _link(ws, f, linha, col, aba, texto=None, negrito=False, **props):
    ws.write_url(linha, col, f"internal:'{aba}'!A1", f.dado(underline=1, bold=negrito, **props), string=texto or aba)


def escrever_divisoria(livro, f, mestre, titulo, descricao, chaves):
    ws = livro.add_worksheet(titulo)
    topo(ws, f, mestre, descricao, "Section divider: click the tab name to open it.", 0, None)
    ws.write(0, 1, titulo.replace(" >>", ""), f(bold=True, font_size=14))
    ws.write(1, 1, descricao, f(italic=True))
    ws.write_row(3, 1, ["Tab", "Question it answers"], f.cabecalho(COR["cab_formula"]))
    for i, chave in enumerate(chaves):
        _link(ws, f, 4 + i, 1, ABA[chave])
        ws.write(4 + i, 2, PERGUNTA[chave], f.dado())
    ws.write_url(6 + len(chaves), 1, f"internal:'{ABA['leia_me']}'!A1", f(underline=1), string="← Back to README")
    ws.set_column(1, 1, 34)
    ws.set_column(2, 2, 90)


def escrever_capa(livro, f, mestre, presentes, raw_antiga):
    """raw_antiga: Tabela da aba raw_legacy_steps (o resultado da capa é SUMIFS nela); presentes: chaves das abas."""
    ws = livro.add_worksheet(ABA["leia_me"])
    r = raw_antiga
    tot = r.df[(r.df["recorte"] == VALOR_PREMISSA["rota_br"]) & (r.df["step"] == VALOR_PREMISSA["total_antiga"])]
    meses = sorted({str(m)[:10] for m in tot["mes"]})
    periodo = f"{data_excel(meses[0]):%m/%Y} to {data_excel(meses[-1]):%m/%Y}" if meses else "-"
    topo(ws, f, mestre, "", f"Generated on {datetime.now():%d/%m/%Y %H:%M} · S&OP demand · months {periodo}", 0, None)
    ws.write(0, 1, "Network Run 2.0 (Rodagem de Malha): BWT target by path", f(bold=True, font_size=14))
    ws.write(2, 1, "Checks with FALSE in the file (0 = all good)", f(bold=True))
    ws.write_formula(2, 2, f"='{ABA_CHECK}'!A1", f(bold=True, align="left"), mestre)

    # 1. resultado principal: BWT meta por mês (Brasil BR - BR, SPX + FBS), em fórmula sobre a aba raw_legacy_steps
    lin = 4
    ws.write(lin, 1, f"1. Result: BWT target by month (Brazil, {VALOR_PREMISSA['rota_br']}, SPX D2D + Fulfillment)",
             f(bold=True, font_size=12))
    lin += 1
    ws.write(lin, 1, "Month", f.cabecalho(COR["cab_formula"]))
    ws.write_row(lin, 2, ["Orders/day", "BWT target (h)", "BWT target (days)"],
                 f.cabecalho(COR["cab_formula"], centro=True))
    crit = (f"{r.rng('mes', True)},{{m}},{r.rng('recorte', True)},{ref_premissa('rota_br')},"
            f"{r.rng('step', True)},{ref_premissa('total_antiga')}")
    for mes in meses:
        lin += 1
        g = tot[tot["mes"].astype(str).str[:10] == mes]
        c = crit.replace("{m}", cel(lin, 1))
        ped, hor = float(g["pedidos"].fillna(0).sum()), float(g["horas"].fillna(0).sum())
        ws.write_datetime(lin, 1, data_excel(mes), f.dado(num_format="mmm/yy", align="left"))
        ws.write_formula(lin, 2, f"=SUMIFS({r.rng('pedidos', True)},{c})", f.dado(sep=True, num_format="#,##0"), ped)
        ws.write_formula(lin, 3, f'=IF({cel(lin, 2)}=0,"",SUMIFS({r.rng("horas", True)},{c})/{cel(lin, 2)})',
                         f.dado(num_format="#,##0.00", bold=True), hor / ped if ped else "")
        ws.write_formula(lin, 4, f'=IF({cel(lin, 3)}="","",{cel(lin, 3)}/{ref_premissa("horas_dia")})',
                         f.dado(num_format="#,##0.00"), hor / ped / VALOR_PREMISSA["horas_dia"] if ped else "")

    # 2. índice: uma linha por aba, com a seção na 1ª coluna (sem linha de título de seção, sem mescla)
    lin += 3
    ws.write(lin, 1, "2. Index: click the tab name to open it", f(bold=True, font_size=12))
    lin += 1
    ws.write_row(lin, 1, ["Section", "Tab", "Question it answers"], f.cabecalho(COR["cab_formula"]))
    for _, descricao, chaves, _ in SECOES:
        for i, chave in enumerate(k for k in chaves if k in presentes):
            lin += 1
            ws.write(lin, 1, descricao if i == 0 else "", f.dado(bold=True, sep=False))
            _link(ws, f, lin, 2, ABA[chave])
            ws.write(lin, 3, PERGUNTA[chave], f.dado())

    # 3. legenda de cores: cor só na aba e no fundo do cabeçalho; letra sempre preta
    lin += 3
    ws.write(lin, 1, "3. Color code: color goes on the tab and on the header fill; text is always black",
             f(bold=True, font_size=12))
    for cor, texto in [(COR["aba_check"], "Yellow tab: checks (Checks, Run Checks) · yellow header: check column"),
                       (COR["aba_premissa"], "Blue tab: Assumptions (limits, cuts and tolerances used by the formulas)"),
                       (COR_SECAO["output"], "Purple tab: output (the answers)"),
                       (None, "No color tab: model (how the target is built)"),
                       (COR["aba_input"], "Green tab: inputs (data from the run) · green header: input column"),
                       (COR["cab_formula"], "Dark grey header: column calculated by formula")]:
        lin += 1
        ws.write_blank(lin, 1, None, f(bg_color=cor) if cor else f(border=1))
        ws.write(lin, 2, texto, f())

    lin += 3
    ws.write(lin, 1, "4. How to read", f(bold=True, font_size=12))
    for texto in ["Top of every tab: A1 = tabs with a FALSE check (Checks tab) · A2 = FALSE checks in this tab · "
                  "B1 = what the tab shows · B2 = source · row 3 = one check per column · table starts at B4.",
                  "A check shows TRUE when it passes; FALSE is shown in bold.",
                  "All times are in hours. Average = sum(hours x orders/day) / sum(orders/day).",
                  "There is no zero time: a 0 typed in a target, trip time, queue or loading counts as blank.",
                  "To change an assumption, change it in the Assumptions tab: the formulas follow.",
                  "File next to this one ending in ' - Paths.xlsx': the BWT target of each path (one row per month x "
                  "path, BWT split in 6 blocks), with its own checks.",
                  "File next to this one: 'BWT por caminho - todos os meses.csv' (one row per path, separator ';')."]:
        lin += 1
        ws.write(lin, 1, "·", f(align="right"))
        ws.write(lin, 2, texto, f())
    ws.set_column(1, 1, 40)
    ws.set_column(2, 2, 30)
    ws.set_column(3, 3, 16)
    ws.set_column(4, 5, 15)
    ws.activate()
