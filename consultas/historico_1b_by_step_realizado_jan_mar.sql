-- Realizado do By Step de JANEIRO a MARÇO/2026 (meses fechados): completa a sazonalidade real de 2026 para o
-- cenário "2027 sem melhoria na malha". É a mesma consulta de historico_1_by_step_realizado.sql, só com outras datas.
-- Rodar no Data Studio (https://datasuite.shopee.io/studio), motor Presto. Não precisa mudar nada.
-- Depois: baixar o resultado em CSV (todos os resultados) e salvar como  dados_reais\by_step_meses_antigos_2.csv
--     (o RODAR.bat junta esses meses no histórico dados_reais\by_step_realizado.csv)

select date_trunc('month', attempt_date) as attempt_month, spx_channel, main_route, kpi,
       sum(bwt_n) as bwt_n, sum(bwt_d) as bwt_d,
       cast(null as date) as ultimo_dia
from dev_brbi_opslgc.joao_bwt_by_step_mece
where spx_channel in ('SPX D2D', 'SPX Fulfillment')
  and attempt_date between date '2026-01-01' and date '2026-03-31'   -- PERÍODO
group by 1, 2, 3, 4
