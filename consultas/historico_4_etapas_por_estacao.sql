-- Tempo REAL por estação nas 5 etapas que hoje usam a MÉDIA BRASIL do By Step (as "17h" da Rodagem):
--   1. coleta → recebido no 1º FMH/SOC            (M09/M10, por FMH ou SOC que recebe)
--   2. chegou → recebido no HUB e no XPT          (M41/M48, por HUB ou XPT)
--   3. saiu para entrega → 1ª tentativa           (M62/M63, por HUB ou XPT que entrega)
--   4. FBS: pago → saída do FBS                   (M05+M06, por FBS)
-- Mesma amostra de 5% da consulta historico_3 (sempre os mesmos pacotes), de JUL/2026 até ontem: cobre o mês-base
-- da BWT Targets e os 3 meses antes dele (para o check de mês fora do normal).
-- Rodar no Data Studio (https://datasuite.shopee.io/studio), motor Presto.
-- Depois: baixar o resultado em CSV (todos os resultados) e salvar como  dados_reais\tempo_real_etapas.csv
--     Se der falta de memória: rode em partes (troque as datas das duas linhas PERÍODO, ex.: jul–set e out–nov) e
--     salve como tempo_real_etapas_1.csv, tempo_real_etapas_2.csv...
-- Tempos fora de 0 a 240h não entram na média. pacotes = estimativa do total (amostra × 20).

with est as (
  select cast(station_id as varchar) as id, max(station_code) as codigo
  from dev_brbi_opslgc.joao_malha_station_names
  group by 1
),
pedido as (   -- pago e 1ª tentativa de cada pacote (foto mais recente da tabela de pedidos)
  select cast(consignment_no as varchar) as sid,
         max(case when fulfillment_channel_id = 91007 then 'SPX Fulfillment' else 'SPX D2D' end) as canal,
         min(try_cast(parcel_confirmed_datetime as timestamp)) as pago,
         min(try_cast(lm_first_attempt_delivery_datetime as timestamp)) as tentativa
  from sls_mart.dwd_parcel_detail_union_nonsensitive_v2_df_br
  where grass_date = current_date - interval '2' day   -- anteontem: o Data Studio usa o horário da China (+11h), a foto
                                                        -- de ontem pode ainda não existir e as etapas 3 e 4 saem vazias
    and date(try_cast(lm_first_attempt_delivery_datetime as timestamp))
        between date '2026-07-01' and current_date - interval '1' day                -- PERÍODO
    and crc32(to_utf8(cast(consignment_no as varchar))) % 20 = 0                   -- AMOSTRA de 5%
  group by 1
),
base as (
  select cast(shipment_id as varchar) as sid, station_sequence,
         max(cast(date_trunc('month', grass_date) as varchar)) as mes,
         max(cast(actual_station_id as varchar)) as id,
         max(try_cast(actual_station_type as integer)) as tipo,
         min(try_cast(previous_pickup_done_datetime as timestamp)) as coleta,
         min(try_cast(previous_lharrived_datetime as timestamp)) as chegou,
         min(try_cast(received_datetime as timestamp)) as recebido,
         min(try_cast(transporting_handover_datetime as timestamp)) as handover,
         min(try_cast(delivering_datetime as timestamp)) as entrega,
         min(try_cast(previous_transporting_datetime as timestamp)) as saiu_da_anterior
  from brbi_opslgc.da_log_spx_leadtime_all_miles_by_shipment_daily
  where grass_date between date '2026-07-01' and current_date - interval '1' day   -- PERÍODO
    and crc32(to_utf8(cast(shipment_id as varchar))) % 20 = 0                     -- AMOSTRA de 5%
  group by 1, 2
),
seq as (
  select b.*,
         lead(saiu_da_anterior) over (partition by sid order by station_sequence) as saiu_para_proxima,
         min(station_sequence) over (partition by sid) as primeira,
         max(station_sequence) over (partition by sid) as ultima
  from base b
),
etapas as (
  -- 1. coleta → recebido (estação que recebe a coleta: FMH ou SOC)
  select s.mes, s.id, 'coleta_recebido' as etapa,
         date_diff('second', s.coleta, s.recebido) / 3600.0 as h
  from seq s
  where s.tipo in (2, 7) and s.coleta is not null and s.recebido is not null
  union all
  -- 2. chegou → recebido (HUB e XPT)
  select s.mes, s.id, 'chegada_recebido',
         date_diff('second', s.chegou, s.recebido) / 3600.0
  from seq s
  where s.tipo in (3, 12) and s.chegou is not null and s.recebido is not null
  union all
  -- 3. saiu para entrega → 1ª tentativa (última estação, HUB ou XPT)
  select s.mes, s.id, 'entrega_tentativa',
         date_diff('second', s.entrega, p.tentativa) / 3600.0
  from seq s join pedido p on p.sid = s.sid
  where s.tipo in (3, 12) and s.station_sequence = s.ultima and s.entrega is not null
  union all
  -- 4. FBS: pago → saída do FBS (1ª estação dos pedidos Fulfillment)
  select s.mes, s.id, 'fbs_pago_saida',
         date_diff('second', p.pago, coalesce(s.handover, s.saiu_para_proxima)) / 3600.0
  from seq s join pedido p on p.sid = s.sid
  where p.canal = 'SPX Fulfillment' and s.station_sequence = s.primeira
    and p.pago is not null and coalesce(s.handover, s.saiu_para_proxima) is not null
)
select e.codigo as estacao, etapa, mes,
       count(*) * 20 as pacotes,
       count(*) as pacotes_na_amostra,
       round(avg(h), 2) as horas_media,
       round(approx_percentile(h, 0.5), 2) as horas_mediana
from etapas
join est e on e.id = etapas.id
where h between 0 and 240
group by 1, 2, 3
having count(*) >= 30
order by 2, 1, 3
