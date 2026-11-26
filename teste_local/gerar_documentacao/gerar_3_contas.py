"""PDF 3: como a meta é calculada — contas passo a passo (reaproveita as contas de rota de 22/11, conferidas em 26/11)."""
import json
import re

from docgen import AQUI, caixa, conta, documento, lista, tabela

d = json.loads((AQUI / "caps_tecnicos.json").read_text(encoding="utf-8"))
ex73 = json.loads((AQUI / "ex73.json").read_text(encoding="utf-8"))["ex73"]
cf = {k.split(" ")[0][:2].rstrip("ACEÁÉO"): v for k, v in d["cf"].items()}
ct = {k[:1]: v for k, v in d["ct"].items()}
cf = {re.match(r"\d+", k).group(): v for k, v in d["cf"].items()}
ct = {re.match(r"\d+", k).group(): v for k, v in d["ct"].items()}

NOMES = [("Meta x Realizado", "Real x Meta - detalhe"), ("Ponte do BWT", "Real x Meta - por etapa"),
         ("Onde atacar", "Real x Meta - top rotas e SOCs"), ("Regra x Real", "Real x Meta - por regra"),
         ("Rotas meta x real", "Real x Meta - rotas"), ("Rodagem x Initiatives x Real", "Meta x Initiatives x Real"),
         ("Simulador de malha", "Simulador - Malha"), ("Simulador de iniciativas", "Simulador - Iniciativas"),
         ("aba Meta By Step", "aba By Step por canal"), ("aba Checagens", "aba Check - Rodagem"),
         ("aba BWT por etapa", "abas By Step BR e By Step SPM"), ("Aba BWT por etapa", "Abas By Step BR e By Step SPM"),
         ("aba Resumo", "aba Resumo BWT"), ("Aba Resumo", "Aba Resumo BWT")]


def corpo(h, novo_num, trocas=(), nomes=True):
    h = re.sub(r"^<section[^>]*>\s*(<h1[^>]*>.*?</h1>)?", "", h.strip(), flags=re.S)
    h = re.sub(r"</section>\s*(<!--.*?-->\s*)*$", "", h.strip(), flags=re.S)
    h = re.sub(r"(<h2[^>]*>)\s*\d+\.(\d+)", lambda m: f"{m.group(1)}{novo_num}.{m.group(2)}", h)
    for a, b in trocas:
        assert a in h, (novo_num, a[:70])
        h = h.replace(a, b)
    if nomes:
        for a, b in NOMES:
            h = h.replace(a, b).replace(b.replace("aba ", "aba ").replace(" BWT BWT", " BWT"), b)
        h = h.replace("Resumo BWT BWT", "Resumo BWT")
    return h


# ---------- 1. A ideia ----------
s1 = f"""
<p>A meta de BWT é montada em três passos:</p>
{conta("1. Para cada caminho da demanda (ex.: FMH-FRC-01 > SOC-PR4 > SOC-PR1 > HUB-LPR-20 > XPT-APU-01):\n"
       "     BWT do caminho = soma das etapas  (tempo de cada estação + tempo de cada viagem)\n"
       "       • tempo de estação = meta [T] da estação no mês (abas das áreas)\n"
       "       • tempo de viagem  = tempo final da rota (TTFinal) = viagem + fila no destino\n"
       "2. Para o mês e o recorte (Brasil, SPM, canal, região):\n"
       "     BWT do mês = Σ (BWT do caminho × pedidos/dia do caminho) ÷ Σ pedidos/dia\n"
       "3. Por etapa (visão By Step):\n"
       "     BWT da etapa = tempo médio da etapa × % dos pedidos que passam nela;  soma das etapas = BWT do mês")}
{tabela(["Capítulo", "O que explica"],
        [["2", "Como os caminhos são montados (a malha)"], ["3 a 9", "A conta de cada rota: distância, horas, paradas, expressa, fila, tempo final, veículos"],
         ["10", "As metas das estações (de onde vem cada número e o que acontece quando falta)"],
         ["11", "O SOC: as duas etapas, o transbordo e o SOC novo"],
         ["12", "Um caminho real, conta por conta"], ["13", "Do caminho para o BWT do mês e para a By Step"],
         ["14", "A variação de um mês para o outro (quem fez subir ou cair)"],
         ["15", "As checagens"], ["16", "O cenário 2027 sem melhoria na malha"], ["17", "Todos os números fixos e onde mudar"]])}
"""

# ---------- 10. Metas das estações ----------
s10 = f"""
<p>Cada etapa de estação tem uma aba de meta [T], mantida pela área dona. A regra é sempre a mesma:</p>
{conta("meta da estação no mês = aba [T] da etapa → linha da estação (coluna \"code\") → coluna do mês (ex.: 2026-11-01)\n"
       "se não tem linha, ou o valor está vazio, não é número, ou é 0 (não existe tempo zero):\n"
       "    meta = MÉDIA das estações daquela aba naquele mês\n"
       "    (SOC: × fator de SOC novo, se o SOC for novo — capítulo 11)")}
{tabela(["Caso", "Regra"],
        [["[T] 1.0 APT e [T] 2.0 Dropoff", "Valor único para todo caminho SPX: a 1ª linha da aba (\"All\" / LT*Share), no mês. "
          "Mês sem valor (vazio ou 0): o último mês anterior com valor. Caminho de FBS: 0."],
         ["[T] 2.0 na visão By Step (M07)", "A 1ª linha (LT*Share = tempo diluído em todos os pedidos SPX) entra no BWT. Na visão By Step ela é aberta "
          "em Target LT (linha 2) × Target Share (linha 3): ex. nov/26 4,00h × 48% = 1,92h. O BWT não muda; o % e o tempo ficam comparáveis com o By Step real."],
         ["[T] 2.1 Pickup → recebido", "Pela FMH do caminho; sem FMH, pelo SOC1. A média não conta o FMH-PHP."],
         ["[T] 3.0.1 e 3.0.2 (FMH)", "Uma linha por FMH e mês (period_start). Valor vazio: média da coluna inteira. FMH sem linha no mês: média do mês, sem FMH-PHP nem FBS."],
         ["[T] 3.1 FBS", "Pelo FBS de origem; sem meta: média."],
         ["[T] 4.0 e 4.2 (SOC)", "Capítulo 11."],
         ["[T] 4.9, 5.0, 5.1.0/5.1.1 (HUB)", "Pelo HUB do caminho. 5.1.1 se o caminho tem XPT depois do HUB, senão 5.1.0."],
         ["[T] 5.9, 6.0, 7.1 (XPT) e 7.0 (entrega do HUB)", "Pelo XPT ou HUB. Tem XPT: entrega pelo XPT (7.1) e 7.0 = 0; sem XPT: 7.0 e 7.1 = 0."],
         ["[T] 8 (aeroporto no lugar de um SOC)", "A meta do aeroporto ÷ 2: metade em recebido → embalado, metade em embalado → saída."],
         ["Código com \"-X\" ou \"(XD)\"", "O sufixo é tirado antes de procurar (HUB-LMA-01-X → HUB-LMA-01)."],
         ["Viagem HUB → XPT com 0 km", "Usa o tempo da rota; sem rota, o tempo mínimo (1h, premissa tt_min_h). Não existe viagem de 0h."]])}
{caixa("A aba <b>Check - Rodagem</b> lista toda estação usada pela demanda sem meta própria (aba, mês e pedidos/dia), do maior "
       "volume para o menor, e toda meta 0. Em nov/26 o maior caso é o SOC-SP8 na [T] 2.1 (1,1 milhão de pedidos/dia usam a média).",
       "Onde ver quem usou a média")}
"""

# ---------- 11. SOC ----------
s11 = f"""
<h2>11.1 As duas etapas e a posição do SOC</h2>
{conta("Para cada SOC do caminho (SOC1, SOC2, SOC3, SOC4):\n"
       "  H = recebido → embalado  = meta [T] 4.0 do SOC no mês\n"
       "  I = embalado → saída     = meta [T] 4.2 do SOC no mês\n"
       "  depois do SOC: J = viagem até o próximo SOC (TTFinal) ou K = viagem até o HUB/XPT (TTFinal)\n"
       "Nov/26, médias das abas: [T] 4.0 = 8,34h · [T] 4.2 = 10,63h (27 SOCs com meta)")}
<p>FMH no lugar de um SOC usa as metas de FMH (3.0.1 e 3.0.2). Aeroporto usa a [T] 8 ÷ 2 (capítulo 10). Na visão By Step, o SOC1
vira os KPIs M24/M25, o SOC2 M27/M28 e o SOC3 em diante M30/M31.</p>
<h2>11.2 A ordem para achar o número</h2>
{tabela(["Ordem", "Situação", "Número usado", "Exemplo nov/26"],
        [["1", "SOC com meta própria na aba (valor > 0)", "A meta dele", "SOC-SP8: 8,2h e 10,5h"],
         ["2", "SOC antigo sem meta (vazio ou 0)", "Média do mês da aba", "—"],
         ["3", "SOC novo sem meta", "Média do mês da aba × fator de SOC novo", "SOC-SP26: 8,34 × 1,4 = 11,68h e 10,63 × 1,4 = 14,89h"]])}
<h2>11.3 Transbordo (XD)</h2>
{conta("SOC marcado \"(XD)\" no caminho (transbordo):\n"
       "  antes (software antigo): H = 0h\n"
       "  agora:                   H = meta [T] 4.0 do próprio SOC (a mesma regra da ordem acima)\n"
       "  por quê: no real, 99,04% dos pacotes recebidos num SOC são embalados (set–nov/26, tempo real por estação)\n"
       "Exemplo nov/26: SOC-SP8 > SOC-SC1(XD) > HUB-LSC-20 → SC1 recebido → embalado = 8,5h (antes 0h)\n"
       "Efeito: +1,43h (set/26), +1,42h (out/26), +1,47h (nov/26) no BWT BR > BR")}
<p>Premissa <code>[bwt] xd_com_recebido_embalado = true</code>. A coluna "_full" (o total XD) já fazia essa conta e agora fica
igual à coluna normal. Nas abas By Step, com isso, quem entra no SOC = quem sai, e isso virou check (M24 = M25, M27 = M28, M30 = M31).</p>
<h2>11.4 SOC novo: a curva</h2>
{conta("idade do SOC no mês k = meses desde o 1º mês com volume real (base tempo_real_estacoes, jan–nov/26)\n"
       "   o 1º mês com volume é o mês 1; SOC que não aparece no real = recém-aberto (mês 1);\n"
       "   SOC que já operava em jan/26 (início da base) = antigo (fator 1,0)\n"
       "fator = 1,4 nos meses 1 a 4 · 1,3 nos meses 5 e 6 · 1,2 no mês 7 · 1,0 do mês 8 em diante\n"
       "meta do SOC novo sem meta = média do mês da aba × fator (nas duas etapas, 4.0 e 4.2)")}
<p><b>Como a curva foi medida:</b> para cada um dos 13 SOCs abertos em 2026 e cada mês, tempo real do SOC (recebido → saída)
÷ tempo médio real dos SOCs antigos no mesmo mês (ponderado pelos pacotes); depois, média ponderada pelos pacotes por faixa de idade:
1,41 (meses 1–4, 13 SOCs), 1,29 (5–6, 7 SOCs), 1,19 (mês 7, 3 SOCs), 1,04 (8+, 3 SOCs). Em SP os novos ficaram em 1,95×; fora de SP, 1,07×.
Detalhe e exemplos no PDF 1, seção 3.4. Premissa <code>[soc_novo] fatores_por_mes</code>.</p>
{caixa("A curva só entra em SOC <b>sem meta própria</b>. Em nov/26: SOC-SP26 (meta 0 na 4.2 e vazia na 4.0) e SOC-SP11, SP12 e PR6 "
       "(estão na demanda, ainda não operam). Efeito: +0,19h em nov/26 (+0,60h em set/26, quando vários SOCs novos ainda "
       "não tinham meta). Sem o arquivo <code>tempo_real_estacoes.csv</code>, fica só a média (aviso na Check - Rodagem).", "Quando entra")}
"""

# ---------- 12. exemplo ----------
s12 = corpo(ex73, "12", nomes=False)
s12 = re.sub(r"<h2[^>]*>\s*12\.3 Exemplo real, conta por conta</h2>", "", s12)
s12 = s12.replace("12.4 O que mais cada caminho recebe", "12.1 O que mais cada caminho recebe")
s12 = s12.replace("Números da rodada de 22/11", "Números da rodada de 26/11 (iguais aos de 22/11)")
s12 = ("<p>Conferido na rodada de 26/11/2026: o caminho dá exatamente os mesmos números (as regras novas não mexem nele: "
       "não tem transbordo nem SOC sem meta).</p>" + s12)

# ---------- 13. do caminho ao mês ----------
s13 = corpo(ct["7"], "13", [("110,26", "112,17")]) + corpo(cf["8"], "13x", [
    ("<b>110,26h</b> (4,59 dias)", "<b>112,17h</b> (4,67 dias)")])
s13 = s13.replace("13x.", "13.")
s13 = re.sub(r"(<h2[^>]*>)13\.(\d+)", lambda m: m.group(1) + "13." + m.group(2), s13)

# ---------- 14. variação ----------
s14 = f"""
<h2>14.1 Variação mês a mês (por step)</h2>
{conta("para cada step, entre o mês anterior (0) e o mês (1):\n"
       "  média do step = Σ tempo(onde) × peso(onde)      peso = pedidos que passam ali ÷ pedidos do step\n"
       "  parte \"o tempo da estação/rota mudou\" = Σ (tempo₁ − tempo₀) × peso₁\n"
       "  parte \"o volume mudou entre estações\"  = Σ tempo₀ × (peso₁ − peso₀)\n"
       "  tempo + volume = variação do step (exato; é um check da aba)\n"
       "pede explicação se: % pedidos no step ≥ 1% e (|variação| > 1h ou > 15%)")}
<h2>14.2 Variação - responsáveis (por estação e rota, no BWT total)</h2>
{conta("q = pedidos que passam na estação/rota ÷ pedidos do recorte;   h = tempo médio ali\n"
       "  efeito do tempo  = (h₁ − h₀) × q₁\n"
       "  efeito do volume = h₀ × (q₁ − q₀)\n"
       "  Σ efeitos de todas as estações e rotas = BWT₁ − BWT₀ (exato; check \"Fecha?\")\n"
       "Exemplo BR > BR, out/26 → nov/26: 104,83h → 112,17h = +7,34h\n"
       "  meta da estação mudou +6,57h (APT +2,32h · 1º SOC +2,69h · 2º SOC +1,39h ...)\n"
       "  volume mudou de lugar +0,98h · estação/rota que entrou +0,65h · que saiu −1,01h")}
<p>Estação ou rota que só existe num dos meses usa o tempo do outro mês (entra toda no efeito do volume). Efeitos menores que
0,001h viram uma linha "outros".</p>
"""

# ---------- 15. checagens ----------
s15 = corpo(cf["3"], "15") + corpo(cf["11"], "15y")
s15 = re.sub(r"(<h2[^>]*>)15y\.(\d+)", lambda m: m.group(1) + "15." + str(int(m.group(2)) + 3), s15)
s15 = re.sub(r"Em 22/11, os (<b>)?18 passaram", r"Em 26/11/2026, os \g<1>38 passaram", s15)
s15 = re.sub(r"aba (<b>)?Checagens", r"aba \g<1>Check - Rodagem", s15)
s15 += caixa(lista([
    "<b>meta zero em estação usada pela demanda</b> (AVISO): a rodagem tratou o 0 como vazio e usou a média.",
    "<b>estação sem meta própria</b> (AVISO): lista estação × aba × mês com os pedidos/dia; SOC usa média × curva de SOC novo.",
    "<b>LT*Share ≠ Target LT × Target Share</b> na [T] 2.0 (AVISO): as linhas da aba mudaram de lugar.",
    "<b>sem a base de tempo real por estação</b> (AVISO): SOC sem meta usa só a média, sem a curva.",
    "No Excel: <b>SOC recebido = SOC saída</b> nas abas By Step e <b>soma dos responsáveis = variação do BWT</b>.",
]), "Checagens novas de 26/11/2026")

# ---------- 16. cenário 2027 ----------
s16 = f"""
{conta("Para cada mês m de 2027 (jan a nov):\n"
       "1. Volume: para cada grupo g = canal × estado de origem × estado de destino\n"
       "     share_m(g) = pedidos do forecast S&OP no grupo ÷ pedidos do mês (Full = premissa da planilha BWT Targets)\n"
       "     pedidos/dia do caminho = (pedidos do caminho hoje ÷ pedidos do grupo hoje) × share_m(g) × pedidos/dia do mês\n"
       "     pedidos/dia do mês = pedidos/dia de nov/26 × (forecast do mês por dia ÷ forecast de dez/26 por dia)\n"
       "2. Inputs: metas [T], APT, dropoff e fila = os de nov/26; rotas e expressas = as de nov/26\n"
       "3. Calcula o BWT de cada caminho (as mesmas contas deste documento)\n"
       "4. Sazonalidade: horas de cada step × fator(step, m)\n"
       "     tempo real do step em 2026 (By Step, jan–nov) → linha da tendência (robusta: mediana das inclinações)\n"
       "     sazonalidade(m) = real(m) ÷ linha(m);   fator(step, m) = sazonalidade(m) ÷ sazonalidade(nov)\n"
       "     (limitado entre 0,5 e 2,0; sem realizado: 1,0)")}
{tabela(["Detalhe", "Como ficou"],
        [["Estação nova do forecast (HUB-LSP-156, SOC-PR6...)", "Entra no estado dela, pelo código (HUB-L<b>SP</b>-156 → SP; SOC-<b>PR</b>6 → PR)"],
         ["Destino 3PL", "Fica fora (como na Rodagem)"],
         ["Nov/27 pela metade no forecast", "A proporção entre grupos vale; o nível de pedidos/dia usa out/27"],
         ["Curva de SOC novo", "Pela idade do SOC no mês de 2027 (os de 2026 vão amadurecendo)"],
         ["Onde está", "<code>teste_local/cenario_2027_sem_melhorias.py</code> e <code>malha/cenario.py</code>; roda com RODAR CENARIO 2027.bat"]])}
"""

s17 = corpo(ct["9"], "17")
novas = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in [
    ("Não existe tempo zero", "zero_e_vazio = true", "[entradas]"),
    ("Transbordo com tempo", "xd_com_recebido_embalado = true", "[bwt]"),
    ("Curva de SOC novo", "fatores_por_mes = [1.4, 1.4, 1.4, 1.4, 1.3, 1.3, 1.2]", "[soc_novo]"),
    ("Linhas da [T] 2.0", "linha_target_lt = 2 · linha_target_share = 3 · pct_dropoff_padrao = 0.45", "[by_step]")])
k = s17.rfind("</tbody>")
if k > 0:
    s17 = s17[:k] + novas + s17[k:]

secoes = [("1", "A ideia: a meta em três passos", s1, False),
          ("2", "Como os caminhos são montados", corpo(cf["4"], "2"), False)]
nomes_ct = {"1": "A conta de uma rota, do começo ao fim", "2": "A distância (km)", "3": "As horas dirigindo",
            "4": "As paradas e o tempo de viagem pela fórmula", "5": "A expressa", "6": "A fila no destino e o tempo final da rota",
            "8": "E os veículos? (não entram no BWT)"}
for i, (kk, t) in enumerate(nomes_ct.items(), start=3):
    secoes.append((str(i), t, corpo(ct[kk], str(i)), False))
secoes += [("10", "As metas das estações", s10, False), ("11", "O SOC", s11, False),
           ("12", "Um caminho real, conta por conta", s12, False), ("13", "Do caminho para o BWT do mês", s13, False),
           ("14", "A variação de um mês para o outro", s14, False), ("15", "As checagens", s15, False),
           ("16", "O cenário 2027 sem melhoria na malha", s16, False), ("17", "Todos os números fixos e onde mudar", s17, False)]
print(documento("3. Rodagem de Malha 2.0 - Como a meta é calculada.pdf", "Rodagem de Malha 2.0 · Como a meta é calculada",
                "Rodagem de Malha 2.0 · Conta por conta", "Como a meta é calculada",
                "Cada número do BWT, com a fórmula e um exemplo real da rodada",
                "<p><b>Para:</b> quem precisa auditar ou explicar um número. Exemplos da rodada de 26/11/2026 (demanda S&amp;OP set–nov/26).</p>",
                secoes))
