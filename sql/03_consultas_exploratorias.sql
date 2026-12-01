-- ============================================================================
-- PROJETO: Resiliência Energética no Nordeste (ANEEL 2025)
-- ARQUIVO: sql/03_consultas_exploratorias.sql
-- DESCRIÇÃO: Consultas analíticas para validação de métricas e suporte à
--            tomada de decisão de siting para infraestruturas críticas.
-- ============================================================================

-- 1. Ranking estadual/concessionária ordenado por P90 e P99
SELECT *
FROM aneel_analytics.vw_resiliencia_distribuidoras
ORDER BY p90_h ASC, p99_h ASC;

-- 2. Top 20 conjuntos elétricos mais resilientes (corte >= P25 ocorrências)
SELECT *
FROM aneel_analytics.vw_ranking_conjuntos_ne
ORDER BY p90_h ASC, p99_h ASC
LIMIT 20;

-- 3. Comparativo entre Alta Tensão (>= 69 kV) e Média Tensão (1-69 kV)
SELECT *
FROM aneel_analytics.vw_perfil_tensao_ne
WHERE classe_tensao IN ('Alta Tensão (>= 69 kV)', 'Média Tensão (1 kV a 69 kV)')
ORDER BY sig_agente ASC, classe_tensao ASC;

-- 4. Consolidação regional da sazonalidade mensal (Média e Alta Tensão)
SELECT
    EXTRACT(MONTH FROM dat_inicio_interrupcao)::int AS mes,
    COUNT(*) AS total_ocorrencias,
    ROUND(SUM(COALESCE(num_unidade_consumidora, 0) * duracao_horas)::numeric, 0) AS chi_total,
    ROUND(PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p50_h,
    ROUND(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p90_h
FROM aneel_analytics.interrupcoes_ne_tratadas
WHERE dsc_tipo_interrupcao = 'Não Programada'
  AND num_nivel_tensao >= 1000
GROUP BY mes
ORDER BY mes ASC;

-- 5. Perfil horário de ocorrências e cauda de restabelecimento (Média e Alta Tensão)
SELECT *
FROM aneel_analytics.vw_curva_horaria_mt_at
ORDER BY hora_dia ASC;
