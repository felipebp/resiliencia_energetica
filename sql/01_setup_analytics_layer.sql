-- ============================================================================
-- PROJETO: Resiliência Energética no Nordeste (ANEEL 2025)
-- ARQUIVO: sql/01_setup_analytics_layer.sql
-- DESCRIÇÃO: Criação do schema analítico, materialização da tabela tratada
--            a partir da camada raw e criação de índices de performance.
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS aneel_analytics;

-- Materializa a base tratada filtrando apenas registros válidos (duração > 0)
-- Nota: Ajuste os nomes das colunas de data caso o CSV bruto utilize dat_fim_interrupcao.
CREATE TABLE IF NOT EXISTS aneel_analytics.interrupcoes_ne_tratadas AS
SELECT
    sig_agente,
    ide_conjunto_unidade_consumidora,
    num_consumidor_conjunto,
    num_unidade_consumidora,
    num_nivel_tensao,
    dsc_tipo_interrupcao,
    fat_gerador_interrupcao,
    dat_inicio_interrupcao,
    dat_fim_interrupcao,
    EXTRACT(EPOCH FROM (dat_fim_interrupcao - dat_inicio_interrupcao)) / 3600.0 AS duracao_horas
FROM raw.interrupcoes_ne
WHERE dat_inicio_interrupcao IS NOT NULL
  AND dat_fim_interrupcao IS NOT NULL
  AND dat_fim_interrupcao > dat_inicio_interrupcao;

-- Índices para acelerar agregações por tipo, concessionária, conjunto, tensão e data
CREATE INDEX IF NOT EXISTS idx_tratadas_tipo_agente
    ON aneel_analytics.interrupcoes_ne_tratadas (dsc_tipo_interrupcao, sig_agente);

CREATE INDEX IF NOT EXISTS idx_tratadas_conjunto
    ON aneel_analytics.interrupcoes_ne_tratadas (ide_conjunto_unidade_consumidora);

CREATE INDEX IF NOT EXISTS idx_tratadas_nivel_tensao
    ON aneel_analytics.interrupcoes_ne_tratadas (num_nivel_tensao);

CREATE INDEX IF NOT EXISTS idx_tratadas_dat_inicio
    ON aneel_analytics.interrupcoes_ne_tratadas (dat_inicio_interrupcao);
