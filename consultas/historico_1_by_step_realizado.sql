-- Realizado do By Step de ABRIL a AGOSTO/2026 (meses fechados), para testar a Rodagem com meses que já passaram.
-- Rodar no Data Studio (https://datasuite.shopee.io/studio), motor Presto. Não precisa mudar nada.
--     Para outro período, troque as datas da linha PERÍODO.
-- Depois: baixar o resultado em CSV (todos os resultados) e salvar como  dados_reais\by_step_meses_antigos.csv
--     (o RODAR.bat junta esses meses no histórico dados_reais\by_step_realizado.csv, no lugar dos mesmos meses)
-- Mesmas colunas da consulta do mês atual (by_step_realizado.sql). ultimo_dia fica vazio: o mês está fechado.
-- Se algum mês vier sem linha, a tabela joao_bwt_by_step_mece não foi calculada para ele.

select date_trunc('month', attempt_date) as attempt_month, spx_channel, main_route, kpi,
       sum(bwt_n) as bwt_n, sum(bwt_d) as bwt_d,
       cast(null as date) as ultimo_dia
from dev_brbi_opslgc.joao_bwt_by_step_mece
where spx_channel in ('SPX D2D', 'SPX Fulfillment')
  and attempt_date between date '2026-04-01' and date '2026-08-31'   -- PERÍODO
group by 1, 2, 3, 4
