# Como funciona a Rodagem de Malha 2.0

Guia em linguagem simples, para entender e explicar a ferramenta sem ler código.

## Em uma frase
A ferramenta pega **os caminhos que os pacotes fazem** (ex.: FMH → SOC São Paulo → SOC Rio → HUB Rio), calcula **quanto tempo cada trecho leva** e, no fim, **o prazo total de entrega** (BWT).

## O que tem na pasta
| O quê | Para que serve |
|---|---|
| `RODAR.bat` | **O que você usa no dia a dia:** dois cliques e sai o Excel. |
| `RODAR CENARIO 2027.bat` | O cenário **2027 sem melhoria na malha** (jan–nov/27, By Step antiga BR e SPM). |
| `1.` a `4.` `Rodagem de Malha 2.0 - ... .pdf` | **A documentação:** 1. Metas de SOC e target 2027 (apresentação) · 2. Como funciona e como rodar · 3. Como a meta é calculada · 4. O Excel de saída aba por aba. Refazer com `teste_local/gerar_documentacao/`. |
| `dados_reais/` | Os dados que você baixa (Inputs Rodagem, distâncias, demanda, estações, realizado da By Step, real por rota, Initiatives). `pronto/` é montada sozinha a cada rodada. Só no seu PC. |
| `saida/` | O resultado: `Rodagem de Malha AAAA-MM-DD.xlsx` + arquivos de apoio (são refeitos a cada rodada). |
| `consultas/` | As 2 consultas do Data Studio da rotina semanal, as `historico_*` (meses passados, uma vez só) e as `forecast_2027_*` (cenário 2027). |
| `malha/` | **A ferramenta nova** (Rodagem 2.0): o cálculo, as checagens e o Excel. |
| `99. Old/` | Também guarda o que não usamos mais: `documentação antiga/` (PDFs de 22/11), `saida antiga/` (Excels até 25/11) e `consultas/` (consulta de caminhos reais, que pedia aprovação para baixar). **O software antigo** (do Jards), ainda o oficial: os 4 scripts dos passos 1 a 4 (`network_input_to_bwt_generation.py`, `outobund_by_soc_tt_by_routes.py`, `outobund_by_soc_tt_by_routes_manual_express.py`, `bwt_calculator.py`), as peças que eles usam e o `MAPA.md` (mapa técnico). Gravam no Sheets/Hive. Para rodar: `python "99. Old/bwt_calculator.py"` (da pasta do projeto). |
| `apps_script/` | Botão **Rodagem → Atualizar resultado** da planilha de saída (ver `COMO_INSTALAR.md`). |
| `teste_local/` | `preparar_dados_reais.py` (o RODAR.bat usa), `cenario_2027_sem_melhorias.py` (o RODAR CENARIO 2027.bat usa), `gerar_documentacao/` (os PDFs), dados de exemplo e o simulador que roda o software antigo sem internet para comparar. |
| `tests/` | Testes automáticos. |
| `COMO_FUNCIONA.md` (este), `CLAUDE.md` | Guia simples · instruções para o Claude. |
| `__pycache__/`, `.pytest_cache/` | O Python cria sozinho. Pode ignorar. |

## Como rodar
**Jeito simples:** dois cliques em `RODAR.bat` (prepara os dados de `dados_reais`, calcula, confere e abre o Excel).

**O que sai (pasta `saida`):**
- `Rodagem de Malha AAAA-MM-DD.xlsx`, no padrão das planilhas de BWT do time (cor na aba, letras pretas, A1/A2 com os checks, linha 3 de checks, tabela a partir de B4, tudo o que é conta em fórmula). As abas, em seções separadas por divisórias:
  - **Comece aqui:** Leia-me (resultado do mês, índice com link para cada aba e legenda), Check (uma linha por aba; A1 = 0 é tudo certo), Check - Rodagem (conferências dos inputs e resultados), Premissas (tolerância, recortes e limites usados nas fórmulas).
  - **META >>:** Resumo BWT (por mês, canal e região), By Step BR e By Step SPM (cada etapa da By Step, SPX D2D + FF D2D: Avg time step, % Share e BWT), By Step por canal, By Step antigo BR/SPM (mesma meta no formato do output antigo), Variação mês a mês (por que cada step mudou: o tempo da estação/rota mudou × o volume mudou) e Variação - responsáveis (cada estação/rota com o efeito em horas no BWT total, a causa e de onde vem o número; a soma das linhas fecha com a variação do BWT).
  - **REAL x META >>** (se houver o realizado): Meta x Initiatives x Real (se houver `dados_reais/initiatives.csv`), Real x Meta - por etapa (mês em andamento e último mês fechado), Real x Meta - top rotas e SOCs, Real x Meta - por regra (a meta erra sempre para o mesmo lado? Só compara), Real x Meta - rotas (`consultas/lh_real_por_rota.sql`), Real x Meta - detalhe.
  - **SIMULADORES >>:** Simulador - Iniciativas (ligar e desligar cada iniciativa) e Simulador - Malha (mudar a fila de um SOC, a viagem de uma rota ou virar a rota expressa).
  - **BASES >>:** Rotas - Meta e as bases raw_meta_by_step e raw_steps_antigos (números que vêm prontos da rodagem).
- `BWT por caminho - todos os meses.csv`: o detalhe de cada caminho
- `planilha\*.csv`: para o botão **Rodagem → Atualizar resultado** da planilha de saída (ver `apps_script/COMO_INSTALAR.md`)

**Pelo terminal** do VS Code, na pasta do projeto:

| Comando | O que faz |
|---|---|
| `python -m malha rodar` | Calcula tudo e salva os resultados na pasta `saida/` (Excel para abrir, Parquet para volume grande) |
| `python -m malha comparar` | Roda a ferramenta nova **e** o processo atual com os mesmos dados e diz se deu igual |
| `python -m pytest tests -q` | Roda os testes automáticos (igualdade com o processo atual + teste com 100 mil caminhos) |

Por padrão usa os dados de exemplo (`teste_local/dados_exemplo`). Para outros dados: `--dados <pasta>`.

## As partes (cada uma é um arquivo, com uma função clara)

```
malha/
  config/premissas.toml   ← TODOS os números de negócio (750 km, 4h, velocidades...). Mudou a regra? Muda aqui.
  config/fontes.toml      ← de qual planilha e aba vem cada input
  leitura.py              ← lê os inputs
  calculo/
    distancias.py         ← distância de cada trecho
    malha.py              ← ETAPA 1: monta os caminhos
    tempo_viagem.py       ← fórmula de tempo de viagem por km
    rotas.py              ← ETAPA 2: veículos, espera e tempo de cada rota
  pipeline.py             ← junta as etapas na ordem
  comparar.py             ← confere contra o processo atual
```

## Passo a passo do cálculo

### Etapa 1 — Montar a malha (`calculo/malha.py`)
1. Recebe a demanda: cada caminho e quantos pacotes por dia passam nele (ADO).
2. Tira caminhos com destino 3PL.
3. Para cada trecho do caminho, acha a distância:
   - se está **cadastrada** (planilha de distâncias), usa — vale nos dois sentidos;
   - senão, calcula pela **linha reta entre as estações × 1,4** (as estradas não são retas);
   - se a estação não tem localização, marca **-1** e o caminho vai para a lista de erros.
4. Coloca cada estação na sua coluna: FMH, SOC1 a SOC4, LMH (HUB), XPT.

### Etapa 2 — Calcular cada rota (`calculo/rotas.py`)
1. **Quebra** cada caminho nos seus trechos e **soma os pacotes** de todos os caminhos que passam no mesmo trecho.
2. **Veículos:** enche carretas; sobra pequena (< 1.000 pacotes) não abre veículo; sobra grande (> 70% de uma carreta) abre mais uma; o resto vai num truck.
3. **Espera para sair** (só SOC → SOC): 12h ÷ número de veículos, nunca menos de 4h, + tempo de carregar.
4. **Tempo de viagem**, nesta ordem de prioridade:
   1. rota na planilha oficial de **expressas** (já ativa no mês) → tempo oficial;
   2. rota na planilha **New TT** → tempo de lá;
   3. senão, **cálculo pela distância** (velocidade + paradas do motorista).
   Rotas de 750 km ou mais ganham o selo de expressa.
5. **Fila no destino:** tempo para descarregar no SOC de destino. Rotas que terminam em HUB ou XPT não têm fila.
6. **Tempo total da rota** = viagem + fila.

Cada rota diz **de onde veio o tempo de viagem** (coluna `fonte_tt`): Expressa oficial, New TT, Cálculo por km, Air LH ou Valor fixo.

### Etapa 3 — Ajuste manual de expressas (`calculo/ajuste_expressas.py`)
A lista `express_route_mngmt` diz quais rotas o time quer (ou não) como expressa. Só essas rotas mudam: troca o selo e recalcula o tempo de viagem. O resto fica igual.

### Etapa 4 — BWT por caminho (`calculo/bwt.py`)
Soma o tempo de **cada etapa do pacote**, do pagamento até a 1ª tentativa de entrega (35 etapas, lista completa em `COMPONENTES` no arquivo). Cada etapa vem de:
- **meta da estação** (abas [T] da planilha de metas) — estação sem meta usa a **média** do mês;
- **tempo da rota** (TTFinal das etapas 2 e 3) — para as viagens;
- etapa que o caminho não tem (ex.: não passa por SOC2) **vale 0**.

Saídas: BWT por caminho (`bwt_caminhos`), resumo por grupo × pacotes (`bwt_resumo` = aba raw_bwt) e até o 1º SOC (`bwt_1o_soc` = raw_data_1st_SOC).

## Como sabemos que está certo
Toda parte nova é comparada com o processo atual, **com os mesmos dados**, coluna por coluna (`python -m malha comparar`). Só avança quando dá igual.

| Parte | Resultado |
|---|---|
| Malha (etapa 1) | 8 de 8 caminhos iguais, 22 colunas |
| Rotas (etapa 2) | 12 de 12 rotas iguais, 23 colunas |
| Ajuste de expressas (etapa 3) | 12 de 12 rotas iguais, 23 colunas |
| BWT (etapa 4) | iguais nos dados de exemplo **e** em ~5.900 caminhos sorteados com todos os casos (aeroporto, cross-dock, FBS, XPT, sem HUB, 4 SOCs) |
| Volume | 100 mil caminhos, etapas 1 a 4, em ~14 segundos |

## Dados reais
1. Coloque em `dados_reais/`: `Inputs Rodagem.xlsx`, `0.0 Distances Available.csv`, `demanda_bwt.csv`, `station_names.csv`.
2. `python teste_local/preparar_dados_reais.py` → monta `dados_reais/pronto/`.
3. `python -m malha comparar --dados dados_reais/pronto`.

`dados_reais/` não vai para o GitHub (dados da empresa).

## Acompanhar o mês (toda semana)
As duas consultas pegam sozinhas **o mês atual até ontem**. Não precisa mudar data.
1. No Data Studio (Presto), rode `consultas/lh_real_por_rota.sql` e salve o CSV (todos os resultados) como `dados_reais/lh_real_mes_atual.csv`.
2. Rode `consultas/by_step_realizado.sql` e salve como `dados_reais/by_step_mes_atual.csv`.
3. Dois cliques no `RODAR.bat`. Ele junta o mês atual no histórico (`lh_real_por_rota.csv` e `by_step_realizado.csv`) e gera o Excel.

No Excel: **Real x Meta - por etapa** (mês em andamento × meta, até o último dia com dado), **Real x Meta - top rotas e SOCs** e **Real x Meta - por regra**.

## Meses passados (teste da Rodagem × By Step, uma vez só)
No Data Studio (Presto), rode e salve cada CSV em `dados_reais/` (se der tempo esgotado, rode em partes trocando a linha PERÍODO):
1. `consultas/historico_1_by_step_realizado.sql` → `by_step_meses_antigos.csv` (abr–ago; o RODAR.bat junta no histórico).
2. `consultas/historico_2_lh_real_por_rota.sql` → `lh_real_meses_antigos.csv` (abr–ago; o RODAR.bat junta no histórico).
3. `consultas/historico_3_tempo_real_por_estacao.sql` → `tempo_real_estacoes.csv` (tempo real de cada SOC/FMH/HUB/XPT por mês desde jan/26: real × meta [T] e curva de ramp-up de SOC novo).
4. `consultas/historico_4_etapas_por_estacao.sql` → `tempo_real_etapas.csv` (tempo real de cada estação nas etapas que antes usavam a média Brasil do By Step: coleta → recebido no FMH/SOC, chegou → recebido no HUB/XPT, saiu para entrega → 1ª tentativa e FBS pago → saída; jul/26 até ontem). No modo real × Targets, cada estação passa a usar o próprio tempo; etapa sem esse arquivo continua na média Brasil (AVISO na Check - Rodagem).

## Regras de apresentação da By Step
- **M07 Dropoff to Pickup:** o BWT usa a 1ª linha da [T] 2.0 (LT*Share, tempo diluído em todos os pedidos SPX). Na meta By Step ela fica aberta em **Target LT × Target Share** da própria aba (linhas 2 e 3, `[by_step]` em premissas.toml): tempo e % dos pedidos que passam por dropoff (Big Seller + PUDO), como no real. O BWT não muda; a aba `raw_meta_by_step` mostra o % usado (`pct_dropoff`). Check de input: LT*Share = Target LT × Target Share.
- **Estação sem meta própria:** usa a média do mês da aba [T]. A aba Check - Rodagem lista todas (AVISO) com os pedidos/dia.

## Cenário: ano que vem sem melhoria na malha
`python teste_local/cenario_2027_sem_melhorias.py` → `saida/Rodagem 2027 sem melhorias.xlsx` (By Step antiga BR > BR e SPM > SPM, jan–nov/27). Malha = caminhos de nov/26; volume = forecast S&OP por canal × estado × estado (`consultas/forecast_2027_por_estado.sql` e `forecast_2027_diagnostico.sql`); % Full de mar–nov/27 = premissa no topo do script (o forecast de 19/11 só tem Full até fev/27); metas [T], APT, dropoff e fila = mesmo mês de 2026 (mês de 2026 sem meta na aba usa o 1º mês com meta); rotas e expressas = as de nov/26. Lógica em `malha/cenario.py`.

## Regras de SOC (decididas em 26/11/2026; o modo `comparar` com o software antigo desliga as duas)
- **Transbordo (XD):** o SOC marcado "(XD)" no caminho tem o recebido→embalado do próprio SOC ([T] 4.0), porque no real ~99% dos pacotes são embalados em todo SOC. O software antigo dava 0h. Premissa `[bwt] xd_com_recebido_embalado`. Efeito: cerca de +1,4h no BWT Brasil (set–nov/26). Com isso, nas abas By Step o SOC recebido = SOC saída e virou check.
- **SOC novo sem meta própria** ([T] 4.0/4.2): média do mês da aba × fator pela idade do SOC (meses desde o 1º mês com volume na base `tempo_real_estacoes`): 1,4× nos 4 primeiros meses, 1,3× nos meses 5–6, 1,2× no 7º e 1,0× depois. SOC que não aparece no real conta como recém-aberto. Calibrado com os 13 SOCs abertos em 2026 (em SP, eles rodaram ~2× os SOCs antigos; fora de SP, ~1,1×). Premissa `[soc_novo] fatores_por_mes`. Sem a base do real, fica só a média (AVISO).
