"""PDF 5: Auditoria da ferramenta, o arquivo de inputs no detalhe, inputs × forecast e o que pode dar errado.
Números conferidos em 26/11/2026 nos arquivos de saida/ (bwt_caminhos, meta_x_realizado, rotas, rotas_x_real, checagens)."""
from docgen import caixa, conta, documento, lista, tabela

# ---------- 1. Veredito ----------
s1 = f"""
<div class="kpis">
 <div><div class="rot">Meta de nov/26 (BR > BR)</div><div class="grande">112,2h</div>
 <div class="pequeno">Realizado até 18/11: 112,8h · seu target: 112,0h</div></div>
 <div><div class="rot">Conta refeita por fora, 290.903 caminhos</div><div class="grande">0,00h</div>
 <div class="pequeno">de diferença entre a soma das etapas e o BWT</div></div>
 <div><div class="rot">Rotas: erro médio contra o real</div><div class="grande">2,4h</div>
 <div class="pequeno">79% do volume com erro de até 3h (nov/26)</div></div>
</div>
<p><b>A ferramenta faz sentido e é útil, com três ressalvas.</b></p>
{lista([
 "<b>A conta está certa.</b> Refiz o BWT por fora, sem usar o código da ferramenta: a soma das etapas fecha com o total em "
 "todos os caminhos, a média ponderada fecha com o Resumo e com a By Step, não há tempo negativo nem caminho com 0h.",
 "<b>A estrutura da malha bate com a realidade.</b> O % de pedidos que passa em cada etapa na meta é quase igual ao real: "
 "1º SOC 95,8% × 95,8%; 2º SOC 57,4% × 57,5%; FMH 32,6% × 34,3%; XPT 23,3% × 23,7%.",
 "<b>O nível de nov/26 bate</b> com o realizado (−0,6h) e com o seu target (+0,2h).",
 "<b>Ressalva 1: o acerto do total esconde erros que se compensam.</b> SOC está 2,9h acima do real; viagens, LMH e etapas "
 "que a ferramenta não modela estão 3,5h abaixo (seção 3).",
 "<b>Ressalva 2: de um mês para o outro, a meta segue as abas [T], não a operação.</b> De set para out/26 a meta caiu 5,3h "
 "e o real ficou igual; de out para nov a meta subiu 7,3h e o real caiu 3,4h (seção 4).",
 "<b>Ressalva 3: a ferramenta é tão boa quanto o arquivo de inputs.</b> Uma célula errada em uma aba grande muda o BWT "
 "em horas (seção 6), e hoje a cópia local dos inputs é de 13/11.",
])}
{caixa("Use a ferramenta para: (1) calcular a meta de BWT a partir das metas de cada área; (2) ver quais estações e rotas "
       "puxam o BWT; (3) simular mudanças (fila, rota, expressa, iniciativa). <b>Não use</b> a variação mês a mês da meta "
       "como previsão do que a operação vai fazer: ela reflete as metas digitadas.", "Como usar o resultado")}
"""

# ---------- 2. As contas fecham? ----------
s2 = f"""
{tabela(["O que conferi", "Como", "Resultado"],
        [["Soma das etapas = BWT do caminho", "Somei as 31 colunas de etapa de cada um dos 290.903 caminhos (set, out e nov/26)",
          "<span class='ok'>Fecha</span>: maior diferença 0,00000000000006h"],
         ["Média dos caminhos = BWT do mês", "Média ponderada pelos pedidos/dia, refeita em Python puro",
          "<span class='ok'>Fecha</span>: 110,09 · 104,83 · 112,17h"],
         ["By Step = Resumo", "Soma das horas × pedidos de cada KPI ÷ pedidos do total",
          "<span class='ok'>Fecha</span>: 112,17h em nov/26"],
         ["Nenhum tempo negativo ou zerado", "Mínimo e máximo de cada coluna", "<span class='ok'>OK</span>: BWT de 31,5h a 386,1h"],
         ["Volume não se perde", "Pedidos/dia da malha × pedidos/dia do BWT", "<span class='ok'>OK</span>: 7.385.689 em nov/26"],
         ["Caminhos fora do padrão", "Coluna ERRO (mais de 4 SOCs)", "270 caminhos, 304 pedidos/dia: 0,002% do volume"],
         ["Excel de saída", "Check de faixa novo em cada coluna (0 a 720h; 0 a 100%; sem negativo)",
          "<span class='ok'>A1 = 0</span> nas 27 abas"],
         ["Testes automáticos", "pytest", "<span class='ok'>38 de 38 passam</span>"]])}
<h2>2.1 Os números têm cara de realidade?</h2>
{tabela(["Medida (nov/26, ponderada pelos pedidos)", "Valor", "Leitura"],
        [["5% dos pedidos mais rápidos", "até 63,9h (2,7 dias)", "Curta distância, sem 2º SOC"],
         ["Mediana", "108,8h (4,5 dias)", "Perto da média de 112,2h"],
         ["5% mais lentos", "acima de 170,1h (7,1 dias)", "Norte e Nordeste, com XPT"],
         ["Pedidos acima de 240h (10 dias)", "0,07%", "Caminhos para o interior do Pará via HUB-LPA-03"],
         ["Maior BWT", "386,1h", "FMH-JNE-01 > SOC-PE2 > SOC-MG2 > SOC-GO2 > HUB-LPA-03 > XPT-ABB-01 (0,03 pedido/dia)"]])}
"""

# ---------- 3. Meta x real por etapa ----------
grupos = [
 ["APT (pago → coleta ou dropoff)", "25,73", "25,75", "−0,02", "Meta 28,1h × real 27,2h, mas passa menos gente na meta (91,6% × 94,8%)"],
 ["First mile (dropoff, coleta até SOC/FMH)", "6,47", "6,76", "−0,29", "Coleta → SOC: meta 5,14h × real 5,57h"],
 ["FBS (Full): processamento", "1,21", "1,49", "−0,28", "Meta 14,4h × real 28,7h por pedido; a meta tem mais Full (8,4% × 5,2%)"],
 ["FMH (recebido → saída)", "3,19", "3,17", "+0,02", "Bate"],
 ["<b>SOC (1º, 2º e 3º): recebido → saída</b>", "<b>29,85</b>", "<b>26,95</b>", "<b>+2,90</b>",
  "Meta [T] de nov/26 subiu ~1,5h por etapa; o real de nov caiu. 1º SOC: 18,9h × 16,9h por passagem"],
 ["<b>Viagens de LH (todas)</b>", "<b>29,92</b>", "<b>31,22</b>", "<b>−1,30</b>",
  "SOC → SOC: meta 22,2h × real 25,2h (−1,65h). SOC → LMH: meta 10,6h × real 9,0h (+1,20h)"],
 ["LMH (chegou → saiu para entrega)", "7,87", "8,85", "−0,98", "Meta 9,6h × real 10,7h por pedido"],
 ["XPT (chegou → saiu)", "2,43", "2,53", "−0,10", "Bate"],
 ["Entrega (saiu → 1ª tentativa)", "5,48", "5,37", "+0,11", "Bate"],
 ["Etapas que a ferramenta não modela", "0,00", "0,69", "−0,69",
  "Aéreo (0,46h), rotas de retorno e entre estações do mesmo tipo, Mobile HUB"],
 ["<b>BWT total</b>", "<b>112,17</b>", "<b>112,80</b>", "<b>−0,63</b>", ""],
]
s3 = f"""
<p>Horas que cada grupo de etapas põe no BWT de nov/26 (BR > BR, SPX D2D + Fulfillment D2D). Realizado da By Step até 18/11.</p>
{tabela(["Grupo de etapas", "Meta (h no BWT)", "Real (h no BWT)", "Meta − real", "O que explica"], grupos,
        num_cols=(1, 2, 3), tot=(10,))}
{caixa("O total bate em 0,6h, mas <b>por sorte de compensação</b>: +2,9h de SOC contra −3,5h do resto. Se a meta de SOC "
       "for corrigida para o nível real sem mexer no resto, a meta total cai para perto de 109h e fica abaixo do realizado. "
       "Antes de usar a meta por etapa para cobrar uma área, olhe a linha da etapa, não só o total.", "Atenção", "atencao")}
<h2>3.1 Em out/26 a meta ficou 11,4h abaixo do real</h2>
{tabela(["Grupo", "Meta − real (h no BWT)", "Por quê"],
        [["APT", "−2,74", "Meta [T] 1.0 de out/26 = 25,4h; real 27,3h"],
         ["SOC (1º, 2º, 3º)", "−4,62", "Metas [T] 4.0 e 4.2 de out/26 abaixo do real (ex.: 1º SOC 16,1h × 18,7h)"],
         ["Viagens de LH", "−1,64", "SOC → SOC: 23,6h × 25,7h"],
         ["LMH", "−1,02", "Chegada → recebido: 3,5h × 4,3h"],
         ["Resto", "−1,37", "First mile, FMH e etapas não modeladas"],
         ["<b>Total</b>", "<b>−11,39</b>", "104,83h × 116,22h"]], num_cols=(1,), tot=(5,))}
<h2>3.2 Rotas: tempo da meta × tempo real (nov/26)</h2>
<p>1.874 rotas da meta têm real para comparar (85% do volume). Viagem + fila, ponderado pelos pedidos/dia:</p>
{tabela(["De onde vem o tempo da meta", "Rotas", "% do volume", "Erro médio", "Volume com erro até 3h"],
        [["New TT", "1.274", "66,9%", "1,6h", "89%"],
         ["Planilha oficial de expressas", "259", "24,7%", "3,4h", "59%"],
         ["Fórmula por km (normal)", "307", "6,6%", "3,4h", "77%"],
         ["Fórmula por km (expressa)", "22", "1,3%", "15,8h", "13%"],
         ["Ajuste manual", "12", "0,6%", "4,5h", "17%"],
         ["<b>Todas</b>", "<b>1.874</b>", "<b>100%</b>", "<b>2,4h</b>", "<b>79%</b>"]], num_cols=(1, 2, 3, 4), tot=(5,))}
<p>Na média as rotas batem: viagem 12,95h na meta × 12,83h no real; fila 2,04h × 2,53h. <b>O ponto fraco é a fórmula
expressa por km</b> (rota com 750 km ou mais fora das planilhas): erra 15,8h em média. São poucas rotas com real (22),
mas na meta são 93 rotas e 3,2% do volume. Vale cadastrar essas rotas na New TT.</p>
"""

# ---------- 4. Direcional ----------
s4 = f"""
<h2>4.1 Em 2026, mês a mês</h2>
{tabela(["Mês", "Meta Rodagem", "Realizado", "Seu target / realizado na planilha", "Meta − real"],
        [["set/26", "110,1h", "116,2h", "116,1h", "−6,1h"], ["out/26", "104,8h", "116,2h", "116,3h", "−11,4h"],
         ["nov/26", "112,2h", "112,8h (até 18/11)", "112,0h", "−0,6h"]], num_cols=(1, 2, 3, 4))}
{tabela(["Virada", "Meta", "Real", "Mesmo sentido?"],
        [["set → out/26", "−5,3h", "0,0h", "<span class='nok'>Não</span>"],
         ["out → nov/26", "+7,3h", "−3,4h", "<span class='nok'>Não</span>"]], num_cols=(1, 2))}
<p><b>Por que não acompanha:</b> a variação da meta entre meses vem quase toda das metas digitadas nas abas [T], que mudam
por decisão de cada área (seção 5.3). A operação não mudou 5h de set para out; a meta de APT e de SOC de out/26 é que estava
mais baixa. <b>Isso não é erro de conta</b>: a ferramenta devolve exatamente o que as metas dizem. É um limite de uso.</p>
<h2>4.2 Em 2027 (cenário sem melhoria na malha)</h2>
<p>No cenário de 2027 as metas [T] ficam fixas em nov/26 e a sazonalidade vem do realizado de 2026. Aí o direcional aparece:
contra o seu target, <b>correlação de 0,98 e mesmo sentido em 8 de 10 viradas de mês</b>, com a Rodagem sempre acima do
target (de +0,4h a +5,7h; em nov/27, 108,7h × 105,1h). A ferramenta antiga dá correlação de 0,61. Detalhe no PDF 1, seção 6.</p>
{caixa("O direcional de 2027 é bom, mas tem um ponto circular: a sazonalidade foi tirada do realizado de 2026, o mesmo ano "
       "que deve ter servido de base para o seu target. A ferramenta confirma o formato do ano; ela não é uma prova "
       "independente dele.", "Leitura honesta", "atencao")}
"""

# ---------- 5. Inputs x forecast ----------
s5 = f"""
<h2>5.1 São duas coisas diferentes</h2>
{tabela(["", "Forecast (demanda)", "Arquivo de inputs (Inputs Rodagem)"],
        [["<b>O que diz</b>", "<b>Por onde</b> os pedidos passam e <b>quantos</b> são", "<b>Quanto tempo</b> leva cada etapa e cada viagem"],
         ["<b>De onde vem</b>", "S&amp;OP, tabela <code>brbi_opslgc.demanda_bwt_</code> (arquivo <code>demanda_bwt.csv</code>)",
          "Planilha Inputs Rodagem, que espelha as planilhas de cada área (28 abas)"],
         ["<b>Uma linha é</b>", "Um caminho num mês: FMH-X > SOC-A > SOC-B > HUB-C, com pedidos/dia", "Uma estação ou uma rota, com horas"],
         ["<b>Tamanho em nov/26</b>", "92.480 caminhos, 7,39 milhões de pedidos/dia", "≈ 1.300 estações com meta e 2.830 rotas"],
         ["<b>Na conta do BWT é</b>", "O <b>peso</b> da média", "As <b>horas</b> que são somadas"],
         ["<b>Quem mantém</b>", "Time de S&amp;OP", "FM, SOC, LM, LH/Procurement (cada um a sua aba)"]])}
{conta("BWT do caminho = soma das horas de cada etapa do caminho        ← arquivo de inputs\n"
       "BWT do mês     = média dos caminhos, pesada pelos pedidos/dia    ← forecast\n\n"
       "Exemplo real, nov/26: SOC-SP8 > SOC-SC1(XD) > HUB-LSC-20\n"
       "  forecast: 9.245 pedidos/dia passam por esse caminho\n"
       "  inputs:   APT 28,1h + SOC-SP8 (8,2 + 10,5h) + viagem SP8>SC1 + SOC-SC1 (8,5h + saída) + viagem + LMH + entrega")}
<h2>5.2 Quem manda no número?</h2>
<p><b>No nível do BWT, quem manda é o arquivo de inputs.</b> O forecast decide os pesos. Teste feito com a rodada de hoje:
troquei só uma coisa de cada vez entre dois meses.</p>
{tabela(["Virada", "BWT mudou", "Só as horas mudando (inputs)", "Só o volume mudando (forecast)"],
        [["set → out/26", "−5,26h", "−5,2h a −6,4h", "0,0h a +1,1h"], ["out → nov/26", "+7,34h", "+6,1h a +8,2h", "−0,9h a +1,3h"]],
        num_cols=(1, 2, 3))}
<p>Ou seja: <b>de um mês para o outro, o forecast mexe cerca de 1h; as metas mexem de 5 a 8h.</b> (A faixa aparece porque o resultado muda um pouco conforme a ordem da troca; a conta usa os caminhos que existem nos dois meses, 92% a 96% do volume.) O forecast pesa mais em dois casos:
(1) quando <b>muda a malha</b> (um SOC novo, caminhos que deixam de passar por FMH ou por um 2º SOC), porque cada passagem a
menos por SOC tira ~19h daquele pedido; (2) quando <b>muda o mix</b> de canal ou região (mais Full, mais Norte/Nordeste).
No cenário de 2027, por exemplo, o % de Full sai de 8,7% para 14,6%.</p>
<h2>5.3 O que o forecast pode fazer de errado</h2>
{lista([
 "<b>Estação nova no caminho sem linha nas abas [T]:</b> a ferramenta usa a média da aba (SOC novo: média × 1,4). "
 "Em nov/26: SP11, SP12 e PR6 estão na demanda e ainda não operam.",
 "<b>Mix diferente do real:</b> a demanda de nov/26 tem 8,4% de Full; o real tem 5,2%. Full tem BWT menor, então puxa a meta para baixo.",
 "<b>Caminho com mais de 4 SOCs</b> fica fora (coluna ERRO): hoje 0,002% do volume.",
 "<b>Origens CB</b> (FMH-VCP, FMH-GIG, FMH-GRU) são excluídas: a demanda de nov/26 tem 7,73 milhões de pedidos/dia e o BWT usa 7,39 milhões; 327 mil da diferença são FMH-GIG-02 e FMH-GRU-02.",
 "<b>Linhas com 0 pedido:</b> 19% das linhas da demanda. Entram na malha e não pesam.",
 "<b>Marcação (XD):</b> hoje não muda mais o tempo (o transbordo usa a meta [T] 4.0 do SOC).",
])}
"""

# ---------- 6. O arquivo de inputs ----------
sens = [
 ["[T] 1.0 APT", "Seller: pago → coleta ou dropoff", "1 valor por mês (Brasil)", "28,1h", "92%", "<b>+0,92h</b>", "FM"],
 ["[T] 2.0 FM Dropoff to Pickup", "Dropoff → coleta. Linha 4 = LT × Share", "1 valor por mês", "1,92h", "92%", "+0,92h", "FM"],
 ["[T] 2.1 FM Pickup to SOC/FMH", "Coleta → recebido no SOC ou FMH", "Por estação (77)", "5,14h", "92%", "+0,92h", "FM"],
 ["[T] 3.0.1 FMH Received to Packed", "FMH: recebido → embalado", "Por FMH e mês", "2,64h", "33%", "+0,33h", "FM"],
 ["[T] 3.0.2 FMH Packed to Transporting", "FMH: embalado → saída", "Por FMH e mês", "7,14h", "33%", "+0,33h", "FM"],
 ["[T] 3.1 FBS Processing", "Full: pago → saída do FBS", "Por FBS (5)", "14,05h", "8%", "+0,08h", "FBS"],
 ["<b>[T] 4.0 SOC Received to Packed</b>", "SOC: recebido → embalado", "Por SOC (34)", "8,34h", "157%", "<b>+1,57h</b>", "SOC"],
 ["<b>[T] 4.2 SOC Packed to LH Transporting</b>", "SOC: embalado → saída", "Por SOC (33)", "10,63h", "157%", "<b>+1,57h</b>", "SOC"],
 ["[T] 4.1 SOC Arrived to Received", "Fila e descarga na chegada ao SOC (entra no tempo da rota)", "Por SOC (26)", "3,92h", "≈ 98%", "≈ +1,0h", "SOC"],
 ["[T] 4.9 LMH LH Arrived to Transported", "LMH: caminhão chegou → descarregou", "Por LMH (254)", "2,10h", "82%", "+0,82h", "LM"],
 ["[T] 5.0 LMH LH Transported to Received", "LMH: descarregou → recebido", "Por LMH (254)", "1,90h", "82%", "+0,82h", "LM"],
 ["[T] 5.1.0 LMH Received to Delivering", "LMH: recebido → saiu para entrega", "Por LMH (359)", "5,60h", "77%", "+0,77h", "LM"],
 ["[T] 5.1.1 LMH Received to LH to XPT", "LMH: recebido → saiu para o XPT", "Por LMH (359)", "5,63h", "5%", "+0,05h", "LM"],
 ["[T] 5.9 XPT LH Arrived to Received", "XPT: chegou → recebido", "Por XPT (364)", "2,80h", "23%", "+0,23h", "LM"],
 ["[T] 6.0 XPT Received to Delivering", "XPT: recebido → saiu para entrega", "Por XPT (364)", "7,66h", "23%", "+0,23h", "LM"],
 ["[T] 7.0 LMH Delivering to 1st", "LMH: saiu → 1ª tentativa", "Por LMH (254)", "5,89h", "77%", "+0,77h", "LM"],
 ["[T] 7.1 XPT Delivering to 1st", "XPT: saiu → 1ª tentativa", "Por XPT (364)", "4,10h", "23%", "+0,23h", "LM"],
 ["[T] 8. Airport", "Aeroporto: recebido → voo", "Por aeroporto (23)", "6,74h", "0%", "0h", "LH"],
]
s6 = f"""
<p>A planilha <b>Inputs Rodagem</b> junta num lugar só o que cada área mantém na sua planilha. Cada aba copia sozinha
(IMPORTRANGE) o trecho da planilha original. <b>Não se edita ali: edita-se na original.</b> A ferramenta lê o arquivo
<code>dados_reais/Inputs Rodagem.xlsx</code>, que é o download dessa planilha.</p>
<h2>6.1 As abas de meta por estação: o que muda o BWT e quanto</h2>
<p>"Peso" = % dos pedidos que passam pela etapa em nov/26 (SOC passa de 100% porque o pedido passa por mais de um SOC).
A última coluna responde: <b>se todas as metas da aba subirem 1h, quanto sobe o BWT?</b></p>
{tabela(["Aba", "O que é", "Formato", "Média nov/26", "Peso", "+1h na aba inteira", "Dono"], sens, num_cols=(3, 4, 5))}
{conta("Regra de bolso (nov/26)\n"
       "  +1h na aba inteira       → BWT sobe  1h × peso da aba            (APT +1h → +0,92h)\n"
       "  +1h em UMA estação       → BWT sobe  1h × pedidos da estação ÷ 7.385.689\n"
       "     SOC-SP8 na [T] 2.1: 1.137.002 pedidos/dia → +1h = +0,15h no BWT\n"
       "     SOC-SP26 na [T] 4.2:  181.713 pedidos/dia → +1h = +0,02h no BWT\n"
       "  +1h em TODAS as viagens  → BWT sobe ~2,0h  (o pedido faz em média 2 viagens de LH)")}
<h2>6.2 As abas de rota (tempo de viagem)</h2>
{tabela(["Aba", "O que é", "Como a ferramenta usa", "Peso em nov/26"],
        [["Implemented routes", "Planilha oficial de expressas: rota, tempo (HH:MM), datas, status",
          "1ª opção de tempo de viagem. Vale a partir da data de ramp-up", "296 rotas · 22% do volume · 47% das horas de viagem"],
         ["ABA ROTAS (New TT)", "Rotas contratadas: origem, destino, TT HRS, status",
          "2ª opção. Só ATIVA ou A INICIAR", "1.510 rotas · 63% do volume · 37% das horas"],
         ["0.0 Distances Available", "km de cada par de estações (400 mil linhas; baixada à parte em CSV)",
          "3ª opção: fórmula por km. Também decide o selo de expressa (≥ 750 km)", "1.010 rotas · 14% do volume · 14% das horas"],
         ["0.0 Station List Historical · Base", "Latitude e longitude das estações",
          "Só quando falta o km: distância em linha reta × 1,4", "Pouco usado"],
         ["express_route_mngmt", "Lista de rotas com TRUE/FALSE", "Tira ou põe o selo de expressa à mão", "13 rotas em nov/26"],
         ["[I] 2. Air Line Haul TT", "Tempo de voo entre aeroportos", "Rotas Airport > Airport", "Não há caminho aéreo na demanda"]])}
<h2>6.3 As abas que não mudam o BWT (ou mudam pouco)</h2>
{tabela(["Aba", "Para que serve", "Muda o BWT?"],
        [["[O] 0. Routes SPRs", "Capacidade de carreta e truck por rota → nº de veículos", "Não. Só as colunas de veículos da aba Rotas"],
         ["[I] 1.0 SOC Unloading and Loading Time", "Carregamento (Loading) por SOC", "Não entra no BWT; entra na coluna de saída SOC-SOC da aba Rotas"],
         ["Base (SubRegion) · SPX_info (CEP)", "Dizem se a estação é SP Metropolitana", "Não muda o BWT do Brasil; muda quem entra no recorte SPM"],
         ["METAS", "Todas as metas [T] numa tabela só", "Não é lida pela ferramenta; é para consulta"],
         ["LEIA-ME · Check", "Explicação e conferência", "Não"]])}
<h2>6.4 As regras quando o input está vazio ou estranho</h2>
{tabela(["Situação na aba", "O que a ferramenta faz", "Risco"],
        [["Estação sem linha, célula vazia, \"-\" ou 0", "Usa a <b>média do mês da aba</b> (SOC novo: média × 1,4 → 1,0 pela idade)",
          "Silencioso no número; aparece como AVISO na aba Check - Rodagem"],
         ["Aba de valor único ([T] 1.0, 2.0) vazia no mês", "Usa o último mês anterior com valor", "Meta velha sem ninguém notar"],
         ["Coluna do mês não existe na aba", "ERRO: a rodada para", "Nenhum (é visível)"],
         ["Código repetido em duas linhas", "Vale a 1ª linha", "A 2ª é ignorada"],
         ["Texto no lugar de número (\"1,5\", \"n/a\")", "Vale como vazio → média", "Vírgula decimal vira média da aba"],
         ["Rota sem tempo na oficial e na New TT", "Fórmula por km (e por linha reta × 1,4 se faltar o km)", "É a fonte que mais erra contra o real"],
         ["TT 0 ou 00:00", "Vale como vazio → próxima fonte", "Baixo"]])}
"""

# ---------- 7. O que pode dar errado ----------
riscos = [
 ["<b>APT digitado errado</b> ([T] 1.0)", "É 1 célula por mês e pesa 92%. 28,1 virar 18,1 tira 9,2h do BWT sem nenhum erro aparecer",
  "Alto", "Check da Inputs Rodagem mostra o valor do mês; comparar com o mês anterior"],
 ["<b>Metas de SOC ([T] 4.0 e 4.2)</b>", "+1h nas duas abas = +3,1h no BWT. Em nov/26 estão 2,9h acima do real",
  "Alto", "Aba Real x Meta - por etapa; bloco de médias na Inputs Rodagem"],
 ["<b>Meta em dias ou minutos</b> em vez de horas", "Uma aba inteira ×24 ou ÷60", "Alto", "Check de 0 a 240h pega dias→horas errado só se passar de 240"],
 ["<b>Vírgula no lugar de ponto</b>", "A célula vira \"não numérica\" → média da aba", "Médio", "Check \"metas não numéricas\" (FALSE)"],
 ["<b>Estação grande sem meta própria</b>", "SOC-SP8 não tem linha na [T] 2.1: 1,1 milhão de pedidos/dia na média (5,14h)",
  "Médio", "AVISO \"estação sem meta própria\" (2.389 casos em set–nov/26, a maioria pequenos)"],
 ["<b>Mês novo sem coluna</b> nas abas [T]", "A rodada para com ERRO", "Baixo (visível)", "Check \"meses da rodada sem coluna\""],
 ["<b>Arquivo de inputs velho</b>", "A ferramenta lê o .xlsx baixado. Hoje ele é de 13/11; Base e SPX_info são cópia de 12/11",
  "Médio", "Baixar de novo antes de rodar; conferir a data do arquivo"],
 ["<b>IMPORTRANGE quebrado</b> (#REF!)", "A aba some e a rodada avisa qual falta", "Baixo (visível)", "Aba Check da Inputs Rodagem"],
 ["<b>Planilha de origem mudou de layout</b>", "Coluna a mais antes dos meses, cabeçalho em outra linha", "Alto", "Check \"cabeçalho na linha certa\""],
 ["<b>Rota longa fora das planilhas</b>", "Cai na fórmula por km: erro médio de 15,8h nas expressas por fórmula",
  "Médio", "Aba Real x Meta - rotas; cadastrar na New TT"],
 ["<b>Tempo absurdo na New TT</b>", "Existe rota ATIVA com 336h (HUB-LAM-02 > SOC-GO2). Não está na demanda de hoje", "Baixo hoje", "Check de TT acima de 240h (informativo)"],
 ["<b>Rota \"Inativa\" na planilha oficial</b>", "Continua usando o tempo oficial (48 rotas)", "Médio", "PDF 3, seção 7; pede decisão"],
 ["<b>Distância errada ou faltando</b>", "185 pares com km 0 e 41 acima de 6.000 km na base", "Baixo", "AVISOs na aba Check - Rodagem"],
 ["<b>Tempo fixo no código</b>", "SOC-SP6 > HUB-LAM-02 tem tempo fixo (45 mil pedidos/dia)", "Médio", "Marcado [TEMP]; revisar"],
 ["<b>Forecast com malha que não existe</b>", "Estação nova sem meta → média; mix de Full diferente do real", "Médio", "Seção 5.3"],
 ["<b>Etapas não modeladas</b>", "Aéreo, retornos e Mobile HUB: 0,7h do real que a meta não tem", "Baixo", "Aba Real x Meta - detalhe (\"sem meta\")"],
 ["<b>Mês em andamento</b>", "O realizado de nov/26 vai só até 18/11", "Baixo", "Rodar de novo no fechamento"],
]
s7 = f"""
<p>Do que mais mexe no BWT para o que menos mexe. "Como pegar" diz qual check ou aba mostra o problema.</p>
{tabela(["O que pode dar errado", "O que acontece", "Tamanho", "Como pegar"], riscos)}
<h2>7.1 Rotina antes de confiar numa rodada</h2>
<ol class="passos">
 <li>Na planilha <b>Inputs Rodagem</b>, aba <b>Check</b>: trocar os meses da rodada (células I3 a I6) e ver <b>A1 = 0</b>.</li>
 <li>Olhar o bloco de médias à direita das abas [T] 1.0, 4.0 e 4.2: o valor do mês faz sentido contra o mês anterior?</li>
 <li>Baixar a planilha de novo (.xlsx) para <code>dados_reais</code> e rodar o <code>RODAR.bat</code>.</li>
 <li>No Excel de saída: <b>A1 = 0</b>; aba <b>Check - Rodagem</b> sem ERRO; ler os AVISOs de "estação sem meta própria".</li>
 <li>Aba <b>Variação - responsáveis</b>: as estações e rotas que mais mexeram no BWT são mudanças que você conhece?</li>
 <li>Aba <b>Real x Meta - por etapa</b>: nenhuma etapa a mais de ~2h do real sem explicação.</li>
</ol>
"""

# ---------- 8. Não verificado ----------
s8 = lista([
 "<b>As planilhas de origem:</b> conferi que a ferramenta lê certo o que está na Inputs Rodagem. Não conferi se cada área "
 "digitou a meta certa na planilha dela.",
 "<b>Realizado por estação de FMH, LMH e XPT:</b> a comparação com o real foi por etapa (By Step) e por rota. Estação por "
 "estação só foi feita para SOC.",
 "<b>Meses antes de set/26:</b> a demanda da rodada tem só set, out e nov/26.",
 "<b>Recorte SPM e por canal:</b> a auditoria foi no BR > BR, SPX D2D + Fulfillment D2D.",
 "<b>Paridade com a ferramenta antiga:</b> testada em rodadas anteriores (com as regras novas desligadas); não repetida hoje.",
 "<b>PDFs:</b> gerados sem conferência visual página a página.",
])

secoes = [("1", "Veredito: a ferramenta faz sentido?", s1, False), ("2", "As contas fecham?", s2, False),
          ("3", "Bate com a realidade? Meta × real por etapa", s3, False), ("4", "Tem o direcional do target?", s4, False),
          ("5", "Forecast × arquivo de inputs: quem manda", s5, False), ("6", "O arquivo de inputs no detalhe", s6, False),
          ("7", "O que pode dar errado", s7, False), ("8", "O que não foi verificado", s8, True)]
print(documento("5. Rodagem de Malha 2.0 - Auditoria, inputs e riscos.pdf", "Rodagem de Malha 2.0 · Auditoria, inputs e riscos",
                "Rodagem de Malha 2.0 · Auditoria", "Auditoria, inputs e riscos",
                "A ferramenta faz sentido? O que cada input muda no BWT, quem manda (inputs ou forecast) e o que pode dar errado",
                "<p><b>Base:</b> rodada de 26/11/2026 · demanda S&amp;OP set–nov/26 · realizado By Step e por rota até 18/11/2026. "
                "Recorte: BR > BR, SPX D2D + Fulfillment D2D, sem CB.</p>", secoes))
