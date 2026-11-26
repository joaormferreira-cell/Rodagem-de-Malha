-- Tempo REAL dentro de cada estação (SOC, FMH, HUB e XPT), por mês, de JANEIRO/2026 até ontem.
-- Para que serve:
--   1. comparar o tempo real de cada SOC com a meta [T] dele (4.0 recebido → embalado, 4.2 embalado → saída);
--   2. ver quando cada SOC novo começou (1º mês com volume) e como o tempo dele caiu mês a mês (curva de ramp-up),
--      para a regra de SOC sem meta própria.
-- Rodar no Data Studio (https://datasuite.shopee.io/studio), motor Presto.
-- Depois: baixar o resultado em CSV (todos os resultados) e salvar como  dados_reais\tempo_real_estacoes.csv
--     Se ainda der falta de memória: rode em partes (troque as datas da linha PERÍODO, ex.: jan–jun e jul–nov) e
--     salve como tempo_real_estacoes_1.csv, tempo_real_estacoes_2.csv... (a ferramenta junta os arquivos).
--
-- AMOSTRA: usa 5% dos pacotes (sempre os mesmos: escolhidos pelo número do pacote), senão passa do limite de
-- memória do Data Studio. Para tempo médio por estação é mais que suficiente. pacotes = estimativa do total (× 20).
--
-- Regra igual à do By Step:
--   recebido → embalado = packed − received;
--   embalado → saída    = saída − packed, saída = handover para o transporte ou, se não tiver, a saída para a
--                         próxima estação (como a linha 'out' da By Step);
--   recebido → saída    = saída (ou entrega, no HUB/XPT) − received, com ou sem packed.
--   Pacote recebido e nunca embalado no SOC = passou de transbordo (XD).
-- Tempos fora de 0 a 240h não entram na média. grass_date = dia da 1ª tentativa de entrega.

with est as (
  select cast(station_id as varchar) as id, max(station_code) as codigo
  from dev_brbi_opslgc.joao_malha_station_names
  group by 1
),
base as (
  select shipment_id, station_sequence,
         max(cast(date_trunc('month', grass_date) as varchar)) as mes,
         max(cast(actual_station_id as varchar)) as id,
         max(try_cast(actual_station_type as integer)) as tipo,
         min(try_cast(received_datetime as timestamp)) as recebido,
         min(try_cast(packed_datetime as timestamp)) as embalado,
         min(try_cast(transporting_handover_datetime as timestamp)) as handover,
         min(try_cast(delivering_datetime as timestamp)) as entrega,
         min(try_cast(previous_transporting_datetime as timestamp)) as saiu_da_anterior
  from brbi_opslgc.da_log_spx_leadtime_all_miles_by_shipment_daily
  where grass_date between date '2026-01-01' and current_date - interval '1' day   -- PERÍODO
    and crc32(to_utf8(cast(shipment_id as varchar))) % 20 = 0                     -- AMOSTRA de 5%
  group by 1, 2
),
com_saida as (
  select b.*,
         lead(saiu_da_anterior) over (partition by shipment_id order by station_sequence) as saiu_para_proxima
  from base b
),
horas as (
  select mes, id, tipo, embalado,
         date_diff('second', recebido, embalado) / 3600.0 as h_rec_emb,
         date_diff('second', embalado, coalesce(handover, saiu_para_proxima)) / 3600.0 as h_emb_saida,
         date_diff('second', recebido, coalesce(handover, saiu_para_proxima, entrega)) / 3600.0 as h_rec_saida
  from com_saida
  where tipo in (2, 3, 7, 12) and recebido is not null
)
select e.codigo as estacao,
       case tipo when 2 then 'SOC' when 3 then 'HUB' when 7 then 'FMH' when 12 then 'XPT' end as tipo,
       mes,
       count(*) * 20 as pacotes,
       count(embalado) * 20 as pacotes_embalados,
       count(*) as pacotes_na_amostra,
       round(avg(case when h_rec_emb between 0 and 240 then h_rec_emb end), 2) as recebido_embalado_h,
       round(avg(case when h_emb_saida between 0 and 240 then h_emb_saida end), 2) as embalado_saida_h,
       round(avg(case when h_rec_saida between 0 and 240 then h_rec_saida end), 2) as recebido_saida_h,
       round(approx_percentile(case when h_rec_saida between 0 and 240 then h_rec_saida end, 0.5), 2)
           as recebido_saida_mediana_h
from horas
join est e on e.id = horas.id
group by 1, 2, 3
having count(*) >= 30
order by 1, 3
