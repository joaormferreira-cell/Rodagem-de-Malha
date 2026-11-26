"""PDF 4: o Excel de saída aba por aba (lido do próprio Excel da rodada de 26/11/2026)."""
import json

import openpyxl
from docgen import AQUI, RAIZ, caixa, documento, esc, lista, tabela

meta = json.loads((AQUI / "excel_meta.json").read_text(encoding="utf-8"))
abas, secoes_xl, pergunta, chave = meta["abas"], meta["secoes"], meta["pergunta"], meta["chave"]
TIPO = {"input": '<span class="tag obr">input</span>', "fórmula": '<span class="tag opc">fórmula</span>',
        "check": '<span class="tag aviso">check</span>', "premissa": '<span class="tag sim">premissa</span>', "?": ""}

# ---------- 1. visão geral ----------
linhas = []
for div, desc, chaves in secoes_xl:
    linhas.append([f"<b>{esc(div or 'Comece aqui')}</b>", f"<i>{esc(desc)}</i>"])
    for k in chaves:
        nome = next((n for n, c in chave.items() if c == k), k)
        linhas.append([f"&nbsp;&nbsp;{esc(nome)}", esc(pergunta.get(k, ""))])
s1 = f"""
<p>O Excel <code>saida\\Rodagem de Malha AAAA-MM-DD.xlsx</code> tem <b>27 abas</b> em 5 seções. Cada seção começa com uma aba
divisória (META &gt;&gt;, REAL x META &gt;&gt;, SIMULADORES &gt;&gt;, BASES &gt;&gt;) com links para as abas dela. A ordem é
"resposta primeiro": a meta, depois a comparação com o real, os simuladores e, no fim, as bases dos números.</p>
{tabela(["Aba", "A pergunta que ela responde"], linhas)}
<p class="pequeno">As abas de REAL x META e os simuladores só aparecem quando há o realizado da By Step, o tempo real das rotas e a
Initiatives na pasta dados_reais (seção 6 do PDF 2).</p>
"""

# ---------- 2. padrão ----------
s2 = f"""
<p>Todas as abas seguem o padrão das planilhas de BWT do time (BWT by Step, BWT Historical, BWT Targets):</p>
{tabela(["Onde", "O que é"],
        [["<b>A1</b>", "Nº de abas do arquivo com algum check FALSE (vem da aba Check). <b>0 = tudo certo.</b> Fica vermelho se for maior que 0."],
         ["<b>A2</b>", "Nº de checks FALSE na linha 3 desta aba."],
         ["<b>B1</b>", "O que a aba mostra (a explicação dela)."],
         ["<b>B2</b>", "De onde vêm os números (Source)."],
         ["<b>Linha 3</b>", "Um check por coluna (TRUE/FALSE, em fórmula). Cinza itálico quando TRUE, vermelho quando FALSE."],
         ["<b>Linha 4</b>", "Cabeçalho. A cor do fundo diz o tipo da coluna (abaixo)."],
         ["<b>Linha 5 em diante</b>", "Os dados. Filtro em todas as colunas; linhas e colunas congeladas."]])}
{tabela(["Cor", "Tipo", "Significa"],
        [["Verde (cabeçalho e aba)", TIPO["input"], "Número que vem pronto da rodagem (Python). As abas de base são verdes."],
         ["Cinza escuro (cabeçalho)", TIPO["fórmula"], "Calculado no Excel por fórmula, sobre outras células (dá para auditar clicando)."],
         ["Dourado (cabeçalho e aba Check)", TIPO["check"], "Conferência TRUE/FALSE."],
         ["Azul (aba Premissas)", TIPO["premissa"], "Números de controle que as fórmulas usam (tolerância, recorte, limites)."]])}
{caixa("A letra é sempre preta. A cor vai no fundo do cabeçalho e na aba, nunca no número. Nenhum número ou texto fica digitado "
       "dentro de fórmula: tudo aponta para a aba Premissas. Uma coluna de fórmula só fica com número quando a conta é exceção da "
       "regra, e a explicação da aba (B1) avisa.", "Regras do padrão")}
"""

# ---------- 3. perguntas ----------
s3 = tabela(["Pergunta", "Aba"],
            [["Qual a meta de BWT de cada mês (Brasil, por canal, por região)?", "Resumo BWT"],
             ["Qual a meta de cada etapa, no formato da By Step?", "By Step BR / By Step SPM / By Step por canal"],
             ["E no formato do output antigo (steps bwt_*)?", "By Step antigo BR / SPM"],
             ["Por que a meta de um step mudou de um mês para o outro?", "Variação mês a mês"],
             ["Quais estações e rotas fizeram o BWT subir ou cair, e de onde vem o número delas?", "Variação - responsáveis"],
             ["A meta da Rodagem bate com a da Initiatives e com o real?", "Meta x Initiatives x Real"],
             ["Quanto cada etapa precisa cair do real até a meta?", "Real x Meta - por etapa"],
             ["Quais rotas e SOCs mais puxam o BWT para cima?", "Real x Meta - top rotas e SOCs"],
             ["A regra de tempo de viagem erra sempre para o mesmo lado?", "Real x Meta - por regra"],
             ["Meta × real de uma rota (estrada e fila)", "Real x Meta - rotas"],
             ["E se uma iniciativa não sair? E se mudar a fila de um SOC ou uma rota virar expressa?", "Simulador - Iniciativas / Simulador - Malha"],
             ["Qual a viagem, a fila, a espera e os veículos de cada rota?", "Rotas - Meta"],
             ["Os inputs têm algum problema? Que estações estão sem meta?", "Check - Rodagem"],
             ["Por que um caminho deu X horas?", "CSV BWT por caminho (fora do Excel) + Rotas - Meta"]])
s3 += f"""
<h2>Por que aparecem números de BWT diferentes</h2>
{lista([
 "<b>Recorte:</b> BR &gt; BR (todo o Brasil) é diferente de SPM &gt; SPM (São Paulo metropolitana para ela mesma). "
 "Resumo BWT mostra Brasil e cada região; as abas By Step mostram BR e SPM.",
 "<b>Canal:</b> SPX D2D (~116h em nov/26) e Fulfillment (~71h) têm BWT bem diferentes; o total depende do % de Full.",
 "<b>Meta × real:</b> a meta usa as metas [T]; o real é a By Step. O mês em andamento é parcial (até o último dia com dado).",
 "<b>Formato:</b> By Step (KPIs M01, M24…) e By Step antigo (steps bwt_*) somam o mesmo BWT total; muda só a quebra das etapas "
 "(check \"BWT total = aba By Step antigo\").",
])}
"""


def bloco_aba(nome, extra=""):
    i = abas[nome]
    k = chave.get(nome, "")
    partes = [f"<h2>{esc(nome)}</h2>"]
    if pergunta.get(k):
        partes.append(f"<p><b>Pergunta:</b> {esc(pergunta[k])}</p>")
    if i.get("b1"):
        partes.append(f"<p>{esc(i['b1'])}</p>")
    if i.get("b2"):
        partes.append(f'<p class="pequeno">{esc(i["b2"])}</p>')
    if i.get("confere"):
        partes.append(f'<p class="pequeno"><b>O check da aba confere:</b> {esc(i["confere"])}</p>')
    partes.append(extra)
    cols = i.get("colunas") or []
    meses_pt = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
    limpas = []
    for c, t in cols:
        if len(c) >= 10 and c[:4].isdigit() and c[4] == "-":
            c = f"mês ({meses_pt[int(c[5:7]) - 1]}/{c[2:4]})"
        if limpas and limpas[-1][0] == c and limpas[-1][1] == t:
            limpas[-1][2] += 1
        else:
            limpas.append([c, t, 1])
    if limpas and nome not in ("Leia-me",):
        partes.append(tabela(["Coluna", "Tipo"], [[esc(c) + (f" <span class='pequeno'>(× {n}, uma por mês)</span>" if n > 1 else ""),
                                                    TIPO.get(t, "")] for c, t, n in limpas]))
    return "".join(partes)


by_step_extra = caixa(
    "Layout das abas By Step: para cada mês, três colunas <b>Avg time step</b> (tempo médio de quem passa na etapa), "
    "<b>% Share</b> (pedidos que passam ÷ pedidos do recorte) e <b>BWT</b> (horas ÷ pedidos do recorte = tempo × share). "
    "À direita, os blocos de <b>pedidos/dia</b> e <b>horas × pedidos/dia</b> de cada etapa, em SUMIFS na aba de base. "
    "No topo, o BWT total somando as etapas e direto dos caminhos (têm de ser iguais). No fim da aba, os <b>checks de "
    "estação</b> (quem entra = quem é processado = quem sai, ex.: SOC1 recebido = SOC1 saída) e de consistência; a linha 3 "
    "diz se todos os checks do mês estão OK.", "Como ler")
s4 = (bloco_aba("Resumo BWT") + bloco_aba("By Step BR", by_step_extra) + bloco_aba("By Step SPM") + bloco_aba("By Step por canal")
      + bloco_aba("By Step antigo BR", caixa("As linhas With Transshipment repetem o BWT da Non-transshipment e ficam fora da soma. "
                                            "Com o transbordo com tempo (26/11), as duas ficaram iguais.", "With Transshipment"))
      + bloco_aba("By Step antigo SPM") + bloco_aba("Variação mês a mês") + bloco_aba("Variação - responsáveis",
      caixa("Cada mês começa com a linha cinza <b>BWT total do recorte</b> (antes, no mês, variação). Embaixo, cada estação ou "
            "rota, do maior efeito para o menor. <b>Efeito do tempo</b> = (tempo no mês − antes) × % pedidos no mês; "
            "<b>efeito do volume</b> = tempo antes × (% no mês − % antes). A coluna <b>Fecha?</b> confere que a soma das linhas "
            "= variação do BWT. Filtre \"De onde vem o número\" por \"sem meta própria\" para ver as estações que usam a média.",
            "Como ler")))
s5 = "".join(bloco_aba(n) for n in ["Meta x Initiatives x Real", "Real x Meta - por etapa", "Real x Meta - top rotas e SOCs",
                                    "Real x Meta - por regra", "Real x Meta - rotas", "Real x Meta - detalhe"])
s6 = (bloco_aba("Simulador - Iniciativas", caixa("Digite 1 ou 0 na coluna <b>Ligada?</b> (cabeçalho verde). O BWT simulado "
                                                  "recalcula na hora, em fórmula.", "Como usar"))
      + bloco_aba("Simulador - Malha", caixa("Digite só nas colunas de cabeçalho verde: nova fila do SOC, nova viagem da rota ou "
                                              "\"Virar expressa?\" = 1. A meta de BWT de nov/26 recalcula em fórmula.", "Como usar")))
s7 = "".join(bloco_aba(n) for n in ["Rotas - Meta", "raw_meta_by_step", "raw_steps_antigos"])
s8 = "".join(bloco_aba(n) for n in ["Leia-me", "Check", "Check - Rodagem", "Premissas"])

# ---------- Excel do cenário 2027 ----------
arq = RAIZ / "saida" / "Rodagem 2027 sem melhorias 17h49.xlsx"
if not arq.exists():
    arq = RAIZ / "saida" / "Rodagem 2027 sem melhorias.xlsx"
wb = openpyxl.load_workbook(arq)
lin = []
for n in wb.sheetnames:
    lin.append([f"<b>{esc(n)}</b>", esc(str(wb[n]["B1"].value or ""))[:400]])
s9 = f"""
<p><code>saida\\Rodagem 2027 sem melhorias.xlsx</code> (gerado pelo <b>RODAR CENARIO 2027.bat</b>) segue o mesmo padrão
(A1, linha 3 de checks, cores). As abas:</p>
{tabela(["Aba", "O que mostra (B1 da aba)"], lin)}
{caixa("Comece pela <b>Resumo 2027</b>: % de Full, pedidos/dia, BWT sem sazonalidade e BWT BR e SPM de cada mês (fórmula na base). "
       "As abas <b>By Step antigo BR/SPM 2027</b> têm o step a step de cada mês, no formato da By Step antiga. A <b>Sazonalidade 2026</b> "
       "tem o fator de cada etapa em cada mês (dá para auditar). Método e resultados: PDF 1, seção 5.", "Como ler")}
"""

s10 = tabela(["Arquivo (pasta saida)", "O que tem"],
             [["BWT por caminho - todos os meses.csv", "Uma linha por caminho e mês: estações, pedidos/dia, as 35 etapas e o BWT total (separador ;, vírgula decimal)."],
              ["planilha\\Network BWT output.csv, raw_bwt.csv, raw_data_1st_SOC.csv", "Para o botão \"Rodagem → Atualizar resultado\" da planilha oficial."],
              ["*.parquet", "Cada tabela completa (malha, rotas, caminhos, by_step_meta, metas_estacoes, socs_primeiro_mes...)."],
              ["checagens.xlsx", "Só quando a rodagem para com ERRO."]])

secoes = [("1", "Visão geral: as 27 abas e a pergunta de cada uma", s1, False), ("2", "Como ler qualquer aba (o padrão)", s2, False),
          ("3", "Qual aba abrir para cada pergunta", s3, False), ("4", "META: a meta de BWT", s4, False),
          ("5", "REAL x META: onde o real está longe da meta", s5, False), ("6", "SIMULADORES", s6, False),
          ("7", "BASES: os números que vêm da rodagem", s7, False), ("8", "Comece aqui: Leia-me, Check, Check - Rodagem e Premissas", s8, False),
          ("9", "O Excel do cenário 2027", s9, False), ("10", "Os arquivos ao lado do Excel", s10, False)]
print(documento("4. Rodagem de Malha 2.0 - O Excel de saída aba por aba.pdf", "Rodagem de Malha 2.0 · O Excel de saída aba por aba",
                "Rodagem de Malha 2.0 · Guia do Excel", "O Excel de saída aba por aba",
                "O que cada aba mostra, de onde vem cada coluna e o que os checks conferem",
                "<p><b>Base:</b> <code>saida\\Rodagem de Malha 2026-11-26.xlsx</code> (descrições, fontes e colunas lidas do próprio arquivo).</p>",
                secoes))
