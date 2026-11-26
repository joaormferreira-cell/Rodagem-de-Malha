-- Diagnóstico do forecast de 2027 (mesma carga da consulta forecast_2027_por_estado.sql). Resultado pequeno (~700 linhas).
-- Mostra:
--   bloco "canal": volume por mês × operation × strategy × tipo da estação de origem (para achar o Full de mar–nov/27);
--   bloco "destino sem estado" / "origem sem estado": as estações do forecast que não estão na tabela de estações
--   (as 300 com mais volume), para encaixar o volume delas nas estações de hoje.
-- Rodar no Data Studio (https://datasuite.shopee.io/studio), motor Presto.
-- Depois: baixar o resultado em CSV e salvar como  dados_reais\forecast_2027_diagnostico.csv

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
  select cast(date_trunc('month', date(d.requested_date)) as varchar) as mes,
         d.operation, d.strategy, d.origin, d.order_destination, d.orders
  from dev_brbi_opslgc.forecast_pi_demand d
  where d.br_grass_datetime = (select c from carga)
    and date(d.requested_date) between date '2026-11-01' and date '2027-11-30'
),
canal as (
  select 'canal' as bloco, mes, operation as campo1, strategy as campo2, split_part(origin, '-', 1) as campo3,
         sum(orders) as pedidos, count(distinct origin) as estacoes
  from f
  group by 1, 2, 3, 4, 5
),
sem_destino as (
  select 'destino sem estado' as bloco, '' as mes, f.order_destination as campo1, '' as campo2, '' as campo3,
         sum(f.orders) as pedidos, 1 as estacoes
  from f left join est on est.codigo = f.order_destination
  where est.codigo is null
  group by 1, 2, 3, 4, 5
),
sem_origem as (
  select 'origem sem estado' as bloco, '' as mes, f.origin as campo1, max(f.operation) as campo2, '' as campo3,
         sum(f.orders) as pedidos, 1 as estacoes
  from f left join est on est.codigo = f.origin
  where est.codigo is null
  group by 1, 2, 3, 5
)
select * from canal
union all select * from (select * from sem_destino order by pedidos desc limit 300)
union all select * from (select * from sem_origem order by pedidos desc limit 300)
order by 1, 2, 6 desc
