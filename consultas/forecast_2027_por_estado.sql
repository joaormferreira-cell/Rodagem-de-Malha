-- Forecast S&OP de 2027 (jan a nov) e de nov/2026 (base de comparação), somado por mês × canal × estado de origem ×
-- estado de destino. Serve para o cenário "2027 sem melhorias na malha": os caminhos ficam os de hoje e cada caminho
-- recebe a variação de volume do seu grupo (canal + estado de origem + estado de destino).
-- Rodar no Data Studio (https://datasuite.shopee.io/studio), motor Presto. Resultado pequeno (~10 mil linhas).
-- Depois: baixar o resultado em CSV (todos os resultados) e salvar como  dados_reais\forecast_2027_por_estado.csv
--
-- CARGA: usa a carga mais nova do forecast que já tem nov/2027 (coluna "carga" mostra qual foi).
--     Para usar outra carga, troque  (select c from carga)  na linha CARGA pela data dela, entre aspas,
--     ex.:  '2026-11-19 10:00:00.000'
-- Canal: origem FBS-* = Fulfillment; o resto = SPX. Origens CB (FMH-VCP, FMH-GIG, FMH-GRU) ficam fora, como na Rodagem.
-- Estação sem estado na tabela de estações vira "SEM ESTADO".

with carga as (
  select max(br_grass_datetime) as c
  from dev_brbi_opslgc.forecast_pi_demand
  where date(requested_date) between date '2027-11-01' and date '2027-11-30'
),
est as (
  select station_code as codigo, max(state_name) as estado
  from dev_brbi_opslgc.joao_malha_station_names
  group by 1
),
f as (
  select date_trunc('month', date(d.requested_date)) as mes,
         case when d.origin like 'FBS-%' then 'Fulfillment' else 'SPX' end as canal,
         d.origin, d.order_destination, d.orders, d.br_grass_datetime
  from dev_brbi_opslgc.forecast_pi_demand d
  where d.br_grass_datetime = (select c from carga)                                           -- CARGA
    and (date(d.requested_date) between date '2027-01-01' and date '2027-11-30'
         or date(d.requested_date) between date '2026-11-01' and date '2026-11-30')
    and substr(d.origin, 1, 7) not in ('FMH-VCP', 'FMH-GIG', 'FMH-GRU')
)
select f.mes,
       f.canal,
       coalesce(eo.estado, 'SEM ESTADO') as estado_origem,
       coalesce(ed.estado, 'SEM ESTADO') as estado_destino,
       sum(f.orders) as pedidos_mes,
       max(f.br_grass_datetime) as carga
from f
left join est eo on eo.codigo = f.origin
left join est ed on ed.codigo = f.order_destination
group by 1, 2, 3, 4
order by 1, 5 desc
