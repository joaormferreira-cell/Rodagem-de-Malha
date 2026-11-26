-- OPCIONAL / PARADA (26/11/2026): o resultado tem ~186 mil linhas e o Data Studio pede aprovação do gestor para
-- baixar. O teste de abr–ago é feito sem ela (consultas 1, 2 e 3). Só rodar se um dia der para baixar sem aprovação.
-- Caminhos REAIS dos pedidos (por quais estações cada pedido passou), por mês, de ABRIL a AGOSTO/2026.
-- Mesmo formato da demanda (period_start, origin, destination, path, forecast_ado), mais o canal e os pedidos no mês.
-- Para que serve:
--   1. comparar o caminho que a demanda S&OP manda com o caminho real (ex.: quanto do FBS vai para um SOC e quanto
--      vai direto para o HUB);
--   2. rodar a Rodagem com o volume real de meses passados (teste: a Rodagem com o tempo real tem que dar o By Step).
-- Rodar no Data Studio (https://datasuite.shopee.io/studio), motor Presto.
-- Depois: baixar o resultado em CSV (todos os resultados) e salvar como  dados_reais\caminhos_reais.csv
--
-- AMOSTRA: usa 5% dos pedidos (sempre os mesmos: escolhidos pelo número do pedido), senão passa do limite de memória
-- do Data Studio. pedidos_mes e forecast_ado = estimativa do total (× 20).
-- TAMANHO: só sai linha por caminho quando ele tem 15 pedidos ou mais na amostra (≈ 300 no mês, 10 por dia; ≈ 98%
-- do volume); os caminhos menores somam numa linha "OUTROS" por mês e canal. Assim o arquivo fica com ~240 mil
-- linhas, abaixo do limite que pede aprovação para baixar, e o total de pedidos do mês continua certo.
--
-- Regras:
--   canal igual ao do By Step: SPX D2D (91003, 90016) e SPX Fulfillment (91007), com última milha SPX;
--   o caminho tem só FBS, FMH, SOC, HUB e XPT (ponto de dropoff, aeroporto e OF Hub ficam de fora, como na demanda);
--   SOC onde o pacote foi recebido e não foi embalado vira "(XD)" (transbordo), como na demanda;
--   forecast_ado = pedidos do mês ÷ dias do mês (a demanda S&OP divide por dias úteis: compare o % de cada caminho,
--   não o número absoluto).

with est as (
  select cast(station_id as varchar) as id, max(station_code) as codigo
  from dev_brbi_opslgc.joao_malha_station_names
  group by 1
),
canal as (
  select consignment_no as sid,
         max(case when fulfillment_channel_id = 91007 then 'SPX Fulfillment' else 'SPX D2D' end) as canal
  from sls_mart.dwd_parcel_detail_union_nonsensitive_v2_df_br
  where fulfillment_channel_id in (91003, 90016, 91007)
    and lm_shipment_provider in ('SPX', 'Shopee Xpress', 'SPX Express', 'SPX Xpress')
    and date(try_cast(lm_first_attempt_delivery_datetime as timestamp))
        between date '2026-04-01' and date '2026-08-31'                               -- PERÍODO
    and crc32(to_utf8(cast(consignment_no as varchar))) % 20 = 0                     -- AMOSTRA de 5%
  group by 1
),
trechos as (
  select l.shipment_id, l.station_sequence, a.canal,
         max(cast(date_trunc('month', l.grass_date) as varchar)) as mes,
         max(cast(l.actual_station_id as varchar)) as id,
         max(try_cast(l.actual_station_type as integer)) as tipo,
         min(try_cast(l.received_datetime as timestamp)) as recebido,
         min(try_cast(l.packed_datetime as timestamp)) as embalado
  from brbi_opslgc.da_log_spx_leadtime_all_miles_by_shipment_daily l
  join canal a on a.sid = l.shipment_id
  where l.grass_date between date '2026-04-01' and date '2026-08-31'                 -- PERÍODO
    and crc32(to_utf8(cast(l.shipment_id as varchar))) % 20 = 0                     -- mesma AMOSTRA
  group by 1, 2, 3
),
estacoes as (
  select t.shipment_id, t.station_sequence, t.canal, t.mes,
         e.codigo || case when t.tipo = 2 and t.recebido is not null and t.embalado is null then '(XD)' else '' end
             as codigo
  from trechos t
  join est e on e.id = t.id
  where t.tipo in (2, 3, 7, 12)
     or (t.canal = 'SPX Fulfillment' and e.codigo like 'FBS-%')
),
sem_repetir as (
  select s.*, lag(codigo) over (partition by shipment_id order by station_sequence) as anterior
  from estacoes s
),
caminho as (
  select shipment_id, max(canal) as canal, max(mes) as mes,
         array_join(array_agg(codigo order by station_sequence), '>') as path
  from sem_repetir
  where anterior is null or anterior <> codigo
  group by 1
),
por_caminho as (
  select mes as period_start, canal, path, count(*) as n,
         day_of_month(date_add('day', -1, date_add('month', 1, date(mes)))) as dias
  from caminho
  group by 1, 2, 3
)
select period_start, canal,
       split_part(path, '>', 1) as origin,
       element_at(split(path, '>'), -1) as destination,
       path,
       n * 20 as pedidos_mes,
       n * 20.0 / dias as forecast_ado
from por_caminho
where n >= 15
union all
select period_start, canal, 'OUTROS', 'OUTROS', 'OUTROS (caminhos com menos de 15 pedidos na amostra)',
       sum(n) * 20, sum(n) * 20.0 / max(dias)
from por_caminho
where n < 15
group by 1, 2
order by 1, 6 desc
