"""
PROJETO: Resiliência Energética no Nordeste (ANEEL 2025)
ARQUIVO: src/visualize.py
DESCRIÇÃO: Lê as views analíticas e a tabela ranking_icr_conjuntos no PostgreSQL
           e gera quatro visualizações executivas em alta resolução (300 DPI)
           na pasta reports/figures/ para suporte à decisão de siting e
           documentação do portfólio.
"""

import os
from pathlib import Path
from urllib.parse import quote_plus

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import seaborn as sns
from dotenv import load_dotenv
from sqlalchemy import create_engine


def get_engine():
    """Cria a ligação SQLAlchemy a partir das variáveis do ficheiro .env."""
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
    )

    if not password:
        raise ValueError("Palavra-passe não encontrada no ficheiro .env.")

    encoded_pwd = quote_plus(password)
    conn_str = f"postgresql+psycopg2://{user}:{encoded_pwd}@{host}:{port}/{dbname}"
    return create_engine(conn_str)


def configure_style():
    """Define o estilo visual limpo e padronizado para os gráficos."""
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "#F8FAFC",
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.8,
            "grid.color": "#E2E8F0",
            "grid.linestyle": "--",
            "grid.linewidth": 0.6,
            "font.family": "sans-serif",
            "axes.titleweight": "bold",
            "axes.titlesize": 13,
            "axes.labelsize": 10.5,
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
        }
    )


def plot_benchmarking_distribuidoras(engine, figures_dir: Path):
    """Gráfico 1: Dumbbell plot comparando P50, P90 e P99 por distribuidora."""
    query = """
        SELECT sig_agente, total_ocorrencias, p50_h, p90_h, p99_h
        FROM aneel_analytics.vw_resiliencia_distribuidoras
        ORDER BY p90_h DESC, p99_h DESC
    """
    df = pd.read_sql(query, engine)

    fig, ax = plt.subplots(figsize=(11, 6.2))
    y_pos = np.arange(len(df))

    for idx, row in df.iterrows():
        ax.plot(
            [row["p50_h"], row["p90_h"]],
            [idx, idx],
            color="#94A3B8",
            linewidth=2.4,
            zorder=2,
        )
        ax.plot(
            [row["p90_h"], row["p99_h"]],
            [idx, idx],
            color="#FCA5A5",
            linewidth=2.0,
            linestyle="-",
            zorder=2,
        )

    ax.scatter(
        df["p50_h"], y_pos, color="#0284C7", s=85, label="P50 (Mediana)", zorder=4
    )
    ax.scatter(
        df["p90_h"], y_pos, color="#D97706", s=95, label="P90 (SLA 90%)", zorder=4
    )
    ax.scatter(
        df["p99_h"], y_pos, color="#DC2626", s=95, label="P99 (Cauda Extrema)", zorder=4
    )

    for idx, row in df.iterrows():
        ax.text(
            row["p50_h"],
            idx + 0.22,
            f"{row['p50_h']:.1f}h",
            ha="center",
            va="bottom",
            fontsize=8.2,
            color="#0369A1",
            fontweight="bold",
        )
        ax.text(
            row["p90_h"],
            idx + 0.22,
            f"{row['p90_h']:.1f}h",
            ha="center",
            va="bottom",
            fontsize=8.2,
            color="#B45309",
            fontweight="bold",
        )
        ax.text(
            row["p99_h"] + 0.8,
            idx,
            f"{row['p99_h']:.1f}h",
            ha="left",
            va="center",
            fontsize=8.5,
            color="#B91C1C",
            fontweight="bold",
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels(df["sig_agente"], fontweight="bold")
    ax.set_xlim(0, df["p99_h"].max() * 1.13)
    ax.set_xlabel("Duração da Interrupção Não Programada (Horas)")
    ax.set_title(
        "Benchmarking de Resiliência por Distribuidora no Nordeste (ANEEL 2025)\n"
        "Assimetria entre Mediana (P50), SLA Operacional (P90) e Cauda Extrema (P99)",
        loc="left",
        pad=14,
    )
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1")
    ax.grid(axis="y", visible=False)

    plt.tight_layout()
    out_path = figures_dir / "01_benchmarking_distribuidoras.png"
    plt.savefig(out_path, dpi=300)
    plt.close(fig)
    print(f"Gráfico gerado: {out_path}")


def plot_sazonalidade_mensal(engine, figures_dir: Path):
    """Gráfico 2: Sazonalidade mensal (CHI Total vs. P90) em Média e Alta Tensão."""
    query = """
        SELECT
            EXTRACT(MONTH FROM dat_inicio_interrupcao)::int AS mes,
            COUNT(*) AS total_ocorrencias,
            ROUND(SUM(COALESCE(num_unidade_consumidora, 0) * duracao_horas)::numeric, 0) AS chi_total,
            ROUND(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY duracao_horas)::numeric, 2) AS p90_h
        FROM aneel_analytics.interrupcoes_ne_tratadas
        WHERE dsc_tipo_interrupcao = 'Não Programada'
          AND num_nivel_tensao >= 1000
        GROUP BY mes
        ORDER BY mes ASC
    """
    df = pd.read_sql(query, engine)
    meses_labels = [
        "Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
        "Jul", "Ago", "Set", "Out", "Nov", "Dez"
    ]
    df["mes_nome"] = df["mes"].apply(lambda m: meses_labels[m - 1])
    df["chi_milhoes"] = df["chi_total"] / 1e6

    fig, ax1 = plt.subplots(figsize=(11, 5.8))

    bar_colors = [
        "#DC2626" if m == 1 else ("#0D9488" if m == 8 else "#3B82F6")
        for m in df["mes"]
    ]
    bars = ax1.bar(
        df["mes_nome"],
        df["chi_milhoes"],
        color=bar_colors,
        alpha=0.85,
        width=0.62,
        label="CHI Total (Milhões de Consumidores-Hora)",
        zorder=2,
    )

    ax1.set_ylabel("Impacto Sistémico - CHI Total (Milhões)", color="#1E3A8A", fontweight="bold")
    ax1.tick_params(axis="y", labelcolor="#1E3A8A")
    ax1.set_ylim(0, df["chi_milhoes"].max() * 1.22)
    ax1.grid(axis="x", visible=False)

    for bar, val in zip(bars, df["chi_milhoes"]):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            val + 1.8,
            f"{val:.1f}M",
            ha="center",
            va="bottom",
            fontsize=8.2,
            color="#1E293B",
            fontweight="bold",
        )

    ax2 = ax1.twinx()
    ax2.plot(
        df["mes_nome"],
        df["p90_h"],
        color="#D97706",
        marker="o",
        linewidth=2.5,
        markersize=7,
        label="Tempo de Recomposição P90 (Horas)",
        zorder=4,
    )
    ax2.set_ylabel("Duração P90 (Horas)", color="#B45309", fontweight="bold")
    ax2.tick_params(axis="y", labelcolor="#B45309")
    ax2.set_ylim(0, df["p90_h"].max() * 1.25)
    ax2.grid(visible=False)

    for idx, row in df.iterrows():
        ax2.text(
            idx,
            row["p90_h"] + 0.75,
            f"{row['p90_h']:.1f}h",
            ha="center",
            va="bottom",
            fontsize=8.3,
            color="#B45309",
            fontweight="bold",
        )

    ax1.set_title(
        "Sazonalidade Mensal em Média e Alta Tensão (>= 1 kV) — Nordeste 2025\n"
        "Pico Crítico em Janeiro (112,6M CHI | P90 22,8h) vs. Janela Estável em Agosto (34,8M CHI | P90 12,7h)",
        loc="left",
        pad=14,
    )

    lines_1, labels_1 = ax1.get_legend_handles_labels()
    lines_2, labels_2 = ax2.get_legend_handles_labels()
    ax1.legend(
        lines_1 + lines_2,
        labels_1 + labels_2,
        loc="upper right",
        frameon=True,
        facecolor="white",
        edgecolor="#CBD5E1",
    )

    plt.tight_layout()
    out_path = figures_dir / "02_sazonalidade_mensal_mt_at.png"
    plt.savefig(out_path, dpi=300)
    plt.close(fig)
    print(f"Gráfico gerado: {out_path}")


def plot_curva_horaria(engine, figures_dir: Path):
    """Gráfico 3: Perfil horário de ocorrências e tempo P90 (Média e Alta Tensão)."""
    query = """
        SELECT hora_dia, total_ocorrencias, chi_total, p50_h, p90_h, p99_h
        FROM aneel_analytics.vw_curva_horaria_mt_at
        ORDER BY hora_dia ASC
    """
    df = pd.read_sql(query, engine)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7.2), sharex=True)

    ax1.fill_between(df["hora_dia"], df["total_ocorrencias"] / 1000.0, color="#3B82F6", alpha=0.22)
    ax1.plot(
        df["hora_dia"],
        df["total_ocorrencias"] / 1000.0,
        color="#1D4ED8",
        marker="o",
        linewidth=2.3,
        markersize=5.5,
    )
    ax1.axvspan(7, 18, color="#FEF3C7", alpha=0.45, label="Janela Comercial/Operacional (07h–18h)")
    ax1.annotate(
        "Pico de Volume: 08h\n(82,5 mil ocorrências)",
        xy=(8, 82.452),
        xytext=(10.5, 78),
        arrowprops=dict(arrowstyle="->", color="#1E3A8A", lw=1.2),
        fontsize=9,
        fontweight="bold",
        color="#1E3A8A",
    )
    ax1.set_ylabel("Ocorrências (Milhares)")
    ax1.set_ylim(0, 96)
    ax1.set_title(
        "Perfil Horário de Risco em Média e Alta Tensão (>= 1 kV) — Nordeste 2025\n"
        "Volume de Falhas vs. Degradação do Tempo de Recomposição (P90)",
        loc="left",
        pad=12,
    )
    ax1.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1")

    ax2.plot(
        df["hora_dia"],
        df["p90_h"],
        color="#D97706",
        marker="s",
        linewidth=2.4,
        markersize=5.5,
        label="Tempo P90 (Horas)",
    )
    ax2.axhline(20.0, color="#DC2626", linestyle="--", linewidth=1.3, label="Patamar Crítico (20h)")
    ax2.axvspan(11, 18, color="#FEE2E2", alpha=0.45, label="Faixa de Cauda Longa (11h–18h | P90 > 20h)")
    ax2.annotate(
        "Máximo P90: 12h (20,6h)",
        xy=(12, 20.61),
        xytext=(5.2, 21.8),
        arrowprops=dict(arrowstyle="->", color="#B45309", lw=1.2),
        fontsize=9,
        fontweight="bold",
        color="#B45309",
    )
    ax2.set_ylabel("Duração P90 (Horas)")
    ax2.set_xlabel("Hora de Início da Interrupção (00h às 23h)")
    ax2.set_xticks(range(0, 24))
    ax2.set_xticklabels([f"{h:02d}h" for h in range(0, 24)])
    ax2.set_ylim(6, 25)
    ax2.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1")

    plt.tight_layout()
    out_path = figures_dir / "03_curva_horaria_mt_at.png"
    plt.savefig(out_path, dpi=300)
    plt.close(fig)
    print(f"Gráfico gerado: {out_path}")


def plot_matriz_siting(engine, figures_dir: Path):
    """Gráfico 4: Matriz de Siting (Porte do Conjunto vs. P90 colorido pelo ICR)."""
    query = """
        SELECT
            ranking_geral,
            sig_agente,
            ide_conjunto_unidade_consumidora,
            tier_siting,
            icr_score,
            media_consumidores_ativos,
            taxa_falhas_por_mil_uc,
            p90_h
        FROM aneel_analytics.ranking_icr_conjuntos
    """
    df = pd.read_sql(query, engine)

    fig, ax = plt.subplots(figsize=(11.5, 6.5))

    scatter = ax.scatter(
        df["media_consumidores_ativos"],
        df["p90_h"],
        c=df["icr_score"],
        cmap="viridis",
        s=55,
        alpha=0.82,
        edgecolors="#1E293B",
        linewidths=0.4,
        zorder=3,
    )

    cbar = plt.colorbar(scatter, ax=ax, pad=0.02)
    cbar.set_label("Índice Composto de Resiliência (ICR: 0–100)", fontweight="bold")

    destaques = [
        ("COSERN", 14079, (12, -14)),
        ("SULGIPE", 15602, (12, -6)),
        ("NEOENERGIA PE", 14147, (12, 8)),
        ("ENEL CE", 15504, (12, -12)),
        ("COELBA", 16355, (-95, 10)),
    ]

    for agente, conj_id, offset in destaques:
        sub = df[
            (df["sig_agente"] == agente)
            & (df["ide_conjunto_unidade_consumidora"] == conj_id)
        ]
        if not sub.empty:
            row = sub.iloc[0]
            ax.scatter(
                row["media_consumidores_ativos"],
                row["p90_h"],
                s=140,
                facecolors="none",
                edgecolors="#DC2626",
                linewidths=2.0,
                zorder=5,
            )
            ax.annotate(
                f"#{int(row['ranking_geral'])} {agente} ({conj_id})\n"
                f"ICR: {row['icr_score']:.1f} | P90: {row['p90_h']:.1f}h",
                xy=(row["media_consumidores_ativos"], row["p90_h"]),
                xytext=offset,
                textcoords="offset points",
                fontsize=8.3,
                fontweight="bold",
                color="#0F172A",
                bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#DC2626", alpha=0.92),
                arrowprops=dict(arrowstyle="->", color="#DC2626", lw=1.1),
                zorder=6,
            )

    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(mticker.StrMethodFormatter("{x:,.0f}"))
    ax.axhline(10.0, color="#0D9488", linestyle="--", linewidth=1.2, label="Meta SLA Referência (P90 = 10h)")
    ax.set_xlabel("Porte do Conjunto Elétrico — Média de Consumidores Ativos (Escala Log)")
    ax.set_ylabel("Tempo de Recomposição P90 (Horas)")
    ax.set_title(
        "Matriz de Siting para Infraestruturas Críticas — 640 Conjuntos Avaliados (Nordeste 2025)\n"
        "Relação entre Escala da Rede, Velocidade de Recomposição (P90) e Índice Composto de Resiliência (ICR)",
        loc="left",
        pad=14,
    )
    ax.legend(loc="upper left", frameon=True, facecolor="white", edgecolor="#CBD5E1")

    plt.tight_layout()
    out_path = figures_dir / "04_matriz_siting_conjuntos.png"
    plt.savefig(out_path, dpi=300)
    plt.close(fig)
    print(f"Gráfico gerado: {out_path}")


def main():
    configure_style()
    project_root = Path(__file__).resolve().parents[1]
    figures_dir = project_root / "reports" / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    engine = get_engine()

    plot_benchmarking_distribuidoras(engine, figures_dir)
    plot_sazonalidade_mensal(engine, figures_dir)
    plot_curva_horaria(engine, figures_dir)
    plot_matriz_siting(engine, figures_dir)

    print("\nTodos os gráficos foram gerados com sucesso em reports/figures/.")


if __name__ == "__main__":
    main()
