"""PDF 6: Inputs e premissas — tudo o que entra na conta do BWT e as regras da ferramenta, com exemplo real e
quanto o BWT muda se a regra mudar.
Exemplos conferidos em 30/11/2026 nos arquivos de saida/ da rodada de 26/11 (bwt_caminhos, rotas, malha) e em
dados_reais/pronto. "Se mudar": sens_premissas.json, gerado trocando uma premissa por vez só em memória
(malha → rotas → BWT refeitos), sem gravar nada; BWT BR > BR (SPX D2D + Fulfillment D2D, sem CB)."""
import json

import docgen
from docgen import AQUI, caixa, conta, documento, lista, num, tabela

docgen.VERSAO = "Versão de 30/11/2026"

S = json.loads((AQUI / "sens_premissas.json").read_text(encoding="utf-8"))
MES = "2026-11"
BASE = S["base"]["bwt"][MES]


def d(vid):
    """Quanto o BWT de nov/26 muda no teste `vid` (h)."""
    return S[vid]["delta"][MES]


def dh(vid, casas=2):
    v = d(vid)
    if abs(v) < 0.005:
        return "<b>0,00h</b> (não muda)"
    return f"<b>{'+' if v > 0 else '−'}{num(abs(v), casas)}h</b>"


def ficha(linhas):
    return '<div class="ficha">' + "".join(f"<b>{a}</b><div>{b}</div>" for a, b in linhas) + "</div>"


def exemplo(titulo, corpo):
    return f'<div class="exemplo"><span class="tit">{titulo}</span>{corpo}</div>'


def formula(t):
    return f'<div class="formula">{t}</div>'


NOVA = '<span class="tag aviso">nova na Rodagem 2.0</span>'
ANTES = '<span class="tag nao">já existia antes da 2.0</span>'

# ---------- 1. Resumo ----------
INPUTS_RANK = [  # PDF 5, seção 6.1 (rodada de 26/11, nov/26)
    ("+1h em todas as metas de SOC recebido → embalado (aba [T] 4.0)", "Input (meta da área)", 1.57),
    ("+1h em todas as metas de SOC embalado → saída (aba [T] 4.2)", "Input (meta da área)", 1.57),
    ("+1h no tempo de todas as viagens", "Input (cadastro de rotas)", 2.0),
    ("+1h na fila de todos os SOCs (aba [T] 4.1)", "Input (meta da área)", 1.0),
    ("+1h na meta do seller, APT (aba [T] 1.0)", "Input (meta da área)", 0.92),
    ("+1h na entrega pelo HUB (aba [T] 7.0)", "Input (meta da área)", 0.77),
]
PREM_RANK = ["xd_off", "socnovo_off", "fila_soc_hub", "desc_15", "desc_11", "vel_70", "exp_off", "exp_900", "exp_600",
             "vel_82", "troca_2", "curto_1", "ttmin_2", "zero_off", "sem_fixo", "fila_ns_4", "hav_16", "hav_12",
             "php_in", "saida_soc"]
rank = [(desc, tipo, v) for desc, tipo, v in INPUTS_RANK]
rank += [(S[k]["desc"], "Premissa da ferramenta", d(k)) for k in PREM_RANK]
rank.sort(key=lambda x: -abs(x[2]))


def fmt_delta(v):
    if abs(v) < 0.005:
        return "0,00h"
    return f"{'+' if v > 0 else '−'}{num(abs(v), 2)}h"


s1 = f"""
<div class="kpis">
 <div><div class="rot">BWT de nov/26 (BR &gt; BR) na rodada de 26/11</div><div class="grande">{num(BASE, 2)}h</div>
 <div class="pequeno">É a base de todas as contas deste documento</div></div>
 <div><div class="rot">Maior efeito de uma premissa da ferramenta</div><div class="grande">{fmt_delta(d('exp_off'))}</div>
 <div class="pequeno">Sem o selo de expressa para rota de 750 km ou mais (seção 5.3)</div></div>
 <div><div class="rot">Mudar toda a regra de caminhões e espera para sair do SOC</div><div class="grande">{fmt_delta(d('saida_soc'))}</div>
 <div class="pequeno">Essa regra não entra no BWT (seção 7)</div></div>
</div>
{lista([
 "<b>O que mais mexe são as metas das áreas e três regras da ferramenta.</b> Somar 1h nas metas de SOC sobe o BWT em 1,57h "
 f"por aba. As três regras: o selo de expressa por distância (sem ele, {fmt_delta(d('exp_off'))}), o tempo de embalar no SOC "
 f"de transbordo (sem ele, {fmt_delta(d('xd_off'))}) e não ter fila na chegada ao HUB (com 2h de fila, {fmt_delta(d('fila_soc_hub'))}). "
 f"Os números da fórmula por km (velocidade, descansos, paradas) mexem no máximo {num(abs(d('vel_70')), 2)}h cada.",
 "<b>Hoje quase todas as abas de meta têm o mesmo número para todas as estações.</b> Coleta, FMH, HUB e XPT têm um valor "
 "só para o Brasil em nov/26. Só as abas de SOC têm meta diferente por estação. Por isso as regras de \"estação sem meta\" "
 "só fazem diferença no SOC.",
 "<b>A espera para sair do SOC não entra no BWT.</b> As 12h, o mínimo de 4h, os 70% e os 1.000 pedidos só servem para "
 "a aba Rotas - Meta. No BWT, o tempo de embalado → saída do SOC é a meta da área de SOC (aba [T] 4.2).",
])}
<h2>1.1 O que mais mexe no BWT de nov/26</h2>
<p>Cada linha é um teste: mudei uma coisa só, refiz a conta inteira (malha, rotas e BWT) e comparei com {num(BASE, 2)}h.
As linhas de input vêm do PDF 5 (seção 6.1); as de premissa foram testadas para este documento.</p>
{tabela(["O que muda", "Tipo", "Efeito no BWT"], [[a, b, fmt_delta(v)] for a, b, v in rank], num_cols=(2,))}
"""

# ---------- 2. Como o BWT é montado ----------
etapas = [
    ["Seller: pago → coleta ou dropoff (APT)", "Número único para o Brasil ([T] 1.0)", "Último mês anterior com valor. Full = 0h"],
    ["Dropoff → coleta", "Número único ([T] 2.0, linha LT × Share)", "Último mês anterior com valor. Full = 0h"],
    ["Coleta → recebido no FMH ou no 1º SOC", "Por estação ([T] 2.1)", "Média da aba no mês. Full = 0h"],
    ["Full: processamento no FBS", "Por FBS ([T] 3.1)", "Média da aba no mês"],
    ["FMH: recebido → embalado e embalado → saída", "Por FMH ([T] 3.0.1 e 3.0.2)", "Média da aba, sem FMH-PHP e FBS"],
    ["Cada viagem (FMH → SOC, SOC → SOC, SOC → HUB...)", "Tempo da rota = fila no destino + viagem", "Seções 5 e 6"],
    ["SOC: recebido → embalado", "Por SOC ([T] 4.0)", "Média da aba × fator de SOC novo"],
    ["SOC: embalado → saída", "Por SOC ([T] 4.2)", "Média da aba × fator de SOC novo"],
    ["HUB: chegou → descarregou → recebido", "Por HUB ([T] 4.9 e 5.0)", "Média da aba no mês"],
    ["HUB: recebido → saída", "Por HUB: para o XPT ([T] 5.1.1) ou para a entrega ([T] 5.1.0)", "Média da aba no mês"],
    ["XPT: chegou → recebido → saída", "Por XPT ([T] 5.9 e 6.0)", "Média da aba no mês"],
    ["Entrega: saiu → 1ª tentativa", "Pelo XPT ([T] 7.1) se o caminho tem XPT; senão pelo HUB ([T] 7.0)", "Média da aba no mês"],
    ["Etapa que o caminho não tem", "—", "0h"],
]
s2 = f"""
{formula("BWT do caminho = soma do tempo de cada etapa por onde o pedido passa\n"
         "BWT do mês     = média dos caminhos, pesada pelos pedidos/dia de cada um")}
<p>Cada etapa tem uma fonte de tempo e uma regra para quando a fonte está vazia:</p>
{tabela(["Etapa", "De onde vem o tempo", "Se faltar"], etapas)}
{exemplo("Exemplo real: SOC-SP8 > SOC-SC1(XD) > HUB-LSC-20, nov/26 (9.245 pedidos/dia)", conta(
 "  Seller (APT)                       28,10h   número único de nov/26\n"
 "+ Dropoff → coleta                    1,92h   número único de nov/26\n"
 "+ Coleta → recebido no SOC-SP8        5,14h   SOC-SP8 não tem linha na [T] 2.1 → média da aba\n"
 "+ SOC-SP8: recebido → embalado        8,20h   [T] 4.0\n"
 "+ SOC-SP8: embalado → saída          10,50h   [T] 4.2\n"
 "+ Viagem SOC-SP8 → SOC-SC1           15,00h   tempo da rota (fila no SOC-SC1 + viagem)\n"
 "+ SOC-SC1: recebido → embalado        8,50h   [T] 4.0 (conta mesmo sendo transbordo, seção 4.5)\n"
 "+ SOC-SC1: embalado → saída          10,70h   [T] 4.2\n"
 "+ Viagem SOC-SC1 → HUB-LSC-20         2,00h   tempo da rota (sem fila: chega em HUB)\n"
 "+ HUB: chegou → descarregou           2,10h   [T] 4.9\n"
 "+ HUB: descarregou → recebido         1,90h   [T] 5.0\n"
 "+ HUB: recebido → saída p/ entrega    5,60h   [T] 5.1.0 (o caminho não tem XPT)\n"
 "+ Entrega: saiu → 1ª tentativa        5,89h   [T] 7.0\n"
 "= BWT do caminho                    105,55h"))}
"""

# ---------- 3. Os inputs ----------
metas_tab = [  # média e peso: PDF 5 seção 6.1; valores diferentes: dados_reais/pronto, nov/26
    ["Seller: pago → coleta/dropoff (APT)", "[T] 1.0", "28,10h", "1 (Brasil)", "92%", "+0,92h"],
    ["Dropoff → coleta", "[T] 2.0", "1,92h", "1 (Brasil)", "92%", "+0,92h"],
    ["Coleta → recebido no FMH/SOC", "[T] 2.1", "5,14h", "1 em 77 linhas", "92%", "+0,92h"],
    ["FMH: recebido → embalado", "[T] 3.0.1", "2,64h", "1 em 71 linhas", "33%", "+0,33h"],
    ["FMH: embalado → saída", "[T] 3.0.2", "7,14h", "1 em 71 linhas", "33%", "+0,33h"],
    ["Full: processamento no FBS", "[T] 3.1", "14,05h", "2 em 5 linhas", "8%", "+0,08h"],
    ["<b>SOC: recebido → embalado</b>", "[T] 4.0", "8,34h", "<b>11 em 32 linhas</b>", "157%", "<b>+1,57h</b>"],
    ["<b>SOC: embalado → saída</b>", "[T] 4.2", "10,63h", "<b>6 em 31 linhas</b> (um é o 0 do SOC-SP26)", "157%", "<b>+1,57h</b>"],
    ["Fila na chegada ao SOC", "[T] 4.1", "3,92h", "por SOC (26 linhas)", "≈ 98%", "≈ +1,0h"],
    ["HUB: chegou → descarregou", "[T] 4.9", "2,10h", "1 em 256 linhas", "82%", "+0,82h"],
    ["HUB: descarregou → recebido", "[T] 5.0", "1,90h", "1 em 256 linhas", "82%", "+0,82h"],
    ["HUB: recebido → saída p/ entrega", "[T] 5.1.0", "5,60h", "1 (120 das 359 linhas vazias)", "77%", "+0,77h"],
    ["HUB: recebido → saída p/ XPT", "[T] 5.1.1", "5,63h", "1 (120 das 359 linhas vazias)", "5%", "+0,05h"],
    ["XPT: chegou → recebido", "[T] 5.9", "2,80h", "1 em 364 linhas", "23%", "+0,23h"],
    ["XPT: recebido → saída p/ entrega", "[T] 6.0", "7,66h", "1 em 364 linhas", "23%", "+0,23h"],
    ["Entrega pelo HUB", "[T] 7.0", "5,89h", "1 em 254 linhas", "77%", "+0,77h"],
    ["Entrega pelo XPT", "[T] 7.1", "4,10h", "1 em 364 linhas", "23%", "+0,23h"],
    ["Aeroporto: recebido → voo", "[T] 8", "6,74h", "2 em 23 linhas", "0%", "0h"],
]
fontes_tt = [
    ["1º Planilha oficial de expressas", "296", "22,1%", "Tempo copiado da planilha"],
    ["2º New TT (status ATIVA ou A INICIAR)", "1.510", "62,9%", "Tempo copiado da planilha"],
    ["3º Fórmula por km, rota normal", "917", "11,0%", "Calculado pela distância (seção 5.4)"],
    ["3º Fórmula por km, rota expressa", "93", "3,2%", "Calculado pela distância (seção 5.4)"],
    ["Ajuste manual (express_route_mngmt)", "13", "0,5%", "Tira o selo de expressa (seção 5.6)"],
    ["Valor fixo no código", "1", "0,3%", "SOC-SP6 > HUB-LAM-02 = 47h (seção 5.7)"],
]
s3 = f"""
<p>São três tipos de input. Cada um entra na conta de um jeito diferente:</p>
{tabela(["Input", "O que diz", "Entra na conta como"],
        [["<b>Forecast (demanda S&amp;OP)</b>", "Por quais caminhos os pedidos passam e quantos pedidos/dia em cada um", "O <b>peso</b> de cada caminho na média"],
         ["<b>Metas das áreas (abas [T] da Inputs Rodagem)</b>", "Quanto tempo cada etapa leva dentro de uma estação", "As <b>horas</b> somadas no caminho"],
         ["<b>Cadastro de rotas</b> (expressas, New TT, distâncias)", "Quanto tempo leva cada viagem", "As <b>horas</b> de viagem"]])}

<h2>3.1 Forecast: quem entra e quem fica fora da conta</h2>
<p>A demanda de nov/26 tem 7.733.404 pedidos/dia. A conta do BWT usa 7.385.689. A diferença sai assim:</p>
{tabela(["Etapa", "Pedidos/dia", "Regra"],
        [["Demanda S&amp;OP de nov/26", "7.733.404", "1ª data de cada mês (a demanda de nov/26 tem só 01/11)"],
         ["− Destino \"3PL\"", "− 20.247", "Caminho que termina em \"3PL\", sem HUB ou XPT no fim (ex.: SOC-SP8 > SOC-SP2 > 3PL). Sai da conta"],
         ["− Origem Cross Border", "− 327.378", "Origem FMH-VCP, FMH-GIG ou FMH-GRU. Sai da conta"],
         ["− Caminho fora do padrão", "− 91", "67 caminhos que não cabem em FMH + até 4 SOCs + HUB + XPT"],
         ["− Trecho sem distância", "0", "Sem km cadastrado nem coordenada: caminho sai da conta (hoje nenhum)"],
         ["<b>= Pedidos na conta do BWT</b>", "<b>7.385.689</b>", ""]], num_cols=(1,), tot=(5,))}

<h2>3.2 Metas das áreas</h2>
<p>"Valores diferentes" conta quantos números distintos a aba tem em nov/26. "Passam" é o % dos pedidos que passam pela
etapa (SOC passa de 100% porque o pedido passa por mais de um SOC). A última coluna responde: se todas as metas da aba
subirem 1h, quanto sobe o BWT?</p>
{tabela(["Etapa", "Aba", "Média nov/26", "Valores diferentes", "Passam", "+1h na aba"], metas_tab, num_cols=(2, 4, 5))}
{caixa("Em nov/26, coleta, FMH, HUB, XPT e entrega têm <b>o mesmo número para todas as estações</b>. Na prática, a meta "
       "dessas etapas é um número para o Brasil. Só as abas de SOC ([T] 4.0 e 4.2) têm meta por estação, e mesmo assim "
       "parecida: de 8,15h a 8,90h na 4.0 e de 10,5h a 11,0h na 4.2.", "O que isso quer dizer")}

<h2>3.3 Cadastro de rotas</h2>
<p>O tempo de cada viagem sai da primeira fonte que tiver a rota (detalhe na seção 5.2). Em nov/26:</p>
{tabela(["Fonte do tempo de viagem", "Rotas", "% do volume das rotas", "Como entra"], fontes_tt, num_cols=(1, 2))}
<p class="pequeno">% do volume das rotas = pedidos/dia que passam em cada rota, somados. Um pedido que faz três viagens conta três vezes.</p>
<p>A distância de cada rota vem da base de distâncias cadastradas em <b>99,9% do volume</b> (2.825 das 2.830 rotas). As
outras 5 usam a linha reta entre as estações × 1,4 (seção 5.1).</p>

<h2>3.4 Inputs que não mudam o BWT</h2>
{tabela(["Input", "Para que serve", "Muda o BWT?"],
        [["Capacidade de carreta e truck por rota (O 0. Routes SPRs)", "Contar caminhões na aba Rotas - Meta", "<span class='tag nao'>Não</span> (seção 7)"],
         ["Tempo de carregar no SOC ([I] 1.0)", "Coluna de carregamento na aba Rotas - Meta", "<span class='tag nao'>Não</span> (seção 7)"],
         ["Base (SubRegion) e SPX_info (CEP)", "Dizer se a estação é SP Metropolitana", "<span class='tag nao'>Não</span> no Brasil; só no recorte SPM"],
         ["Aba METAS da Inputs Rodagem", "Consulta: todas as metas numa tabela", "<span class='tag nao'>Não</span> (a ferramenta não lê)"],
         ["Tempo real por estação (consulta historico_3)", "Saber a idade de cada SOC para o fator de SOC novo", "<span class='tag sim'>Sim</span>, pelo fator (seção 4.4)"]])}
"""

# ---------- 4. Regras de estação ----------
fatores = [["1 a 4", "1,4"], ["5 e 6", "1,3"], ["7", "1,2"], ["8 em diante", "1,0"]]
s4 = f"""
<p>Regras que a ferramenta usa quando a meta de uma estação está vazia, zerada ou é um caso especial.</p>

<h2>4.1 Estação sem meta própria usa a média da aba</h2>
{ficha([("Regra", "Se a estação não tem linha na aba, ou a célula do mês está vazia, usa a média de todas as estações da aba naquele mês."),
        ("Origem", ANTES),
        ("Se mudar", "Não testei outra regra. Como hoje quase todas as abas têm um número só (seção 3.2), a média é igual "
                     "ao número de todo mundo. Só faz diferença no SOC.")])}
{exemplo("Exemplo real, nov/26", lista([
 "O SOC-SP8 não tem linha na aba de coleta → recebido ([T] 2.1). A ferramenta usa a média da aba: <b>5,14h</b>, o mesmo número das 77 linhas.",
 "O SOC-RJ1 está vazio na [T] 4.0 e na [T] 4.2 de nov/26. Usa as médias: <b>8,34h</b> e <b>10,63h</b> (é SOC antigo, fator 1,0).",
]))}

<h2>4.2 Zero digitado vale como vazio</h2>
{ficha([("Regra", "Não existe tempo zero. Um 0 digitado numa meta, num tempo de viagem, numa fila ou no carregamento é tratado como "
                  "célula vazia: usa a média, o mês anterior ou a próxima fonte, conforme a regra de cada etapa."),
        ("Origem", NOVA),
        ("Se mudar", f"Se o 0 valesse 0: {dh('zero_off')} no BWT de nov/26, todo ele do SOC-SP26 abaixo (181.713 pedidos/dia "
                     "passam por ele). Set e out/26 não têm zero digitado.")])}
{exemplo("Exemplo real, nov/26", conta(
 "SOC-SP26 na [T] 4.2 (embalado → saída) de nov/26 = 0\n"
 "  → vale como vazio → média da aba × fator de SOC novo (mês 3 de vida)\n"
 "  → 10,63h × 1,4 = 14,89h"))}

<h2>4.3 Aba de número único vazia no mês: vale o mês anterior</h2>
{ficha([("Regra", "Nas abas de número único (APT [T] 1.0 e dropoff [T] 2.0), se o mês está vazio ou zerado, a ferramenta usa o "
                  "último mês anterior com valor. Se a aba não tem coluna do mês, a rodada para com ERRO."),
        ("Origem", NOVA),
        ("Hoje", "Nenhum mês da rodada usa essa regra: set, out e nov/26 estão preenchidos (APT 26,3h, 25,4h e 28,1h)."),
        ("Risco", "Se o mês novo ficar vazio, a meta usa o mês anterior sem aviso no número. O APT pesa 92% dos pedidos.")])}

<h2>4.4 SOC novo sem meta própria: média × fator pela idade</h2>
{ficha([("Regra", "SOC sem meta própria na [T] 4.0 ou na [T] 4.2 usa a média da aba × um fator pela idade do SOC. A idade conta "
                  "a partir do 1º mês com volume na base de tempo real. SOC antigo (já operava em jan/26) usa fator 1,0. SOC que não "
                  "aparece na base de tempo real é tratado como recém-aberto (fator 1,4)."),
        ("Origem", NOVA + " Calibrado com os 13 SOCs abertos em 2026."),
        ("Se mudar", f"Sem o fator (só a média): {dh('socnovo_off')} no BWT de nov/26.")])}
{tabela(["Mês de vida do SOC", "Fator"], fatores, num_cols=(1,))}
{exemplo("Exemplo real: SOC-SP26, nov/26 (mês 3 de vida)", conta(
 "recebido → embalado ([T] 4.0): sem meta → 8,34h (média) × 1,4 = 11,68h\n"
 "embalado → saída    ([T] 4.2): 0 vale vazio → 10,63h (média) × 1,4 = 14,89h"))}
{caixa("Separando por região, o SOC novo de SP levou 1,98 vez o tempo dos antigos nos meses 1 a 4, e o de fora de SP, 1,09 vez. "
       "O 1,4 é a mistura dos dois. Para o BWT do Brasil ele funciona; SOC a SOC, ele sobe pouco a meta de SP e sobe demais a "
       "de fora de SP. Só 3 SOCs chegaram ao mês 8, todos de fora de SP.", "Ponto em aberto", "atencao")}

<h2>4.5 SOC de transbordo (XD) também conta o tempo de embalar</h2>
{ficha([("Regra", "Quando o caminho marca um SOC como transbordo, \"(XD)\", a ferramenta conta o recebido → embalado desse SOC "
                  "([T] 4.0), como em qualquer SOC. No real, cerca de 99% dos pacotes são embalados em todo SOC por onde passam."),
        ("Origem", NOVA + " Antes, o SOC de transbordo tinha 0h nessa etapa."),
        ("Peso", "17,2% dos pedidos de nov/26 passam por pelo menos um SOC de transbordo."),
        ("Se mudar", f"Com 0h no transbordo: {dh('xd_off')} no BWT de nov/26.")])}
{exemplo("Exemplo real: SOC-SP8 > SOC-SC1(XD) > HUB-LSC-20, nov/26", conta(
 "SOC-SC1 é transbordo. Recebido → embalado do SOC-SC1 ([T] 4.0) = 8,50h\n"
 "  com a regra:  entra 8,50h → BWT do caminho 105,55h\n"
 "  sem a regra:  entra 0h    → BWT do caminho  97,05h"))}

<h2>4.6 Outras regras de estação</h2>
{tabela(["Regra", "Hoje", "Se mudar"],
        [["<b>Pedido Full (origem FBS)</b> não tem APT, dropoff nem coleta (0h). No lugar, entra o processamento do FBS ([T] 3.1).",
          "8% dos pedidos", "Regra de definição do canal; não testei"],
         ["<b>FMH-PHP fica fora da média</b> das metas de FMH e de coleta.", "Sem efeito: as metas são o mesmo número para todos",
          dh("php_in")],
         ["<b>Aeroporto na posição de SOC</b> usa a meta de aeroporto ([T] 8) ÷ 2 em cada uma das duas etapas do SOC.",
          "Nenhum caminho da demanda passa por aeroporto", "0h hoje"],
         ["<b>HUB recebido → saída</b>: usa a meta \"para XPT\" ([T] 5.1.1) se o caminho segue para um XPT; senão, \"para entrega\" ([T] 5.1.0).",
          "5,63h × 5,60h", "Quase nada"],
         ["<b>Entrega</b>: pelo XPT ([T] 7.1) se o caminho tem XPT; senão, pelo HUB ([T] 7.0).", "4,10h × 5,89h", "Regra de definição"]])}
"""

# ---------- 5. Regras de rota ----------
params_km = [
    ["Velocidade nos primeiros 100 km (saída da cidade)", "60 km/h", "Não testei"],
    ["Velocidade na estrada", "76 km/h", f"70 km/h: {dh('vel_70')} · 82 km/h: {dh('vel_82')}"],
    ["Descanso longo (só rota normal)", "13h a cada 8h dirigindo", f"11h: {dh('desc_11')} · 15h: {dh('desc_15')}"],
    ["Troca de motorista (só expressa)", "1h a cada 8h dirigindo", f"2h: {dh('troca_2')}"],
    ["Parada curta (as duas)", "1,5h a cada 5h dirigindo", f"1h: {dh('curto_1')}"],
]
s5 = f"""
<h2>5.1 Distância de cada rota</h2>
{ficha([("Regra", "1º: distância cadastrada (vale nos dois sentidos). 2º: linha reta entre as coordenadas das estações × 1,4, "
                  "porque a estrada não é reta. 3º: sem coordenada, o caminho sai da conta."),
        ("Origem", ANTES),
        ("Hoje", "99,9% do volume das rotas usa a distância cadastrada. Só 5 rotas usam a linha reta."),
        ("Se mudar", f"× 1,2: {dh('hav_12')} · × 1,6: {dh('hav_16')}")])}
{exemplo("Exemplo real: SOC-SP35 > XPT-LPR-85 (7.868 pedidos/dia)", conta(
 "Sem distância cadastrada → linha reta entre as coordenadas = 117,85 km\n"
 "Distância usada = 117,85 × 1,4 = 164,99 km\n"
 "Tempo de viagem pela fórmula (seção 5.4) = 100 ÷ 60 + 64,99 ÷ 76 = 1,667 + 0,855 = 2,52h"))}

<h2>5.2 Tempo de viagem: a ordem das fontes</h2>
{tabela(["Ordem", "Fonte", "Quando vale"],
        [["1º", "Planilha oficial de expressas", "Rota na planilha e mês da rodada igual ou depois da data de ramp-up (ou da última alteração)"],
         ["2º", "New TT", "Rota na planilha com status ATIVA ou A INICIAR"],
         ["3º", "Fórmula por km", "Nenhuma das duas. Usa a fórmula expressa se a rota tem o selo (seção 5.3)"]])}
{lista([
 "<b>Tempo 0 ou 00:00</b> numa planilha vale como vazio: a rota passa para a próxima fonte. " + NOVA,
 "<b>Rota \"Inativa\" na planilha oficial</b> continua usando o tempo oficial, porque a ferramenta também lê o histórico pela "
 "data de ramp-up. É uma regra que já existia; vale confirmar com o time de expressas se é isso que se quer.",
])}
{exemplo("Exemplos reais, nov/26", conta(
 "SOC-SP8 > SOC-MG4 (150.302 pedidos/dia): na planilha oficial → viagem 13,0h\n"
 "  + fila no SOC-MG4 4,0h (média dos SOCs, seção 6) = tempo da rota 17,0h\n\n"
 "SOC-SP8 > SOC-RJ2 (129.846 pedidos/dia): não está na oficial; está na New TT → viagem 12,0h\n"
 "  + fila no SOC-RJ2 3,6h ([T] 4.1) = tempo da rota 15,6h"))}

<h2>5.3 Selo de expressa</h2>
{ficha([("Regra", "A rota é expressa se está na planilha oficial de expressas, <b>ou</b> se tem 750 km ou mais, menos quando a "
                  "origem é 3PL ou o destino é XPT."),
        ("Origem", ANTES),
        ("Quando muda o tempo", "Só nas rotas que caem na fórmula por km (3º da lista). Na oficial e na New TT o tempo é o digitado. "
                                "Em nov/26 são 93 rotas expressas pela fórmula, 3,2% do volume."),
        ("Se mudar", f"Corte em 600 km: {dh('exp_600')} · em 900 km: {dh('exp_900')} · sem selo por distância: {dh('exp_off')}"),
        ("Por que pesa", "Sem o selo, essas rotas param 13h a cada 8h dirigindo. Em nov/26, a demanda manda volume do SOC-MG4 "
                         "para HUBs do Ceará por rotas de ~2.400 km que não estão em nenhuma planilha: 45,5h como expressa e 93,5h "
                         f"como normal. Por isso o efeito cresce no ano: set/26 {fmt_delta(S['exp_off']['delta']['2026-09'])} "
                         f"(36 rotas), out/26 {fmt_delta(S['exp_off']['delta']['2026-10'])} (80), nov/26 {fmt_delta(d('exp_off'))} (93).")])}
{exemplo("Exemplo real da exceção: FMH-3PL-08 > SOC-BA2 (5.279 pedidos/dia)", conta(
 "1.397,59 km, mas a origem é 3PL → sem selo → fórmula normal = 49,24h\n"
 "(com o selo seria a fórmula expressa, com 1h de troca no lugar dos descansos de 13h)"))}

<h2>5.4 A fórmula por km</h2>
{formula("Horas dirigindo = primeiros 100 km ÷ 60 km/h + resto ÷ 76 km/h\n"
         "Paradas longas  = horas dirigindo ÷ 8, só a parte inteira\n"
         "Paradas curtas  = horas dirigindo ÷ 5, só a parte inteira\n"
         "Rota normal     = horas dirigindo + paradas longas × 13h + paradas curtas × 1,5h\n"
         "Rota expressa   = horas dirigindo + paradas longas ×  1h + paradas curtas × 1,5h")}
<p>"Só a parte inteira" quer dizer contar só as paradas completas: 13,5h dirigindo ÷ 8 = 1,7 → 1 parada.</p>
{exemplo("Exemplo real, rota normal: FBS-MG7 > SOC-MG2 (42.967 pedidos/dia)", conta(
 "449,08 km, não está em nenhuma planilha\n"
 "Dirigindo   = 100 ÷ 60 + 349,08 ÷ 76 = 1,67 + 4,59 = 6,26h\n"
 "Descanso    = 6,26 ÷ 8 = 0,8 → nenhum\n"
 "Parada curta= 6,26 ÷ 5 = 1,3 → 1 × 1,5h = 1,50h\n"
 "Viagem      = 6,26 + 1,50 = 7,76h  + fila no SOC-MG2 4,6h = tempo da rota 12,36h"))}
{exemplo("Exemplo real, rota expressa: SOC-BA2 > SOC-RJ4 (22.588 pedidos/dia)", conta(
 "1.613,86 km, não está em nenhuma planilha, tem 750 km ou mais → selo de expressa\n"
 "Dirigindo   = 100 ÷ 60 + 1.513,86 ÷ 76 = 1,67 + 19,92 = 21,59h\n"
 "Paradas     = 21,59 ÷ 8 = 2,7 → 2      21,59 ÷ 5 = 4,3 → 4 × 1,5h = 6,00h\n"
 "Normal      = 21,59 + 2 × 13h + 6,00 = 53,59h\n"
 "Expressa    = 21,59 + 2 × 1h  + 6,00 = 29,59h  ← a usada\n"
 "+ fila no SOC-RJ4 4,0h (média dos SOCs) = tempo da rota 33,59h"))}
<p>Cada número da fórmula, testado sozinho (a mudança vale para todas as rotas que caem na fórmula):</p>
{tabela(["Número da fórmula", "Hoje", "Se mudar (BWT de nov/26)"], params_km)}
{caixa("A fórmula cobre 14% do volume das rotas. Contra o tempo real, a fórmula expressa é a fonte que mais erra: 15,8h em média "
       "nas 22 rotas que têm real para comparar (PDF 5, seção 3.2). Cadastrar essas rotas na New TT reduz o peso da fórmula.",
       "Atenção", "atencao")}

<h2>5.5 Rota muito curta</h2>
{ficha([("Regra", "Rota com menos de 3 km que cai na fórmula usa 1h de viagem. Toda rota com menos de 3 km fica sem fila."),
        ("Origem", ANTES),
        ("Hoje", "61 rotas da fórmula têm menos de 3 km; 40 delas têm 0 km (estações no mesmo endereço)."),
        ("Se mudar", f"Mínimo de 2h: {dh('ttmin_2')}")])}
{exemplo("Exemplo real: FBS-PE3 > SOC-PE2 (97.444 pedidos/dia)", conta("0 km → viagem 1,0h, sem fila → tempo da rota 1,0h"))}

<h2>5.6 Ajuste manual de expressas</h2>
{ficha([("Regra", "A aba express_route_mngmt lista rotas e diz se são expressas (TRUE) ou não (FALSE). A ferramenta muda o selo só "
                  "das rotas da lista e recalcula o tempo: oficial (se virou expressa) → New TT → fórmula."),
        ("Origem", ANTES),
        ("Hoje", "13 rotas em nov/26, todas marcadas como <b>não</b> expressa:"),
        ("", "• 7 já usavam a New TT: o tempo não muda, só o selo.<br>"
             "• 3 estavam na planilha oficial de expressas: saem dela e passam a usar a New TT (+6h a +11h de viagem).<br>"
             "• 3 caem na fórmula por km: passam da fórmula expressa para a normal (+12h de viagem)."),
        ("Efeito", "≈ +0,02h no BWT de nov/26 (diferença de tempo × pedidos de cada rota ÷ 7.385.689).")])}
{exemplo("Exemplo real: SOC-MG2 > HUB-LES-16 (7.870 pedidos/dia)", conta(
 "Sem o ajuste: está na planilha oficial de expressas → 13,0h\n"
 "Com o ajuste (FALSE): sai da oficial → New TT → 22,0h  ← a usada"))}
{exemplo("Exemplo real: SOC-RJ2 > HUB-LSC-13 (2.702 pedidos/dia)", conta(
 "940,41 km, fora das planilhas. Pela distância teria selo de expressa.\n"
 "Dirigindo = 1,67 + 840,41 ÷ 76 = 12,72h · 1 descanso · 2 paradas curtas\n"
 "  expressa (sem o ajuste) = 12,72 + 1 + 3 = 16,72h\n"
 "  normal (com o ajuste)   = 12,72 + 13 + 3 = 28,72h  ← a usada"))}

<h2>5.7 Tempo fixo no código</h2>
{ficha([("Regra", "A rota SOC-SP6 > HUB-LAM-02 tem tempo fixo de 47h, sem fila. Está marcada como provisória."),
        ("Origem", ANTES),
        ("Hoje", "45.471 pedidos/dia. A rota não está na oficial nem na New TT."),
        ("Se mudar", f"Sem o fixo, cai na fórmula expressa (2.705,74 km): 50,45h. Efeito: {dh('sem_fixo')}")])}

<h2>5.8 Rota aérea</h2>
<p>Aeroporto → aeroporto usa o tempo da planilha de Air LH, sem fila. Nenhum caminho da demanda de hoje passa por aeroporto.</p>
"""

# ---------- 6. Fila ----------
s6 = f"""
{formula("Tempo da rota = fila para descarregar no destino + tempo de viagem")}
{tabela(["Destino da rota", "Fila usada", "% do volume das rotas (nov/26)"],
        [["SOC com fila própria na [T] 4.1", "A fila do SOC no mês", "32,0%"],
         ["SOC sem fila própria", "Média dos SOCs da aba no mês: 4,0h", "15,2%"],
         ["HUB ou XPT; rota com menos de 3 km", "0h", "52,3%"],
         ["Outro destino (ex.: SOC → FMH)", "2h (premissa)", "0,2%"],
         ["Rota com tempo fixo (SOC-SP6 > HUB-LAM-02)", "0h (o fixo já é o tempo final)", "0,3%"]], num_cols=(2,))}
<p><b>Por que chegada em HUB e XPT não tem fila:</b> a espera para descarregar no HUB e no XPT já está nas metas deles
(HUB chegou → descarregou, [T] 4.9; XPT chegou → recebido, [T] 5.9). Somar fila na rota contaria duas vezes.</p>
{ficha([("Origem", ANTES),
        ("Se mudar", f"Fila fora de SOC 4h: {dh('fila_ns_4')} · SOC → HUB com fila de 2h: {dh('fila_soc_hub')}")])}
<h2>6.1 Regra herdada que descarta fila preenchida</h2>
<p>A ferramenta descarta da [T] 4.1 <b>todo SOC que tenha qualquer mês vazio</b>, mesmo um mês antigo. Esses SOCs passam a usar a
média (4,0h) mesmo com a fila do mês preenchida. Em nov/26 são 10 SOCs com a fila de nov/26 preenchida (mais o SOC-GO1, todo
vazio). A maioria abriu em 2026 e tem vazios os meses de antes de abrir:</p>
{tabela(["SOC", "Fila na aba (nov/26)", "Fila usada"],
        [["SOC-SP18", "4,6h", "4,0h"], ["SOC-SP26 · SOC-SP24", "3,3h", "4,0h"], ["SOC-SP10", "3,6h", "4,0h"],
         ["SOC-CE3 · SOC-PE1", "3,7h", "4,0h"], ["SOC-SP12", "3,8h", "4,0h"],
         ["SOC-MG4 · SOC-RJ4 · SOC-ES2", "4,0h", "4,0h"], ["SOC-GO1", "vazio", "4,0h"]], num_cols=(1, 2))}
<p>Usar a fila do próprio SOC mudaria o BWT de nov/26 em −0,003h: hoje não pesa. Mas é uma regra errada, que continua valendo para
SOC que abrir em 2027. Sugestão: ler só o mês da rodada. <b>Não foi mudado.</b></p>
<p>Se a aba não tem a coluna do mês da rodada, a ferramenta usa o último mês com dado e avisa.</p>
"""

# ---------- 7. O que não muda o BWT ----------
s7 = f"""
<h2>7.1 Caminhões e espera para sair do SOC</h2>
{ficha([("O que é", "Para cada rota SOC → SOC, a ferramenta conta os caminhões (pedidos ÷ capacidade; sobra acima de 70% abre carreta, "
                     "abaixo de 1.000 pedidos não abre, no meio abre truck) e calcula a espera para sair (12h ÷ caminhões, mínimo 4h) "
                     "+ o tempo de carregar."),
        ("Onde aparece", "Só na aba Rotas - Meta do Excel (colunas de veículos, espera e carregamento)."),
        ("No BWT", "O tempo de embalado → saída do SOC é a meta da área de SOC ([T] 4.2). A espera calculada não é somada."),
        ("Teste", f"Mudei tudo de uma vez (janela 24h, mínimo 8h, 50% e 5.000 pedidos): {dh('saida_soc')} no BWT.")])}
{caixa("Nas explicações anteriores eu tratei essa espera como parte do line haul que soma no BWT. Não soma. Ela é informação "
       "da aba Rotas - Meta. Também não é ela que mexe o BWT de 2027 no cenário igual a nov/26: lá, o que muda é o peso de "
       "cada SOC e de cada rota no forecast.", "Correção", "erro")}
<h2>7.2 Outras</h2>
{tabela(["Premissa", "Para que serve", "Muda o BWT?"],
        [["% de dropoff padrão (45%)", "Abrir a etapa dropoff → coleta na By Step, se a aba [T] 2.0 não tiver o Target Share", "<span class='tag nao'>Não</span>"],
         ["Linhas da aba [T] 2.0 (LT e Share)", "Mostrar na By Step o tempo de quem passa por dropoff e o % que passa", "<span class='tag nao'>Não</span>"],
         ["Região SP Metropolitana (SubRegion SAO)", "Recorte SPM", "<span class='tag nao'>Não</span> no Brasil"]])}
"""

# ---------- 8. Pontos em aberto ----------
s8 = lista([
 "<b>Origem dos números da fórmula por km</b> (60 e 76 km/h, 13h, 1h, 1,5h, 8h e 5h), do corte de 750 km, do × 1,4 e da "
 "fila de 2h: já existiam antes da Rodagem 2.0 e não encontrei quem definiu. Vale confirmar com o time de LH.",
 "<b>Origem dos números de caminhões</b> (12h, 4h, 70%, 1.000 pedidos): mesma situação. Não mudam o BWT.",
 "<b>Rotas longas fora das planilhas</b> (93 em nov/26, como SOC-MG4 → HUBs do Ceará): o tempo delas sai da fórmula expressa, "
 "que é a fonte que mais erra contra o real, e o selo por distância vale +2,10h no BWT. Cadastrar na New TT.",
 "<b>Tempo fixo de 47h</b> em SOC-SP6 > HUB-LAM-02: marcado como provisório. Cadastrar a rota na New TT ou na oficial.",
 "<b>Fila herdada (seção 6.1)</b>: descarta SOC com mês antigo vazio. Peso de −0,003h hoje.",
 "<b>Fator de SOC novo</b>: SP (2,0) × fora de SP (1,1). A estabilização no mês 8 se apoia em 3 SOCs de fora de SP.",
 "<b>Rota \"Inativa\" na planilha oficial</b> continua com o tempo oficial (seção 5.2).",
 "<b>Lista de XPTs das abas [T] 5.9, 6.0 e 7.1</b>: é a mesma de jan/25 a dez/26 (364 XPTs). Em nov/26, 165 XPTs da demanda (11% "
 "dos pedidos) não estão nela. Hoje não muda nada, porque a meta é um número para todos.",
 "<b>Testes de \"se mudar\"</b>: feitos um de cada vez; o documento mostra nov/26. Dois testes juntos podem dar um efeito "
 "diferente da soma, e o efeito muda de mês para mês (ex.: selo por distância, seção 5.3).",
])

secoes = [("1", "Resumo: o que mais mexe no BWT", s1, False), ("2", "Como o BWT é montado", s2, False),
          ("3", "Os inputs", s3, False), ("4", "Regras de estação", s4, False),
          ("5", "Regras de rota: distância e tempo de viagem", s5, False), ("6", "Fila no destino", s6, False),
          ("7", "Regras que não mudam o BWT", s7, False), ("8", "Pontos em aberto", s8, True)]
print(documento("6. Rodagem de Malha 2.0 - Inputs e premissas.pdf", "Rodagem de Malha 2.0 · Inputs e premissas",
                "Rodagem de Malha 2.0 · Inputs e premissas", "Inputs e premissas",
                "Tudo o que entra na conta do BWT e cada regra da ferramenta: o que é, a conta, um exemplo real e quanto o BWT muda se mudar",
                f"<p><b>Base:</b> rodada de 26/11/2026 · nov/26 · BR &gt; BR (SPX D2D + Fulfillment D2D, sem CB) = {num(BASE, 2)}h.</p>"
                "<p><b>\"Se mudar\":</b> em 30/11/2026, troquei uma premissa por vez, refiz a conta inteira (malha, rotas e BWT) e "
                "comparei com a rodada oficial. Nada foi gravado em planilha nem na pasta saida.</p>", secoes))
