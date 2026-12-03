-- =============================================================================
-- PROJETO: Resiliência Energética no Nordeste (ANEEL 2025)
-- ARQUIVO: sql/02_views_analiticas.sql
-- DESCRIÇÃO: Consolidação das 5 Materialized Views analíticas pré-computadas
--            em disco para leitura instantânea no Streamlit e no scoring.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Benchmarking geral por concessionária (Nordeste)
-- -----------------------------------------------------------------------------
DROP VIEW IF EXISTS aneel_analytics.vw_resiliencia_distribuidoras CASCADE;
DROP MATERIALIZED VIEW IF EXISTS aneel_analytics.vw_resiliencia_distribuidoras CASCADE;

CREATE MATERIALIZED VIEW aneel_analytics.vw_resiliencia_distribuidoras AS
SELECT
    sig_agente,
    COUNT(*) AS total_ocorrencias,
    ROUND(PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p50_h,
    ROUND(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p90_h,
    ROUND(PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p99_h,
    ROUND(MAX(duracao_horas)::numeric, 2) AS max_h
FROM aneel_analytics.interrupcoes_ne_tratadas
WHERE dsc_tipo_interrupcao = 'Não Programada'
GROUP BY sig_agente
WITH DATA;

CREATE UNIQUE INDEX idx_mv_resiliencia_dist_pk
    ON aneel_analytics.vw_resiliencia_distribuidoras (sig_agente);

ANALYZE aneel_analytics.vw_resiliencia_distribuidoras;


-- -----------------------------------------------------------------------------
-- 2. Ranking granular por conjunto elétrico com corte estatístico dinâmico (P25)
-- -----------------------------------------------------------------------------
DROP VIEW IF EXISTS aneel_analytics.vw_ranking_conjuntos_ne CASCADE;
DROP MATERIALIZED VIEW IF EXISTS aneel_analytics.vw_ranking_conjuntos_ne CASCADE;

CREATE MATERIALIZED VIEW aneel_analytics.vw_ranking_conjuntos_ne AS
WITH metricas_conjuntos AS (
    SELECT
        sig_agente,
        ide_conjunto_unidade_consumidora,
        COUNT(*) AS total_ocorrencias,
        ROUND(AVG(num_consumidor_conjunto)::numeric, 0) AS media_consumidores_ativos,
        ROUND(PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p50_h,
        ROUND(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p90_h,
        ROUND(PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p99_h
    FROM aneel_analytics.interrupcoes_ne_tratadas
    WHERE dsc_tipo_interrupcao = 'Não Programada'
      AND ide_conjunto_unidade_consumidora IS NOT NULL
    GROUP BY sig_agente, ide_conjunto_unidade_consumidora
),
corte_estatistico AS (
    SELECT PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY total_ocorrencias) AS p25_ocorrencias
    FROM metricas_conjuntos
)
SELECT
    m.sig_agente,
    m.ide_conjunto_unidade_consumidora,
    m.total_ocorrencias,
    ROUND(c.p25_ocorrencias::numeric, 0) AS corte_minimo_p25,
    m.media_consumidores_ativos,
    m.p50_h,
    m.p90_h,
    m.p99_h
FROM metricas_conjuntos m
CROSS JOIN corte_estatistico c
WHERE m.total_ocorrencias >= c.p25_ocorrencias
WITH DATA;

CREATE UNIQUE INDEX idx_mv_ranking_conjuntos_pk
    ON aneel_analytics.vw_ranking_conjuntos_ne (sig_agente, ide_conjunto_unidade_consumidora);

ANALYZE aneel_analytics.vw_ranking_conjuntos_ne;


-- -----------------------------------------------------------------------------
-- 3. Perfil por classe de tensão (Alta, Média e Baixa Tensão)
-- -----------------------------------------------------------------------------
DROP VIEW IF EXISTS aneel_analytics.vw_perfil_tensao_ne CASCADE;
DROP MATERIALIZED VIEW IF EXISTS aneel_analytics.vw_perfil_tensao_ne CASCADE;

CREATE MATERIALIZED VIEW aneel_analytics.vw_perfil_tensao_ne AS
SELECT
    sig_agente,
    classe_tensao,
    COUNT(*) AS total_ocorrencias,
    ROUND(SUM(COALESCE(num_unidade_consumidora, 0) * duracao_horas)::numeric, 2) AS chi_total,
    ROUND(PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p50_h,
    ROUND(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p90_h,
    ROUND(PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p99_h
FROM aneel_analytics.interrupcoes_ne_tratadas
WHERE dsc_tipo_interrupcao = 'Não Programada'
GROUP BY sig_agente, classe_tensao
WITH DATA;

CREATE UNIQUE INDEX idx_mv_perfil_tensao_pk
    ON aneel_analytics.vw_perfil_tensao_ne (sig_agente, classe_tensao);

ANALYZE aneel_analytics.vw_perfil_tensao_ne;


-- -----------------------------------------------------------------------------
-- 4. Sazonalidade mensal em Média e Alta Tensão (>= 1 kV)
-- -----------------------------------------------------------------------------
DROP VIEW IF EXISTS aneel_analytics.vw_sazonalidade_mt_at CASCADE;
DROP MATERIALIZED VIEW IF EXISTS aneel_analytics.vw_sazonalidade_mt_at CASCADE;

CREATE MATERIALIZED VIEW aneel_analytics.vw_sazonalidade_mt_at AS
SELECT
    sig_agente,
    EXTRACT(MONTH FROM dat_inicio_interrupcao)::int AS mes,
    COUNT(*) AS total_ocorrencias,
    ROUND(SUM(COALESCE(num_unidade_consumidora, 0) * duracao_horas)::numeric, 2) AS chi_total,
    ROUND(PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p50_h,
    ROUND(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p90_h
FROM aneel_analytics.interrupcoes_ne_tratadas
WHERE dsc_tipo_interrupcao = 'Não Programada'
  AND classe_tensao IN ('Média Tensão', 'Alta Tensão')
  AND dat_inicio_interrupcao IS NOT NULL
GROUP BY sig_agente, EXTRACT(MONTH FROM dat_inicio_interrupcao)::int
WITH DATA;

CREATE UNIQUE INDEX idx_mv_sazonalidade_mt_at_pk
    ON aneel_analytics.vw_sazonalidade_mt_at (sig_agente, mes);

ANALYZE aneel_analytics.vw_sazonalidade_mt_at;


-- -----------------------------------------------------------------------------
-- 5. Curva horária de ocorrências e recomposição (Nordeste MT/AT)
-- -----------------------------------------------------------------------------
DROP VIEW IF EXISTS aneel_analytics.vw_curva_horaria_mt_at CASCADE;
DROP MATERIALIZED VIEW IF EXISTS aneel_analytics.vw_curva_horaria_mt_at CASCADE;

CREATE MATERIALIZED VIEW aneel_analytics.vw_curva_horaria_mt_at AS
SELECT
    EXTRACT(HOUR FROM dat_inicio_interrupcao)::int AS hora_dia,
    COUNT(*) AS total_ocorrencias,
    ROUND(SUM(COALESCE(num_unidade_consumidora, 0) * duracao_horas)::numeric, 2) AS chi_total,
    ROUND(PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p50_h,
    ROUND(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p90_h,
    ROUND(PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p99_h
FROM aneel_analytics.interrupcoes_ne_tratadas
WHERE dsc_tipo_interrupcao = 'Não Programada'
  AND classe_tensao IN ('Média Tensão', 'Alta Tensão')
  AND dat_inicio_interrupcao IS NOT NULL
GROUP BY EXTRACT(HOUR FROM dat_inicio_interrupcao)::int
WITH DATA;

CREATE UNIQUE INDEX idx_mv_curva_horaria_mt_at_pk
    ON aneel_analytics.vw_curva_horaria_mt_at (hora_dia);

ANALYZE aneel_analytics.vw_curva_horaria_mt_at;