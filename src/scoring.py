"""
PROJETO: Resiliência Energética no Nordeste (ANEEL 2025)
ARQUIVO: src/scoring.py
DESCRIÇÃO: Lê a view aneel_analytics.vw_ranking_conjuntos_ne no PostgreSQL,
           calcula o Índice Composto de Resiliência (ICR, 0 a 100) para
           siting de infraestruturas críticas e persiste o ranking final
           no banco de dados e em CSV.
"""

import os
from pathlib import Path
from urllib.parse import quote_plus

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine


def get_engine():
    """Cria a conexão SQLAlchemy a partir das variáveis do arquivo .env."""
    project_root = Path(__file__).resolve().parents[1]
    load_dotenv(project_root / ".env")

    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return create_engine(database_url)

    host = os.getenv("DB_HOST") or os.getenv("POSTGRES_HOST") or "localhost"
    port = os.getenv("DB_PORT") or os.getenv("POSTGRES_PORT") or "5432"
    dbname = os.getenv("DB_NAME") or os.getenv("POSTGRES_DB") or "postgres"
    user = os.getenv("DB_USER") or os.getenv("POSTGRES_USER") or "postgres"
    password = (
            os.getenv("DB_PASSWORD")
            or os.getenv("DB_PASS")
            or os.getenv("POSTGRES_PASSWORD")
            or os.getenv("PGPASSWORD")
            or ""
    )

    encoded_pwd = quote_plus(password)
    conn_str = f"postgresql+psycopg2://{user}:{encoded_pwd}@{host}:{port}/{dbname}"
    return create_engine(conn_str)


def robust_minmax_score(series: pd.Series, invert: bool = True) -> pd.Series:
    """
    Normaliza uma série numérica para a escala [0, 100] utilizando winsorização
    nos percentis P01 e P99 para evitar distorção por outliers extremos.
    """
    s = series.astype(float)
    low = s.quantile(0.01)
    high = s.quantile(0.99)

    if np.isclose(high, low):
        return pd.Series(50.0, index=s.index)

    clipped = s.clip(lower=low, upper=high)
    scaled = (clipped - low) / (high - low)

    if invert:
        scaled = 1.0 - scaled

    return (scaled * 100.0).round(2)


def classify_tier(score: float) -> str:
    """Classifica o conjunto elétrico conforme o Índice Composto de Resiliência."""
    if score >= 75.0:
        return "Tier 1 - Candidato Prioritário"
    if score >= 55.0:
        return "Tier 2 - Viável com Redundância"
    return "Tier 3 - Risco Elevado"


def main():
    project_root = Path(__file__).resolve().parents[1]
    reports_dir = project_root / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    engine = get_engine()

    query = """
        SELECT sig_agente, \
               ide_conjunto_unidade_consumidora, \
               total_ocorrencias, \
               media_consumidores_ativos, \
               p50_h, \
               p90_h, \
               p99_h
        FROM aneel_analytics.vw_ranking_conjuntos_ne \
        """
    df = pd.read_sql(query, engine)

    if df.empty:
        raise ValueError("A view aneel_analytics.vw_ranking_conjuntos_ne não retornou registros.")

    # Evita divisão por zero em conjuntos sem base de consumidores informada
    df = df[df["media_consumidores_ativos"] > 0].copy()

    # Indicadores derivados
    df["taxa_falhas_por_mil_uc"] = (
        (df["total_ocorrencias"] / df["media_consumidores_ativos"]) * 1000.0
    ).round(2)
    df["log_porte_uc"] = np.log1p(df["media_consumidores_ativos"])

    # Sub-scores normalizados (0 a 100)
    df["score_p90"] = robust_minmax_score(df["p90_h"], invert=True)
    df["score_p99"] = robust_minmax_score(df["p99_h"], invert=True)
    df["score_p50"] = robust_minmax_score(df["p50_h"], invert=True)
    df["score_frequencia"] = robust_minmax_score(df["taxa_falhas_por_mil_uc"], invert=True)
    df["score_porte"] = robust_minmax_score(df["log_porte_uc"], invert=False)

    # Índice Composto de Resiliência (ICR)
    # Pesos: 35% P90 | 25% P99 | 20% Taxa de Falhas | 10% P50 | 10% Porte da Rede
    df["icr_score"] = (
        0.35 * df["score_p90"]
        + 0.25 * df["score_p99"]
        + 0.20 * df["score_frequencia"]
        + 0.10 * df["score_p50"]
        + 0.10 * df["score_porte"]
    ).round(2)

    df = df.sort_values(by=["icr_score", "p90_h"], ascending=[False, True]).reset_index(drop=True)
    df["ranking_geral"] = df.index + 1
    df["tier_siting"] = df["icr_score"].apply(classify_tier)

    colunas_finais = [
        "ranking_geral",
        "sig_agente",
        "ide_conjunto_unidade_consumidora",
        "tier_siting",
        "icr_score",
        "total_ocorrencias",
        "media_consumidores_ativos",
        "taxa_falhas_por_mil_uc",
        "p50_h",
        "p90_h",
        "p99_h",
        "score_p90",
        "score_p99",
        "score_frequencia",
        "score_p50",
        "score_porte",
    ]
    df_final = df[colunas_finais]

    # Persistência no PostgreSQL
    df_final.to_sql(
        name="ranking_icr_conjuntos",
        con=engine,
        schema="aneel_analytics",
        if_exists="replace",
        index=False,
    )

    # Exportação para CSV na pasta reports/
    csv_path = reports_dir / "ranking_icr_conjuntos.csv"
    df_final.to_csv(csv_path, sep=";", index=False, encoding="utf-8-sig")

    print(f"Total de conjuntos avaliados: {len(df_final)}")
    print(f"Tabela salva: aneel_analytics.ranking_icr_conjuntos")
    print(f"Arquivo exportado: {csv_path}\n")

    print("=== TOP 15 CONJUNTOS MAIS RESILIENTES DO NORDESTE (ICR) ===")
    cols_resumo = [
        "ranking_geral",
        "sig_agente",
        "ide_conjunto_unidade_consumidora",
        "icr_score",
        "tier_siting",
        "media_consumidores_ativos",
        "taxa_falhas_por_mil_uc",
        "p90_h",
        "p99_h",
    ]
    print(df_final[cols_resumo].head(15).to_string(index=False))

    print("\n=== MELHOR CONJUNTO POR DISTRIBUIDORA ===")
    top_por_agente = (
        df_final.sort_values(by=["sig_agente", "icr_score"], ascending=[True, False])
        .groupby("sig_agente", as_index=False)
        .first()
        .sort_values(by="icr_score", ascending=False)
    )
    print(top_por_agente[cols_resumo].to_string(index=False))


if __name__ == "__main__":
    main()
