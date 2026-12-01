-- 2. Ranking granular por conjunto elétrico com corte estatístico dinâmico (P25)
DROP VIEW IF EXISTS aneel_analytics.vw_ranking_conjuntos_ne;

CREATE VIEW aneel_analytics.vw_ranking_conjuntos_ne AS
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
WHERE m.total_ocorrencias >= c.p25_ocorrencias;