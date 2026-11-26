"""PDF 2: o que é, como rodar, a pasta, os inputs e o que cada área mantém (reaproveita capítulos de 22/11, corrigidos)."""
import json
import re

from docgen import AQUI, caixa, documento, lista, passos, tabela

caps = json.loads((AQUI / "caps_antigos.json").read_text(encoding="utf-8"))
cap = {k[:2]: v for k, v in caps.items()}


def corpo(chave, novo_num, trocas=()):
    """Capítulo antigo sem o <section>/<h1>, com as subseções renumeradas e as trocas aplicadas (cada uma tem de existir)."""
    h = cap[chave]
    h = re.sub(r"^<section[^>]*>\s*<h1[^>]*>.*?</h1>", "", h, flags=re.S)
    h = re.sub(r"</section>\s*(<!--.*?-->\s*)*$", "", h.strip(), flags=re.S)
    h = re.sub(r"(<h2[^>]*>)\s*\d+\.(\d+)", lambda m: f"{m.group(1)}{novo_num}.{m.group(2)}", h)
    for a, b in trocas:
        assert a in h, (chave, a[:60])
        h = h.replace(a, b)
    return h


# ---------- 1. Resumo ----------
s1 = f"""
<p>A <b>Rodagem de Malha 2.0</b> calcula a <b>meta de BWT</b> (do pagamento até a 1ª tentativa de entrega) de cada
caminho da malha e de cada etapa, a partir da <b>demanda do S&amp;OP</b> (quais caminhos e quantos pedidos) e das
<b>metas [T] das áreas</b> (tempo de cada estação). Ela substitui os 4 scripts antigos (pasta <code>99. Old</code>),
com as mesmas contas mais as regras novas de 26/11/2026, e entrega tudo num Excel com checks.</p>
{tabela(["O que", "Hoje (rodada de 26/11/2026)"],
        [["Meta de BWT nov/26 (SPX D2D + FF D2D, BR > BR)", "<b>112,2h</b> (target da planilha BWT Targets: 112,0h)"],
         ["Meses calculados", "set, out e nov/26 (os meses da demanda S&amp;OP baixada)"],
         ["Checks do Excel", "todos OK (célula A1 = 0)"],
         ["Checagens de input e resultado", "96 OK, 9 avisos, 0 erros"],
         ["Testes automáticos", "38 passaram"],
         ["Tempo para rodar", "cerca de 2 minutos (RODAR.bat)"],
         ["Cenário 2027 sem melhoria na malha", "nov/27 = 108,7h (target: 105,1h) — ver o PDF 1"]])}
<h2>Os 4 documentos</h2>
{tabela(["Documento", "Para quê"],
        [["<b>1. Metas de SOC e target 2027</b>", "Apresentação: como o SOC é calculado, o que mudou, 2026 × target e o cenário 2027 × ferramenta antiga × target"],
         ["<b>2. Como funciona e como rodar</b> (este)", "O que é, rotina, a pasta, os inputs, quem mantém o quê, pendências"],
         ["<b>3. Como a meta é calculada</b>", "Todas as contas, passo a passo, com exemplos reais"],
         ["<b>4. O Excel de saída aba por aba</b>", "Cada aba do Excel: o que mostra, de onde vem cada coluna e os checks"]])}
"""

# ---------- 2. Como rodar ----------
s2 = f"""
<h2>2.1 Toda semana (acompanhar o mês)</h2>
{passos([
 "No Data Studio (Presto), rode <code>consultas/lh_real_por_rota.sql</code> e salve o CSV como <code>dados_reais\\lh_real_mes_atual.csv</code>.",
 "Rode <code>consultas/by_step_realizado.sql</code> e salve como <code>dados_reais\\by_step_mes_atual.csv</code>.",
 "Dois cliques em <b>RODAR.bat</b>. Ele junta o mês atual no histórico, calcula e abre o Excel <code>saida\\Rodagem de Malha AAAA-MM-DD.xlsx</code>.",
 "No Excel, comece pela aba <b>Leia-me</b>. A célula A1 de toda aba tem de ser 0 (nenhum check com FALSE).",
])}
<h2>2.2 Quando um input muda (metas, demanda, rotas)</h2>
{passos([
 "Baixe a planilha <b>Inputs Rodagem</b> como Excel e salve como <code>dados_reais\\Inputs Rodagem.xlsx</code>.",
 "Se mudou a distância: baixe a aba de distâncias como <code>dados_reais\\0.0 Distances Available.csv</code>.",
 "Se mudou a demanda (forecast novo): baixe a tabela <code>dev_brbi_opslgc.joao_malha_demanda_bwt</code> como <code>dados_reais\\demanda_bwt.csv</code>.",
 "Dois cliques em <b>RODAR.bat</b>.",
])}
<h2>2.3 Uma vez: histórico de meses passados (feito em 26/11/2026)</h2>
<p>Servem para a sazonalidade, para a curva de SOC novo e para o teste com meses passados. Se precisar refazer:</p>
{tabela(["Consulta (pasta consultas)", "Salvar em dados_reais como", "Para quê"],
        [["historico_1_by_step_realizado.sql", "by_step_meses_antigos.csv", "By Step realizado abr–ago/26"],
         ["historico_1b_by_step_realizado_jan_mar.sql", "by_step_meses_antigos_2.csv", "By Step realizado jan–mar/26"],
         ["historico_2_lh_real_por_rota.sql", "lh_real_meses_antigos.csv", "Tempo real das rotas abr–ago/26"],
         ["historico_3_tempo_real_por_estacao.sql", "tempo_real_estacoes.csv", "Tempo real de cada SOC/FMH/HUB/XPT, jan–nov/26 (idade dos SOCs e curva de SOC novo)"]])}
{caixa("O RODAR.bat junta sozinho os arquivos <code>*_meses_antigos*.csv</code> no histórico (no lugar dos mesmos meses) e copia "
       "o <code>tempo_real_estacoes.csv</code> para a rodada. Se um download pedir aprovação do gestor, a consulta é grande "
       "demais: rode em partes trocando a linha PERÍODO e salve como <code>_1</code>, <code>_2</code>...", "Como entram")}
<h2>2.4 Cenário 2027 sem melhoria na malha</h2>
{passos([
 "No Data Studio, rode <code>consultas/forecast_2027_por_estado.sql</code> e salve como <code>dados_reais\\forecast_2027_por_estado.csv</code>. "
 "Rode também <code>consultas/forecast_2027_diagnostico.sql</code> → <code>dados_reais\\forecast_2027_diagnostico.csv</code>. "
 "(Usam a carga mais nova do forecast que já tem nov/27; a coluna \"carga\" mostra qual foi.)",
 "Dois cliques em <b>RODAR CENARIO 2027.bat</b> (cerca de 6 minutos). Sai <code>saida\\Rodagem 2027 sem melhorias.xlsx</code>.",
 "O % de Full de cada mês de 2027 fica no topo de <code>teste_local\\cenario_2027_sem_melhorias.py</code> (hoje: o da planilha BWT Targets).",
])}
<h2>2.5 Se der problema</h2>
{tabela(["O que aparece", "O que fazer"],
        [["\"A rodagem parou\" com ERRO", "A lista está em <code>saida\\checagens.xlsx</code>, com a coluna \"o que fazer\". Corrija o input e rode de novo."],
         ["\"FALTA UM INPUT\"", "Falta um arquivo na pasta dados_reais. A mensagem diz qual."],
         ["\"está aberto no Excel: salvando como ...\"", "O Excel anterior estava aberto. O novo sai com a hora no nome. Feche e use o novo."],
         ["Célula A1 do Excel diferente de 0", "Algum check deu FALSE. A aba Check diz em qual aba; na aba, o check FALSE fica vermelho."]])}
<h2>2.6 Comandos extras (terminal do VS Code, na pasta do projeto)</h2>
{tabela(["Comando", "O que faz"],
        [["<code>python -m malha rodar --dados dados_reais/pronto --saida saida</code>", "O mesmo cálculo do RODAR.bat, sem preparar os dados"],
         ["<code>python -m malha comparar --dados dados_reais/pronto</code>", "Compara com o software antigo (com as regras novas desligadas): tem de dar igual"],
         ["<code>python -m pytest tests -q</code>", "Roda os 38 testes automáticos"]])}
"""

# ---------- 3. A pasta ----------
s3 = tabela(["Arquivo ou pasta", "O que é", "Mexer?"],
            [["<b>RODAR.bat</b>", "Roda a meta (rotina normal)", "Usar"],
             ["<b>RODAR CENARIO 2027.bat</b>", "Roda o cenário 2027 sem melhoria na malha", "Usar"],
             ["<b>1. a 4. ... .pdf</b>", "Esta documentação", "Ler"],
             ["<code>saida\\</code>", "Resultados: Excel da meta, Excel do cenário 2027, CSV por caminho, CSVs para a planilha, Parquet", "Abrir"],
             ["<code>dados_reais\\</code>", "Os inputs baixados (não vai para o GitHub: são dados da empresa). <code>pronto\\</code> é montado pelo RODAR.bat", "Só salvar os downloads"],
             ["<code>consultas\\</code>", "As consultas do Data Studio (semanal, histórico, forecast 2027)", "Copiar e colar no Data Studio"],
             ["<code>malha\\</code>", "O código da ferramenta. <code>malha\\config\\premissas.toml</code> tem os números de negócio (anexo B)", "Só com aprovação"],
             ["<code>teste_local\\</code>", "Preparar os dados, o cenário 2027, o simulador do software antigo (para comparar) e os dados de exemplo dos testes", "Não"],
             ["<code>tests\\</code>", "Os 38 testes automáticos", "Não"],
             ["<code>apps_script\\</code>", "O botão \"Rodagem → Atualizar resultado\" da planilha oficial (em teste)", "Ver COMO_INSTALAR.md"],
             ["<code>COMO_FUNCIONA.md</code> / <code>CLAUDE.md</code>", "Guia técnico curto / instruções para o assistente de código", "Não"],
             ["<code>99. Old\\</code>", "O software antigo (4 scripts), a documentação de 22/11, os Excels de saída até 25/11 e a consulta de caminhos que não usamos", "Só consulta"]])

# ---------- capítulos reaproveitados ----------
s_gloss = corpo("3P", "5", [(
    'SOC em que o pacote só passa, sem reprocessar. Nele, recebido → embalado vale 0 no BWT operacional. O total "XD" conta mesmo assim.',
    'SOC onde o pedido faz transbordo (marcado "(XD)" no caminho da demanda). Desde 26/11/2026 ele tem o recebido → embalado '
    'da meta [T] 4.0 do próprio SOC, porque no real 99% dos pacotes são embalados em todo SOC (a ferramenta antiga dava 0h).')])
s_inputs = corpo("5O", "6", [
    ("Liga as abas Meta x Realizado, Ponte do BWT e Onde atacar.",
     "Liga as abas Real x Meta - detalhe, Real x Meta - por etapa e Real x Meta - top rotas e SOCs."),
    ('Liga Rotas meta x real, Regra x Real, Onde atacar e o "virar expressa" com a velocidade real.',
     'Liga Real x Meta - rotas, Real x Meta - por regra, Real x Meta - top rotas e SOCs e o "virar expressa" do Simulador - Malha.'),
    ("Liga Rodagem x Initiatives x Real e o Simulador de iniciativas.", "Liga Meta x Initiatives x Real e o Simulador - Iniciativas."),
]) + caixa("Arquivos novos de 26/11/2026 (opcionais): <code>tempo_real_estacoes.csv</code> (idade dos SOCs e curva de SOC novo), "
           "<code>by_step_meses_antigos*.csv</code> e <code>lh_real_meses_antigos*.csv</code> (histórico), "
           "<code>forecast_2027_por_estado.csv</code> e <code>forecast_2027_diagnostico.csv</code> (cenário 2027). "
           "Como baixar: seção 2.", "Novos")
s_areas = corpo("6O", "7", [
    ("SOC sem meta: média.", "SOC sem meta: média dos SOCs × curva de SOC novo (1,4 nos 4 primeiros meses; ver PDF 1)."),
    ("Estação sem meta não para a rodagem: usa a média das estações do mês. Mas isso esconde o problema, então vale preencher.",
     "Estação sem meta não para a rodagem: usa a média das estações do mês. Mas isso esconde o problema, então vale preencher: "
     "a aba Check - Rodagem lista toda estação sem meta própria, com os pedidos/dia. Meta 0 vale como vazio (não existe tempo zero)."),
])
s_porque = corpo("11", "8")
s_certo = corpo("12", "9")
s_certo = re.sub(r"17 testes", "38 testes", s_certo)
s_certo = re.sub(r"22/11/2026: (<b>)?17 passaram", r"26/11/2026: \g<1>38 passaram", s_certo)
s_certo += caixa("Desde 26/11/2026 a Rodagem tem regras que o software antigo não tem (tempo zero, transbordo com tempo, curva de "
                 "SOC novo). A comparação de igualdade com o software antigo (<code>python -m malha comparar</code> e o teste "
                 "de paridade) é feita com essas regras desligadas, e continua dando igual.", "Regras novas × igualdade")
s_perg = corpo("14", "11", [
    ("Na aba Onde atacar, o tempo dentro dos SOCs (não há realizado por SOC).",
     "Na aba Real x Meta - top rotas e SOCs, o tempo dentro dos SOCs (o realizado por SOC existe desde 26/11 na base "
     "tempo_real_estacoes, mas ainda não entra nessa aba)."),
])
s_etapas = corpo("AA", "A", [
    ('As 4 colunas "_full" não entram no BWT operacional (<code>bwt_total_hours</code>); entram no total XD (<code>bwt_total_hours_XD</code>) no lugar da coluna sem "_full".',
     'As 4 colunas "_full" não entram no BWT operacional (<code>bwt_total_hours</code>); entram no total XD (<code>bwt_total_hours_XD</code>) '
     'no lugar da coluna sem "_full". Desde 26/11/2026 (transbordo com tempo) as duas ficaram iguais.'),
])
s_etapas = s_etapas.replace("(0 se cross-dock)", "(transbordo: meta [T] 4.0 do próprio SOC)").replace(
    "(mesmo se cross-dock)", "(com transbordo; igual à linha de cima desde 26/11)")
novas = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in [
    ("Não existe tempo zero (<code>[entradas] zero_e_vazio</code>)", "ligado", "Metas, viagem, fila e carregamento: 0 vale como vazio"),
    ("Transbordo com tempo (<code>[bwt] xd_com_recebido_embalado</code>)", "ligado", "SOC \"(XD)\": recebido → embalado da [T] 4.0 do SOC"),
    ("Curva de SOC novo (<code>[soc_novo] fatores_por_mes</code>)", "1,4 · 1,4 · 1,4 · 1,4 · 1,3 · 1,3 · 1,2 · depois 1,0", "SOC sem meta própria: média × fator pela idade"),
    ("Linhas da [T] 2.0 (<code>[by_step]</code>)", "Target LT = linha 2 · Target Share = linha 3 · padrão 45%", "M07 Dropoff → Pickup na visão By Step"),
])
s_prem = corpo("BN", "B")
k = s_prem.rfind("</tbody>")
s_prem = s_prem[:k] + novas + s_prem[k:]
s_end = corpo("CE", "C")

s10 = lista([
 "<b>Acessos</b> para a ferramenta buscar os inputs sozinha (chave do Google e do Data Service). Hoje os arquivos são baixados à mão.",
 "<b>Forecast oficial:</b> a demanda usada é a carga de 04/09/2026 (set–nov/26) e o cenário 2027 usa a carga de 19/11/2026 (prévia). "
 "Quando sair a oficial, refazer a demanda (dez/26 em diante) e o forecast 2027.",
 "<b>Metas faltando:</b> o SOC-SP8 não tem linha na [T] 2.1 (1,1 milhão de pedidos/dia usam a média); o SOC-SP26 está sem meta na [T] 4.0/4.2. "
 "Lista completa na aba Check - Rodagem.",
 "<b>SOCs novos de SP</b> rodam muito acima da meta [T] (SP35 41h, SP10 32h): levar uma meta de rampa ao dono da [T] 4.0/4.2.",
 "<b>FBS:</b> a demanda manda ~70% do FBS por um SOC; no real são ~57% (mais FBS direto ao HUB). Falar com o S&amp;OP.",
 "<b>Teste completo com tempo real</b> (FMH, HUB, XPT e rotas, abr–ago/26): os dados já foram baixados.",
 "<b>Botão de gravação</b> na planilha oficial: testar na cópia.",
 "<b>Aprovação da gestão</b> para a Rodagem 2.0 virar a oficial.",
 "<b>Git:</b> as alterações de 26/11/2026 ainda não foram salvas no repositório.",
])

secoes = [("1", "Resumo", s1, False), ("2", "Como rodar", s2, False), ("3", "A pasta: o que é cada coisa", s3, False),
          ("4", "O que sai", tabela(["Arquivo (pasta saida)", "O que tem"],
                                    [["<b>Rodagem de Malha AAAA-MM-DD.xlsx</b>", "A meta: 27 abas (ver o PDF 4)"],
                                     ["<b>Rodagem 2027 sem melhorias.xlsx</b>", "O cenário 2027: Resumo 2027, By Step antiga BR e SPM, Sazonalidade 2026, Check, Premissas e a base"],
                                     ["BWT por caminho - todos os meses.csv", "As 35 etapas de cada caminho, todos os meses (separador ;)"],
                                     ["planilha\\*.csv", "Os 3 arquivos para o botão da planilha oficial (Network BWT output, raw_bwt, raw_data_1st_SOC)"],
                                     ["*.parquet", "Todas as tabelas completas (para sistemas)"],
                                     ["checagens.xlsx", "Só quando a rodagem para com ERRO: a lista do que corrigir"]]), False),
          ("5", "Palavras que aparecem no documento", s_gloss, False), ("6", "Os inputs, um por um", s_inputs, False),
          ("7", "O que cada área precisa manter", s_areas, False), ("8", "Por que assim (e não de outro jeito)", s_porque, False),
          ("9", "Como sabemos que está certo", s_certo, False), ("10", "Pendências", s10, False),
          ("11", "Perguntas que a gestão pode fazer", s_perg, False), ("A", "As 35 etapas do BWT", s_etapas, False),
          ("B", "Números de negócio (premissas)", s_prem, False), ("C", "Endereços das planilhas e tabelas", s_end, False)]
print(documento("2. Rodagem de Malha 2.0 - Como funciona e como rodar.pdf", "Rodagem de Malha 2.0 · Como funciona e como rodar",
                "Rodagem de Malha 2.0 · Documentação", "Como funciona e como rodar",
                "O que é, como rodar, a pasta, os inputs, quem mantém cada aba e o que falta",
                "<p><b>Para:</b> quem roda a ferramenta e quem mantém os inputs.</p>", secoes))
