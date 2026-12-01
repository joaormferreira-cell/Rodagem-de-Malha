"""PDF 1: Apresentação — metas de SOC e target 2027 (para a gestão)."""
import openpyxl
from docgen import RAIZ, caixa, conta, documento, lista, num, sinal, tabela

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov"]

# ---------- números do cenário 2027 (Excel final) ----------
arq = RAIZ / "saida" / "Rodagem 2027 sem melhorias 17h49.xlsx"
if not arq.exists():
    arq = RAIZ / "saida" / "Rodagem 2027 sem melhorias.xlsx"
wb = openpyxl.load_workbook(arq, data_only=True)
linhas = [r for r in wb["Resumo 2027"].iter_rows(min_row=5, max_row=15, min_col=2, max_col=9, values_only=True)]
pct_full = [r[1] for r in linhas]
novo_br = [r[6] for r in linhas]
novo_spm = [r[7] for r in linhas]
sem_saz = [r[5] for r in linhas]
# target do usuário (planilha BWT Targets, aba Target): SPX D2D + Fulfillment D2D juntos pelo share, em horas
seu_br = [123.105, 106.981, 105.981, 107.363, 106.814, 107.938, 104.106, 103.111, 108.087, 108.151, 105.131]
seu_spm = [85.906, 61.465, 60.662, 58.289, 52.342, 61.918, 61.219, 55.660, 59.487, 57.891, 62.725]
# software antigo, rodado pelo usuário para 2027 (By Step antiga, SPX D2D + FF D2D, BR > BR), dias × 24
antigo = [d * 24 for d in [4.98, 4.94, 4.67, 4.68, 4.65, 4.68, 4.64, 4.53, 4.49, 4.45, 4.43]]


def media_abs(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def corr(a, b):
    import numpy as np
    return float(np.corrcoef(a, b)[0, 1])


def mesmo_sentido(a, b):
    return sum(1 for i in range(1, len(a)) if (a[i] - a[i - 1]) * (b[i] - b[i - 1]) > 0)


gap_nov = novo_br[-1] - seu_br[-1]

# ---------- 1. Resumo ----------
s1 = f"""
<div class="kpis">
 <div><div class="rot">Meta de nov/26 da Rodagem (BR > BR, SPX D2D + FF D2D)</div><div class="grande">{num(112.17, 1, 'h')}</div>
 <div class="pequeno">Seu target de nov/26: {num(112.0, 1, 'h')}</div></div>
 <div><div class="rot">Target de nov/27 sem melhoria na malha</div><div class="grande">{num(novo_br[-1], 1, 'h')}</div>
 <div class="pequeno">Seu target de nov/27: {num(seu_br[-1], 1, 'h')} → faltam {num(gap_nov, 1, 'h')} de melhoria</div></div>
 <div><div class="rot">Distância média do seu target em 2027</div><div class="grande">{num(media_abs(novo_br, seu_br), 1, 'h')}</div>
 <div class="pequeno">Ferramenta antiga: {num(media_abs(antigo, seu_br), 1, 'h')}</div></div>
</div>
{lista([
 "<b>A meta de 2026 da Rodagem 2.0 bate com o target:</b> nov/26 dá 112,2h na Rodagem e 112,0h no target.",
 "<b>Cinco regras novas nesta semana</b> deixaram a meta mais perto do que acontece na operação (seção 2). "
 "A maior é o <b>transbordo</b>: no real, 99% dos pacotes são processados em todo SOC, e a ferramenta antiga contava 0h (+1,5h no BWT).",
 "<b>SOC:</b> a meta de cada SOC vem das abas [T] 4.0 e 4.2. Sem meta, usa a média dos SOCs. "
 "Se o SOC for novo, a média é multiplicada por uma curva medida no real de 2026: SOC novo leva 1,4× o tempo dos antigos nos 4 primeiros meses (seção 3).",
 f"<b>2027 sem melhoria na malha:</b> a Rodagem dá {num(novo_br[-1], 1, 'h')} em nov/27, {num(gap_nov, 1, 'h')} acima do seu target. "
 "Essa diferença é o que as iniciativas de malha precisam entregar.",
 f"<b>Comparada com a ferramenta antiga, a Rodagem 2.0 fica mais perto do seu target</b> "
 f"({num(media_abs(novo_br, seu_br), 1, 'h')} contra {num(media_abs(antigo, seu_br), 1, 'h')} de distância média) "
 f"e acompanha o sobe-e-desce dos meses (correlação de {num(corr(novo_br, seu_br), 2)} contra {num(corr(antigo, seu_br), 2)}).",
])}
{caixa("Neste documento, \"BWT\" é sempre o BWT do recorte <b>SPX D2D + Fulfillment D2D, BR > BR, sem CB</b>, em horas, "
       "do pagamento até a 1ª tentativa de entrega. É o mesmo recorte das abas By Step da Rodagem e das linhas SPX D2D "
       "e Fulfillment D2D da planilha BWT Targets.", "Recorte")}
"""

# ---------- 2. O que mudou ----------
regras = [
 ["<b>Não existe tempo zero</b>", "Meta 0 digitada numa aba [T] valia 0h.",
  "0 vale como vazio: a estação usa a média do mês da aba. O mesmo vale para viagem, fila e carregamento com 0.",
  "Ex.: SOC-SP26 tinha 0h na [T] 4.2 de nov/26.", "+0,26h"],
 ["<b>Transbordo (XD) com tempo</b>", "SOC marcado \"(XD)\" no caminho tinha 0h no recebido→embalado.",
  "Usa a meta [T] 4.0 do próprio SOC.", "No real, 99% dos pacotes são embalados em todo SOC.", "+1,47h"],
 ["<b>SOC novo sem meta</b>", "Média dos SOCs.",
  "Média dos SOCs × curva pela idade do SOC (1,4 → 1,0).", "Medido nos 13 SOCs abertos em 2026.", "+0,19h"],
 ["<b>Dropoff→Pickup (M07)</b>", "Tempo diluído em 100% dos pedidos.",
  "Aberto em Target LT × Target Share da aba [T] 2.0 (4,00h para 48% dos pedidos).",
  "Igual ao By Step real; só muda a apresentação.", "0h"],
 ["<b>Estação sem meta própria</b>", "Usava a média sem avisar.",
  "Aviso na aba Check - Rodagem com a lista e os pedidos/dia.", "O maior caso: SOC-SP8 sem linha na [T] 2.1.", "0h"],
]
s2 = f"""
<p>Efeito de cada regra na meta de nov/26 (BR > BR):</p>
{tabela(["Regra", "Antes", "Agora", "Por quê", "Efeito nov/26"], regras, num_cols=(4,))}
{conta("Meta nov/26 (BR > BR)\n"
       "  sem as regras novas ........................ 110,26h\n"
       "  + não existe tempo zero .................... +0,26h  → 110,52h\n"
       "  + transbordo com tempo ..................... +1,47h  → 111,99h\n"
       "  + SOC novo sem meta (curva) ................ +0,19h  → 112,17h  ← meta de hoje")}
<p>Também entraram duas abas novas no Excel para explicar a variação da meta de um mês para o outro:
<b>Variação mês a mês</b> (por step) e <b>Variação - responsáveis</b> (por estação e rota, com o efeito em horas e a causa).
Exemplo: de out/26 para nov/26 a meta subiu {num(7.34, 2, 'h')}. {num(6.57, 2, 'h')} vieram de metas [T] que subiram
(APT +2,32h; 1º SOC +2,69h; 2º SOC +1,39h) e o resto de mudança de volume entre rotas.</p>
"""

# ---------- 3. SOC ----------
s3 = f"""
<h2>3.1 As duas etapas do SOC</h2>
<p>Cada vez que o pedido passa por um SOC, o BWT ganha duas etapas. Cada uma tem a sua aba de meta:</p>
{tabela(["Etapa", "Aba de meta", "Média dos SOCs em nov/26", "Exemplo SOC-SP8 em nov/26"],
        [["Recebido → embalado", "[T] 4.0 SOC Received to Packed", "8,34h", "8,2h"],
         ["Embalado → saída (LH transporting)", "[T] 4.2 SOC Packed to LH Transporting", "10,63h", "10,5h"],
         ["<b>Total por passagem</b>", "", "<b>18,97h</b>", "<b>18,7h</b>"]], num_cols=(2, 3), tot=(2,))}
<p>O caminho pode passar por até 4 SOCs (SOC1 a SOC4), e cada passagem soma as duas etapas. Em nov/26, 95,8% dos pedidos
passam por um 1º SOC e 57,4% por um 2º SOC. <b>O processamento nos SOCs soma 29,9h do BWT de 112,2h (27%)</b>,
o mesmo peso de todas as viagens de LH juntas (29,9h).</p>

<h2>3.2 De onde vem o número de cada SOC (a ordem)</h2>
<ol>
 <li><b>Meta própria do SOC na aba [T]</b>, no mês. É o caso de quase todos: 27 SOCs têm meta em nov/26.</li>
 <li><b>Sem meta própria</b> (célula vazia ou 0): <b>média do mês da aba</b>, isto é, a média das metas dos SOCs que têm meta.</li>
 <li><b>Se o SOC é novo</b>: essa média × <b>fator de SOC novo</b>, pela idade do SOC (seção 3.4).</li>
</ol>
{conta("Exemplo real: SOC-SP26, nov/26 (está sem meta na [T] 4.0 e tem 0 na [T] 4.2)\n"
       "  idade do SOC: 1º mês com volume real = set/26 → nov/26 é o 3º mês → fator 1,4\n"
       "  recebido → embalado = média da [T] 4.0 × 1,4 =  8,34h × 1,4 = 11,68h\n"
       "  embalado → saída    = média da [T] 4.2 × 1,4 = 10,63h × 1,4 = 14,89h\n"
       "  passagem pelo SP26 = 26,57h  (um SOC antigo médio: 18,97h)")}

<h2>3.3 Transbordo (XD): agora tem tempo</h2>
<p>Na demanda do S&amp;OP, alguns SOCs aparecem marcados "(XD)": é onde o pedido faz transbordo. A ferramenta antiga dava
<b>0h</b> de recebido → embalado nesses SOCs. Medimos no real (tempo de cada estação, jan a nov/26): <b>99% dos pacotes
recebidos em um SOC são embalados</b> (só 0,96% passam sem embalar). Ou seja, o transbordo também é processado.</p>
{conta("Exemplo real, nov/26: caminho SOC-SP8 > SOC-SC1(XD) > HUB-LSC-20 (9.245 pedidos/dia)\n"
       "  SOC-SC1, recebido → embalado:  antes 0h  →  agora 8,5h  (meta [T] 4.0 do SC1)\n"
       "  efeito em todos os caminhos com transbordo: +1,47h no BWT de nov/26")}
<p>Com isso, nas abas By Step, quem entra no SOC = quem sai do SOC, e isso virou um check automático.</p>

<h2>3.4 SOC novo: a curva de 1,4</h2>
<p><b>Pergunta:</b> um SOC que acabou de abrir roda igual a um antigo? <b>Resposta do real: não.</b></p>
<ol>
 <li><b>Base:</b> tempo real de cada SOC, mês a mês, de jan a nov/26: do recebimento até sair do SOC
 (consulta <code>historico_3_tempo_real_por_estacao.sql</code>, amostra de 5% dos pacotes).</li>
 <li><b>SOCs novos:</b> os 13 que abriram em 2026 (CE3, ES2, PR4, RJ4, SP10, SP18, MG4, SP24, SP35, PE4, RJ6, SC2, ES3).
 <b>SOCs antigos:</b> os que já operavam em jan/26.</li>
 <li><b>Comparação no mesmo mês:</b> tempo do SOC novo ÷ média dos SOCs antigos naquele mês, ponderada pelo volume.
 Comparar no mesmo mês tira a sazonalidade.</li>
 <li><b>Agrupado pela idade do SOC</b> (meses desde o 1º mês com volume), média ponderada pelo volume.</li>
</ol>
{tabela(["Idade do SOC", "Tempo do SOC novo ÷ SOCs antigos (real)", "Fator usado", "SOCs na conta"],
        [["meses 1 a 4", "1,41×", "<b>1,4</b>", "13"], ["meses 5 e 6", "1,29×", "<b>1,3</b>", "7"],
         ["mês 7", "1,19×", "<b>1,2</b>", "3"], ["mês 8 em diante", "1,04×", "<b>1,0</b>", "3"]], num_cols=(1, 2, 3))}
{tabela(["SOC novo", "Mês (idade)", "Tempo dele", "Média dos antigos", "Razão"],
        [["SOC-SP10", "jul/26 (2º mês)", "20,3h", "16,8h", "1,20×"], ["SOC-SP10", "out/26 (5º mês)", "32,5h", "17,3h", "1,88×"],
         ["SOC-PR4", "jul/26 (4º mês)", "15,2h", "16,8h", "0,90×"]], num_cols=(2, 3, 4))}
{caixa("<b>Em SP é bem pior:</b> os SOCs novos de SP (SP10, SP18, SP24, SP35) ficaram em média <b>1,95×</b> os antigos. "
       "Fora de SP (CE3, MG4, PE4, PR4, RJ6...), <b>1,07×</b>. A curva usa a média dos dois. Com só 13 SOCs, "
       "uma curva separada para SP ficaria frágil; os meses 7 e 8+ vêm de só 3 SOCs.", "Atenção", "atencao")}
<p><b>Quando a curva é usada:</b> só para SOC <b>sem meta própria</b>. Os 13 SOCs novos de 2026 já têm meta na [T]
(cerca de 19h, o nível dos antigos). Em nov/26 a curva pegou o SOC-SP26 e três SOCs que estão na demanda mas ainda não
operam (SP11, SP12, PR6): +0,19h no BWT. A curva fica em <code>premissas.toml</code> (<code>[soc_novo]</code>) e dá para mudar.</p>
{caixa("Os SOCs novos de SP (SP35 com 41h em nov/26, SP10 com 32h, SP24 com 29h) rodam muito acima da própria meta [T] "
       "(~19h). Vale levar ao dono da [T] 4.0/4.2 uma meta de rampa para SOC novo.", "Ponto para a gestão", "atencao")}
"""

# ---------- 4. Rota expressa (números de nov/26 conferidos em saida/rotas.parquet e bwt_caminhos.parquet) ----------
s_exp = f"""
<h2>4.1 O que é</h2>
<p>Rota expressa é a viagem de LH em que <b>o caminhão não para para o motorista descansar</b>: a cada 8h dirigindo,
em vez da parada de 13h, troca o motorista em 1h. As paradas curtas (1,5h a cada 5h dirigindo) são iguais.
Por isso <b>cada parada longa custa 12h a menos</b> (13 − 1).</p>
{conta("horas dirigindo = 100 ÷ 60 + (km − 100) ÷ 76\n"
       "paradas longas  = parte inteira de (horas dirigindo ÷ 8)\n"
       "paradas curtas  = parte inteira de (horas dirigindo ÷ 5)\n"
       "viagem NORMAL   = horas dirigindo + longas × 13 + curtas × 1,5\n"
       "viagem EXPRESSA = horas dirigindo + longas × 1  + curtas × 1,5\n\n"
       "Exemplo real, nov/26: SOC-SP10 > SOC-PE4 (2.612 km)\n"
       "  horas dirigindo = 1,67 + 2.512,13 ÷ 76 = 34,72h  →  4 paradas longas e 6 curtas\n"
       "  normal   = 34,72 + 4 × 13 + 6 × 1,5 = 95,72h\n"
       "  expressa = 34,72 + 4 × 1  + 6 × 1,5 = 47,72h   (48h a menos)  ← é a que vale")}

<h2>4.2 Quando a rota é expressa (o selo)</h2>
{lista(["Está na <b>planilha oficial de expressas</b> (aba Implemented routes) e o mês da rodada já passou da data de início; <b>ou</b>",
        "tem <b>750 km ou mais</b>, a origem não é 3PL e o destino não é XPT."])}
{tabela(["Rota (nov/26)", "km", "Por quê", "Tempo de viagem"],
        [["FMH-FRC-01 > SOC-PR4", "756,91", "Planilha oficial", "14,00h (a normal daria 26,31h)"],
         ["SOC-SP8 > SOC-MG4", "596,20", "Planilha oficial (vale mesmo abaixo de 750 km)", "13,00h (a normal daria 22,70h)"],
         ["SOC-SP10 > SOC-PE4", "2.612,13", "750 km ou mais", "47,72h pela fórmula expressa"],
         ["FMH-3PL-08 > SOC-BA2", "1.397,59", "Origem 3PL: não ganha selo", "49,24h pela fórmula normal"]],
        num_cols=(1,))}

<h2>4.3 De onde vem o tempo de cada rota (nov/26)</h2>
{tabela(["Ordem", "Fonte do tempo de viagem", "Rotas"],
        [["1º", "Planilha oficial de expressas (o tempo é copiado da planilha)", "296"],
         ["2º", "New TT, status ATIVA ou A INICIAR (o tempo é copiado; 42 delas têm selo por terem 750 km ou mais)", "1.510"],
         ["3º", "Fórmula por km, expressa (tem selo)", "93"],
         ["3º", "Fórmula por km, normal", "917"],
         ["–", "Ajuste manual pela lista express_route_mngmt (10 foram para a New TT, 3 para a fórmula normal)", "13"],
         ["–", "Tempo fixo no código (SOC-SP6 > HUB-LAM-02)", "1"],
         ["", "<b>Total</b>", "<b>2.830</b>"]], num_cols=(2,), tot=(6,))}
<p>O selo só muda a conta na fórmula por km. Na planilha oficial e na New TT o tempo é o da planilha.
<b>Em nov/26: 431 rotas com selo de expressa (15% das rotas), e 48% dos pedidos/dia passam por pelo menos uma delas.</b></p>
{caixa("<b>1.</b> 48 das 296 rotas da planilha oficial só aparecem lá como \"Inativa\" ou \"Expressa inativa\" e continuam "
       "usando o tempo oficial, porque a regra olha a data de ramp-up de todas as linhas e não tem data de fim. "
       "Ex.: SOC-SP8 > SOC-MG2 (51.676 pedidos/dia) usa 11h da planilha; a fórmula daria 9,43h. É igual à ferramenta antiga; "
       "vale decidir se a rota inativa sai.<br>"
       "<b>2.</b> Entre 581 e 749 km a rota normal já paga o descanso de 13h, mas o selo por distância só começa em 750 km: "
       "51 rotas nessa faixa. A maior é FMH-NFU-02 > SOC-SP2 (589 km, 18.419 pedidos/dia, 22,60h de viagem).<br>"
       "<b>3.</b> Para testar uma rota como expressa: aba <b>Simulador - Malha</b> do Excel, coluna \"Virar expressa?\" = 1; "
       "a meta de nov/26 recalcula sozinha.", "Pontos para a gestão", "atencao")}
<p class="pequeno">Conta completa e mais exemplos: PDF 3 (Como a meta é calculada), seções 6 e 7.</p>
"""

# ---------- 5. 2026 ----------
s4 = f"""
{tabela(["Mês", "Meta Rodagem 2.0", "Realizado By Step", "Seu target (planilha BWT Targets)"],
        [["set/26", "110,1h", "116,2h", "116,1h (realizado)"], ["out/26", "104,8h", "116,2h", "116,3h (realizado)"],
         ["nov/26", "<b>112,2h</b>", "112,8h (até 18/11)", "<b>112,0h</b> (target)"]], num_cols=(1, 2, 3))}
<p>Em set e out/26 a meta da Rodagem ficou abaixo do realizado porque as metas [T] desses meses estavam abaixo do que a
operação fez (por exemplo, APT de 25,4h em out/26). Para nov/26, as metas [T] subiram (APT 28,1h; SOCs ~+1,5h por etapa)
e a meta da Rodagem ficou praticamente igual ao seu target.</p>
"""

# ---------- 5. 2027 ----------
lin_br = [[f"{m}/27", num(s, 1), num(n, 1), num(a, 1), num(t, 1), sinal(n - t, 1)]
          for m, s, n, a, t in zip(MESES, sem_saz, novo_br, antigo, seu_br)]
lin_spm = [[f"{m}/27", num(n, 1), num(t, 1), sinal(n - t, 1)] for m, n, t in zip(MESES, novo_spm, seu_spm)]
s5 = f"""
<h2>6.1 Como o cenário foi montado</h2>
{lista([
 "<b>Malha:</b> os caminhos de hoje (nov/26). Nenhum caminho, SOC ou rota expressa nova. Expressa que só começa depois de nov/26 fica fora.",
 "<b>Volume:</b> forecast do S&amp;OP de 2027 (carga de 19/11/2026), por canal × estado de origem × estado de destino. "
 "Cada caminho de hoje recebe a variação do seu grupo. Estação nova do forecast entra no estado dela; destino 3PL fica fora.",
 "<b>% de Full:</b> o da planilha BWT Targets (aba Target, share BR > BR): de 8,7% em jan/27 a 14,6% em nov/27 "
 "(a carga do S&amp;OP só tem Full até fev/27).",
 "<b>Metas [T]:</b> as de nov/26 (a meta de hoje) valem para todos os meses, com as regras novas (seção 2).",
 "<b>Sazonalidade:</b> cada step sobe e desce como subiu e desceu no realizado de 2026 (By Step, jan a nov/26), "
 "<b>sem a melhoria que aconteceu ao longo de 2026</b>. Para cada step, uma linha reta passa pelos 11 meses (a tendência); "
 "o fator do mês é o quanto ele ficou acima ou abaixo da linha, comparado com novembro.",
])}
{conta("Exemplo da sazonalidade, no BWT total real de 2026:\n"
       "  janeiro: real 134,9h | linha da tendência 121,5h → 11% acima da linha (pós-pico de fim de ano)\n"
       "  novembro: real 112,8h | linha 110,5h            →  2% acima da linha\n"
       "  fator de janeiro = só o efeito de janeiro, sem os 10 meses de melhoria que vieram depois")}

<h2>6.2 Resultado, mês a mês (BR > BR, horas)</h2>
{tabela(["Mês", "Rodagem sem sazonalidade", "<b>Rodagem 2.0</b>", "Ferramenta antiga", "Seu target", "Rodagem − target"],
        lin_br, num_cols=(1, 2, 3, 4, 5))}
<div class="kpis">
 <div><div class="rot">Distância média do seu target</div><b>Rodagem 2.0: {num(media_abs(novo_br, seu_br), 1, 'h')}</b> · antiga: {num(media_abs(antigo, seu_br), 1, 'h')}</div>
 <div><div class="rot">Acompanha o sobe-e-desce (correlação)</div><b>Rodagem 2.0: {num(corr(novo_br, seu_br), 2)}</b> · antiga: {num(corr(antigo, seu_br), 2)}</div>
 <div><div class="rot">Viradas de mês no mesmo sentido</div><b>Rodagem 2.0: {mesmo_sentido(novo_br, seu_br)} de 10</b> · antiga: {mesmo_sentido(antigo, seu_br)} de 10</div>
</div>
<p><b>Leitura:</b> a Rodagem sem melhoria fica <b>acima do seu target em todos os meses</b> (de +0,4h a +5,7h). É o esperado:
o seu target tem as melhorias planejadas, e a Rodagem é a malha de hoje. <b>A diferença de cada mês é o que as iniciativas
precisam entregar</b>: em nov/27, {num(gap_nov, 1, 'h')}. As duas viradas que não batem no sentido (abr→mai e set→out) são
movimentos de menos de 1h nos dois.</p>

<h2>6.3 SPM > SPM (horas)</h2>
{tabela(["Mês", "Rodagem 2.0", "Seu target", "Diferença"], lin_spm, num_cols=(1, 2, 3))}
<p>Distância média de {num(media_abs(novo_spm, seu_spm), 1, 'h')}; sentido igual em {mesmo_sentido(novo_spm, seu_spm)} de 10 viradas.
No SPM o % de Full da sua planilha é bem mais alto (30% a 44%) e na Rodagem ele sai dos caminhos, o que explica parte da diferença.</p>

<h2>6.4 Por que a ferramenta antiga dá números diferentes</h2>
{tabela(["Motivo", "Efeito na ferramenta antiga"],
        [["Steps com 0h: as abas [T] 4.9, 5.9 e 7.1 estavam vazias no começo de 2026 (aparecem como \"-\" na tabela dela)",
          "~2 a 3,5h a menos de jan a jul/27"],
         ["Transbordo (XD) com 0h", "~1,4h a menos o ano todo"],
         ["Metas de out–nov: APT de 26,3h (a meta atual de nov/26 é 28,1h)", "~1,6h a menos em out–nov/27"],
         ["Usa os caminhos do S&amp;OP 2027, que já têm a malha planejada (FMH cai de 50% para 26% dos pedidos; XPT pela metade)",
          "Não é um cenário \"sem melhoria\""],
         ["Repete as metas [T] de cada mês de 2026, que mudam por decisão de meta (e não pela sazonalidade)",
          "Quase uma reta caindo; não acompanha o sobe-e-desce"]])}
"""

# ---------- 6. Limitações ----------
s6 = lista([
 "<b>Forecast:</b> a carga de 19/11/2026 é prévia. Quando a oficial entrar no Data Studio, rodar de novo "
 "<code>consultas/forecast_2027_por_estado.sql</code> e o cenário.",
 "<b>% de Full de 2027:</b> premissa da planilha BWT Targets (a carga só tem Full até fev/27).",
 "<b>Sazonalidade:</b> só um ano de realizado (2026). A linha reta da tendência é uma simplificação; nov/26 ainda está "
 "pela metade (até 18/11).",
 "<b>Curva de SOC novo:</b> 13 SOCs; os meses 7 e 8+ vêm de 3 SOCs. SP é bem pior que o resto.",
 "<b>SPM:</b> o forecast vem por estado, então a divisão entre SPM e o resto de SP fica a de hoje.",
 "<b>Diferença meta × real em 2026:</b> em set–out/26 a meta ficou 6 a 11h abaixo do real, por causa das metas [T]. "
 "O teste completo da Rodagem com tempos reais (FMH, HUB, XPT e rotas) é o próximo passo.",
])

s7 = tabela(["Arquivo", "O que tem"],
            [["<code>saida/Rodagem de Malha 2026-11-26.xlsx</code>", "A meta de set–nov/26 (ferramenta principal, 27 abas)"],
             ["<code>saida/Rodagem 2027 sem melhorias.xlsx</code>", "O cenário 2027: Resumo 2027, By Step antiga BR e SPM, Sazonalidade 2026"],
             ["<code>2. Rodagem de Malha 2.0 - Como funciona e como rodar.pdf</code>", "O que é, rotina, pastas, inputs"],
             ["<code>3. Rodagem de Malha 2.0 - Como a meta é calculada.pdf</code>", "Todas as contas, com exemplos reais"],
             ["<code>4. Rodagem de Malha 2.0 - O Excel de saída aba por aba.pdf</code>", "Cada aba do Excel e como ler"]])

secoes = [("1", "Resumo em uma página", s1, False), ("2", "O que mudou nesta semana", s2, False),
          ("3", "Como a meta do SOC é calculada", s3, False), ("4", "Rota expressa: o que é e como entra na meta", s_exp, False),
          ("5", "A meta de 2026 e o seu target", s4, False),
          ("6", "Target 2027 sem melhoria na malha", s5, False), ("7", "Limitações e próximos passos", s6, False),
          ("8", "Onde está cada coisa", s7, True)]
pdf = documento("1. Rodagem de Malha 2.0 - Metas de SOC e target 2027.pdf", "Rodagem de Malha 2.0 · Metas de SOC e target 2027",
                "Rodagem de Malha 2.0 · Apresentação", "Metas de SOC e target 2027",
                "Como a meta do SOC é calculada, o que mudou e como a Rodagem 2.0 se compara à ferramenta antiga e aos targets",
                "<p><b>Base:</b> rodada de 26/11/2026 · demanda S&amp;OP set–nov/26 · forecast S&amp;OP 2027 (carga de 19/11/2026) · "
                "realizado By Step jan–nov/26 · tempo real por estação jan–nov/26.</p>", secoes)
print(pdf)
