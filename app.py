"""
PROJETO: Resiliência Energética no Nordeste (ANEEL 2025)
ARQUIVO: app.py
DESCRIÇÃO: Dashboard interativa em Streamlit + Plotly para apresentação
           executiva e suporte à decisão de siting de infraestruturas críticas
           (data centers, hospitais e plantas industriais) no Nordeste.
"""

import os
from pathlib import Path
from urllib.parse import quote_plus

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine


st.set_page_config(
    page_title="Resiliência Energética NE | ANEEL 2025",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        /* Remove o espaço vazio excessivo no topo da barra lateral */
        [data-testid="stSidebarHeader"] {
            height: 2.2rem !important;
            padding: 0.4rem 0.8rem 0 0.8rem !important;
        }
        [data-testid="stSidebarUserContent"] {
            padding-top: 0.25rem !important;
            padding-bottom: 1rem !important;
        }
        /* Compacta o espaçamento vertical entre os filtros da sidebar */
        [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
            gap: 0.42rem !important;
        }
        [data-testid="stSidebar"] label p {
            font-size: 0.85rem !important;
        }
        [data-testid="stSidebar"] .stCheckbox {
            margin-bottom: -0.25rem !important;
        }
        /* Deixa os botões Todas/Limpar compactos e legíveis */
        [data-testid="stSidebar"] button {
            padding: 0.15rem 0.5rem !important;
            min-height: 1.85rem !important;
            font-size: 0.8rem !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_engine():
    """Cria e mantém em cache o pool de conexões SQLAlchemy a partir do .env."""
    project_root = Path(__file__).resolve().parent
    load_dotenv(project_root / ".env")

    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return create_engine(
            database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )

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
        return None

    encoded_pwd = quote_plus(password)
    conn_str = f"postgresql+psycopg2://{user}:{encoded_pwd}@{host}:{port}/{dbname}"
    return create_engine(
        conn_str,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
    )


@st.cache_data(ttl=86400, show_spinner="Carregando indicadores analíticos...")
def load_data():
    """
    Carrega as views analíticas (Materialized Views) e o ranking ICR do PostgreSQL,
    mantendo o resultado em RAM por 24h. Utiliza CSV local como fallback.
    """
    project_root = Path(__file__).resolve().parent
    csv_fallback = project_root / "reports" / "ranking_icr_conjuntos.csv"

    data = {
        "fonte": "PostgreSQL (aneel_analytics)",
        "distribuidoras": pd.DataFrame(),
        "tensao": pd.DataFrame(),
        "sazonalidade": pd.DataFrame(),
        "curva_horaria": pd.DataFrame(),
        "ranking_icr": pd.DataFrame(),
    }

    engine = get_engine()
    if engine is not None:
        try:
            with engine.connect() as conn:
                data["distribuidoras"] = pd.read_sql(
                    """
                    SELECT sig_agente, total_ocorrencias, p50_h, p90_h, p99_h, max_h
                    FROM aneel_analytics.vw_resiliencia_distribuidoras
                    ORDER BY p90_h ASC, p99_h ASC
                    """,
                    conn,
                )
                data["tensao"] = pd.read_sql(
                    """
                    SELECT sig_agente, classe_tensao, total_ocorrencias, chi_total, p50_h, p90_h, p99_h
                    FROM aneel_analytics.vw_perfil_tensao_ne
                    ORDER BY sig_agente ASC, classe_tensao ASC
                    """,
                    conn,
                )
                data["sazonalidade"] = pd.read_sql(
                    """
                    SELECT sig_agente, mes, total_ocorrencias, chi_total, p50_h, p90_h
                    FROM aneel_analytics.vw_sazonalidade_mt_at
                    ORDER BY mes ASC, sig_agente ASC
                    """,
                    conn,
                )
                data["curva_horaria"] = pd.read_sql(
                    """
                    SELECT hora_dia, total_ocorrencias, chi_total, p50_h, p90_h, p99_h
                    FROM aneel_analytics.vw_curva_horaria_mt_at
                    ORDER BY hora_dia ASC
                    """,
                    conn,
                )
                data["ranking_icr"] = pd.read_sql(
                    """
                    SELECT *
                    FROM aneel_analytics.ranking_icr_conjuntos
                    ORDER BY ranking_geral ASC
                    """,
                    conn,
                )
            return data
        except Exception:
            pass

    if csv_fallback.exists():
        data["fonte"] = "CSV Local (reports/ranking_icr_conjuntos.csv)"
        data["ranking_icr"] = pd.read_csv(csv_fallback, sep=";")

    return data


@st.cache_data(show_spinner=False)
def build_dumbbell_chart(df_dist: pd.DataFrame) -> go.Figure:
    """Constrói e cacheia o gráfico Dumbbell de P50, P90 e P99 por concessionária."""
    df_dist_ord = df_dist.sort_values(by="p90_h", ascending=True)

    x_lines, y_lines = [], []
    for p50, p99, agente in zip(
        df_dist_ord["p50_h"], df_dist_ord["p99_h"], df_dist_ord["sig_agente"]
    ):
        x_lines.extend([p50, p99, None])
        y_lines.extend([agente, agente, None])

    fig_dumb = go.Figure()
    fig_dumb.add_trace(
        go.Scatter(
            x=x_lines,
            y=y_lines,
            mode="lines",
            line=dict(color="#CBD5E1", width=3),
            showlegend=False,
            hoverinfo="skip",
        )
    )
    fig_dumb.add_trace(
        go.Scatter(
            x=df_dist_ord["p50_h"],
            y=df_dist_ord["sig_agente"],
            mode="markers",
            name="P50 (Mediana)",
            marker=dict(color="#0284C7", size=11),
        )
    )
    fig_dumb.add_trace(
        go.Scatter(
            x=df_dist_ord["p90_h"],
            y=df_dist_ord["sig_agente"],
            mode="markers",
            name="P90 (SLA 90%)",
            marker=dict(color="#D97706", size=12),
        )
    )
    fig_dumb.add_trace(
        go.Scatter(
            x=df_dist_ord["p99_h"],
            y=df_dist_ord["sig_agente"],
            mode="markers",
            name="P99 (Cauda Extrema)",
            marker=dict(color="#DC2626", size=12),
        )
    )
    fig_dumb.update_layout(
        xaxis_title="Duração da Interrupção Não Programada (Horas)",
        yaxis_title="",
        height=440,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=10, r=10, t=30, b=10),
    )
    return fig_dumb


@st.cache_data(show_spinner=False)
def build_hourly_chart(df_hora: pd.DataFrame) -> go.Figure:
    """Constrói e cacheia o gráfico da curva horária agregada do Nordeste."""
    fig_hr = make_subplots(specs=[[{"secondary_y": True}]])
    fig_hr.add_trace(
        go.Scatter(
            x=df_hora["hora_dia"],
            y=df_hora["total_ocorrencias"],
            name="Volume de Ocorrências",
            fill="tozeroy",
            line=dict(color="#1D4ED8", width=2.5),
        ),
        secondary_y=False,
    )
    fig_hr.add_trace(
        go.Scatter(
            x=df_hora["hora_dia"],
            y=df_hora["p90_h"],
            name="Tempo P90 (Horas)",
            mode="lines+markers",
            line=dict(color="#DC2626", width=2.5),
        ),
        secondary_y=True,
    )
    fig_hr.update_xaxes(
        tickmode="linear", tick0=0, dtick=1, title_text="Hora do Dia (00h–23h)"
    )
    fig_hr.update_yaxes(title_text="Total de Ocorrências", secondary_y=False)
    fig_hr.update_yaxes(title_text="Duração P90 (Horas)", secondary_y=True)
    fig_hr.update_layout(
        height=400,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=10, r=10, t=30, b=10),
    )
    return fig_hr


def main():
    st.title("⚡ Resiliência Energética no Nordeste — ANEEL 2025")
    st.caption(
        "Avaliação probabilística e modelagem multicritério para siting (seleção locacional) "
        "de infraestruturas críticas — Data Centers, Hospitais e Plantas Industriais"
    )

    data = load_data()
    df_rank = data["ranking_icr"]
    df_dist = data["distribuidoras"]
    df_tensao = data["tensao"]
    df_saz = data["sazonalidade"]
    df_hora = data["curva_horaria"]

    if df_rank.empty:
        st.error(
            "Não foi possível carregar os dados do PostgreSQL nem o ficheiro "
            "reports/ranking_icr_conjuntos.csv. Execute primeiro `python src/scoring.py`."
        )
        st.stop()

    # Barra Lateral: Filtros Globais (layout compacto sem caixas fechadas)
    with st.sidebar:
        st.markdown("### Filtros de Siting")
        st.caption(f"🟢 Fonte: **{data['fonte']}**")

        agentes_disponiveis = sorted(df_rank["sig_agente"].unique().tolist())

        if "agentes_pills" not in st.session_state:
            st.session_state["agentes_pills"] = list(agentes_disponiveis)

        def _selecionar_todas():
            st.session_state["agentes_pills"] = list(agentes_disponiveis)
            for ag in agentes_disponiveis:
                st.session_state[f"chk_ag_{ag}"] = True

        def _limpar_todas():
            st.session_state["agentes_pills"] = []
            for ag in agentes_disponiveis:
                st.session_state[f"chk_ag_{ag}"] = False

        st.markdown("**Concessionárias**")
        col_all, col_clr = st.columns(2)
        col_all.button("Todas", on_click=_selecionar_todas, use_container_width=True)
        col_clr.button("Limpar", on_click=_limpar_todas, use_container_width=True)

        if hasattr(st, "pills"):
            agentes_sel = st.pills(
                "Concessionárias (Nordeste)",
                options=agentes_disponiveis,
                selection_mode="multi",
                key="agentes_pills",
                label_visibility="collapsed",
            )
        else:
            cols_ag = st.columns(2)
            agentes_sel = []
            for idx, ag in enumerate(agentes_disponiveis):
                if cols_ag[idx % 2].checkbox(ag, value=True, key=f"chk_ag_{ag}"):
                    agentes_sel.append(ag)

        st.markdown("**Classificação ICR (Tier)**")
        tiers_disponiveis = [
            "Tier 1 - Candidato Prioritário",
            "Tier 2 - Viável com Redundância",
            "Tier 3 - Risco Elevado",
        ]
        tiers_help = {
            "Tier 1 - Candidato Prioritário": "ICR ≥ 75: Alta estabilidade e recomposição rápida; ideal para cargas críticas.",
            "Tier 2 - Viável com Redundância": "55 ≤ ICR < 75: Exige redundância N+1 (geradores e nobreaks/UPS).",
            "Tier 3 - Risco Elevado": "ICR < 55: Elevada frequência ou cauda longa de recomposição.",
        }
        tiers_sel = [
            tier
            for tier in tiers_disponiveis
            if st.checkbox(
                tier, value=True, key=f"chk_tier_{tier[:6]}", help=tiers_help[tier]
            )
        ]

        st.markdown(
            "**Porte Mínimo (Consumidores)**",
            help="Filtra conjuntos elétricos pela média de Unidades Consumidoras (UCs) atendidas, evitando redes muito pequenas ou isoladas.",
        )
        max_uc_val = max(1, int(df_rank["media_consumidores_ativos"].max()))
        min_uc = st.slider(
            "Porte Mínimo (Consumidores)",
            min_value=0,
            max_value=max_uc_val,
            value=min(10000, max_uc_val),
            step=2500,
            label_visibility="collapsed",
        )

        st.markdown(
            "**Teto Máximo P90 (Horas)**",
            help="Tempo máximo aceitável para restabelecimento de 90% das falhas não programadas (baliza a autonomia mínima de geradores).",
        )
        max_p90_val = max(4.0, float(np.ceil(df_rank["p90_h"].max())))
        max_p90 = st.slider(
            "Teto Máximo P90 (Horas)",
            min_value=3.0,
            max_value=max_p90_val,
            value=max_p90_val,
            step=0.5,
            label_visibility="collapsed",
        )

        st.markdown("**Premissas**")
        st.caption(
            "~4,45M registros (10 distribuidoras) · "
            "Interrupções Não Programadas · Corte ≥ P25 (2.412 ocorrências)"
        )

    # Aplicação dos filtros globais
    df_filt = df_rank[
        (df_rank["sig_agente"].isin(agentes_sel))
        & (df_rank["tier_siting"].isin(tiers_sel))
        & (df_rank["media_consumidores_ativos"] >= min_uc)
        & (df_rank["p90_h"] <= max_p90)
    ].copy()

    # KPIs Executivos com Tooltips Explicativos
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(
        "Conjuntos Filtrados",
        f"{len(df_filt)} / {len(df_rank)}",
        f"{(df_filt['tier_siting'] == 'Tier 1 - Candidato Prioritário').sum()} em Tier 1",
        help="Conjunto Elétrico é a subdivisão geográfica da rede definida pela ANEEL para apurar indicadores de continuidade (DEC/FEC).",
    )

    if not df_filt.empty:
        lider = df_filt.iloc[0]
        col2.metric(
            "Líder na Seleção (ICR)",
            f"{lider['sig_agente']} ({int(lider['ide_conjunto_unidade_consumidora'])})",
            f"ICR {lider['icr_score']:.2f} | P90 {lider['p90_h']:.2f}h",
            help="Índice Composto de Resiliência (0 a 100): combina velocidade de recomposição (P90, P99, P50), densidade de falhas e porte da rede.",
        )
        col3.metric(
            "Mediana P90 da Seleção",
            f"{df_filt['p90_h'].median():.2f} h",
            f"P99 mediano: {df_filt['p99_h'].median():.2f} h",
            help="P90 indica que 90% das interrupções foram resolvidas até esse tempo. P99 representa o pior cenário extremo (1% mais demorado).",
        )
        col4.metric(
            "Consumidores Cobertos",
            f"{df_filt['media_consumidores_ativos'].sum():,.0f}".replace(",", "."),
            f"Média {df_filt['media_consumidores_ativos'].mean():,.0f} UC/conj.".replace(",", "."),
            help="Soma das Unidades Consumidoras (UCs — residências, comércios e indústrias) atendidas pelos conjuntos selecionados.",
        )
    else:
        st.warning("Nenhum conjunto corresponde aos filtros selecionados na barra lateral.")
        st.stop()

    # Navegação por Abas
    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "🎯 Matriz de Siting & Ranking ICR",
            "🏢 Benchmarking & Nível de Tensão",
            "📅 Sazonalidade & Curva Horária",
            "📐 Metodologia & Data Quality",
        ]
    )

    # -------------------------------------------------------------------------
    # ABA 1: MATRIZ DE SITING & RANKING ICR
    # -------------------------------------------------------------------------
    with tab1:
        st.subheader("Matriz de Siting: Escala da Rede vs. Tempo de Recomposição (P90)")
        st.caption(
            "Como ler: os melhores candidatos (pontos amarelos/esverdeados) concentram-se no quadrante inferior direito "
            "— grande porte de consumidores combinado com menor tempo de recomposição P90."
        )
        fig_scatter = px.scatter(
            df_filt,
            x="media_consumidores_ativos",
            y="p90_h",
            color="icr_score",
            size="total_ocorrencias",
            hover_name="sig_agente",
            hover_data={
                "ranking_geral": True,
                "ide_conjunto_unidade_consumidora": True,
                "tier_siting": True,
                "icr_score": ":.2f",
                "media_consumidores_ativos": ":,.0f",
                "taxa_falhas_por_mil_uc": ":.2f",
                "p50_h": ":.2f",
                "p90_h": ":.2f",
                "p99_h": ":.2f",
            },
            color_continuous_scale="Viridis",
            log_x=True,
            render_mode="webgl",
            labels={
                "media_consumidores_ativos": "Consumidores Ativos (Escala Log)",
                "p90_h": "Tempo P90 (Horas)",
                "icr_score": "Score ICR",
                "ranking_geral": "Rank Geral",
                "ide_conjunto_unidade_consumidora": "Conjunto ID",
                "tier_siting": "Tier",
                "taxa_falhas_por_mil_uc": "Falhas / mil UC",
                "p50_h": "P50 (h)",
                "p99_h": "P99 (h)",
            },
            height=500,
        )
        fig_scatter.add_hline(
            y=10.0,
            line_dash="dash",
            line_color="#0D9488",
            annotation_text="Meta SLA Referência (P90 = 10h)",
            annotation_position="top left",
        )
        fig_scatter.update_layout(margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_scatter, use_container_width=True)

        st.subheader("Tabela de Classificação dos Conjuntos Elétricos")
        st.caption(
            "Passe o cursor sobre o cabeçalho de cada coluna para consultar a definição técnica do indicador."
        )
        cols_tabela = [
            "ranking_geral",
            "sig_agente",
            "ide_conjunto_unidade_consumidora",
            "tier_siting",
            "icr_score",
            "media_consumidores_ativos",
            "total_ocorrencias",
            "taxa_falhas_por_mil_uc",
            "p50_h",
            "p90_h",
            "p99_h",
        ]
        st.dataframe(
            df_filt[cols_tabela],
            use_container_width=True,
            hide_index=True,
            column_config={
                "ranking_geral": st.column_config.NumberColumn(
                    "Rank",
                    format="%d",
                    help="Posição no ranking geral entre os 640 conjuntos avaliados.",
                ),
                "sig_agente": st.column_config.TextColumn(
                    "Distribuidora",
                    help="Sigla regulatória da concessionária de energia.",
                ),
                "ide_conjunto_unidade_consumidora": st.column_config.NumberColumn(
                    "Conjunto (ID)",
                    format="%d",
                    help="Código identificador do conjunto elétrico na base ANEEL.",
                ),
                "tier_siting": st.column_config.TextColumn(
                    "Classificação",
                    help="Faixa de recomendação locacional baseada no score ICR.",
                ),
                "icr_score": st.column_config.ProgressColumn(
                    "Índice ICR",
                    min_value=0,
                    max_value=100,
                    format="%.2f",
                    help="Score multicritério de 0 a 100 (quanto maior, mais resiliente é o conjunto).",
                ),
                "media_consumidores_ativos": st.column_config.NumberColumn(
                    "Consumidores (UC)",
                    format="%d",
                    help="Média anual de Unidades Consumidoras ativas no conjunto.",
                ),
                "total_ocorrencias": st.column_config.NumberColumn(
                    "Ocorrências",
                    format="%d",
                    help="Total de interrupções não programadas registradas em 2025.",
                ),
                "taxa_falhas_por_mil_uc": st.column_config.NumberColumn(
                    "Falhas/mil UC",
                    format="%.2f",
                    help="Densidade relativa de interrupções normalizada para cada 1.000 consumidores.",
                ),
                "p50_h": st.column_config.NumberColumn(
                    "P50 (h)",
                    format="%.2f",
                    help="Mediana (50%): tempo típico de restabelecimento.",
                ),
                "p90_h": st.column_config.NumberColumn(
                    "P90 (h)",
                    format="%.2f",
                    help="Percentil 90: 90% das falhas são resolvidas dentro deste prazo.",
                ),
                "p99_h": st.column_config.NumberColumn(
                    "P99 (h)",
                    format="%.2f",
                    help="Percentil 99: cenário extremo para dimensionamento de backup/autonomia.",
                ),
            },
        )

        csv_bytes = df_filt[cols_tabela].to_csv(sep=";", index=False).encode("utf-8-sig")
        st.download_button(
            label="📥 Exportar Seleção Atual (CSV)",
            data=csv_bytes,
            file_name="siting_conjuntos_filtrados.csv",
            mime="text/csv",
        )

    # -------------------------------------------------------------------------
    # ABA 2: BENCHMARKING & NÍVEL DE TENSÃO
    # -------------------------------------------------------------------------
    with tab2:
        if df_dist.empty or df_tensao.empty:
            st.info(
                "Conecte ao PostgreSQL para visualizar as views de distribuidoras e classes de tensão."
            )
        else:
            st.subheader("Assimetria entre P50, P90 e P99 por Concessionária")
            st.caption(
                "Barras horizontais mais curtas indicam maior previsibilidade operacional; "
                "distâncias longas entre P90 e P99 revelam vulnerabilidade a eventos severos de longa duração."
            )
            df_dist_filt = df_dist[df_dist["sig_agente"].isin(agentes_sel)]
            st.plotly_chart(build_dumbbell_chart(df_dist_filt), use_container_width=True)

            st.subheader("Comportamento por Classe de Tensão (Alta, Média e Baixa Tensão)")
            st.caption(
                "Infraestruturas críticas conectam-se tipicamente em Média (1 kV a 69 kV) ou Alta Tensão (≥ 69 kV), "
                "onde as falhas são menos frequentes que na Baixa Tensão (< 1 kV), mas exigem manobras mais complexas."
            )
            df_t_filt = df_tensao[
                (df_tensao["sig_agente"].isin(agentes_sel))
                & (df_tensao["classe_tensao"] != "Não Informado")
            ]
            ordem_tensao = {
                "classe_tensao": [
                    "Alta Tensão (>= 69 kV)",
                    "Média Tensão (1 kV a 69 kV)",
                    "Baixa Tensão (< 1 kV)",
                ]
            }
            col_t1, col_t2 = st.columns(2)
            with col_t1:
                fig_t_p90 = px.bar(
                    df_t_filt,
                    x="sig_agente",
                    y="p90_h",
                    color="classe_tensao",
                    barmode="group",
                    category_orders=ordem_tensao,
                    title="Tempo de Recomposição P90 (Horas) por Tensão",
                    labels={
                        "sig_agente": "Distribuidora",
                        "p90_h": "P90 (Horas)",
                        "classe_tensao": "Classe",
                    },
                    color_discrete_sequence=["#0D9488", "#2563EB", "#F59E0B"],
                )
                st.plotly_chart(fig_t_p90, use_container_width=True)

            with col_t2:
                fig_t_chi = px.bar(
                    df_t_filt,
                    x="sig_agente",
                    y="chi_total",
                    color="classe_tensao",
                    barmode="stack",
                    category_orders=ordem_tensao,
                    title="Impacto Sistémico Acumulado (CHI Total)",
                    labels={
                        "sig_agente": "Distribuidora",
                        "chi_total": "CHI Total",
                        "classe_tensao": "Classe",
                    },
                    color_discrete_sequence=["#0D9488", "#2563EB", "#F59E0B"],
                )
                st.plotly_chart(fig_t_chi, use_container_width=True)

    # -------------------------------------------------------------------------
    # ABA 3: SAZONALIDADE & CURVA HORÁRIA
    # -------------------------------------------------------------------------
    with tab3:
        if df_saz.empty or df_hora.empty:
            st.info(
                "Conecte ao PostgreSQL para visualizar a sazonalidade mensal e a curva horária."
            )
        else:
            st.subheader("Sazonalidade Mensal em Média e Alta Tensão (>= 1 kV)")
            st.caption(
                "Correlação entre o período chuvoso no Nordeste (1º trimestre) e a elevação simultânea "
                "do impacto sistêmico (CHI) e do tempo de recomposição (P90)."
            )
            df_saz_filt = df_saz[df_saz["sig_agente"].isin(agentes_sel)]
            df_mes = (
                df_saz_filt.groupby("mes", as_index=False)
                .agg(
                    total_ocorrencias=("total_ocorrencias", "sum"),
                    chi_total=("chi_total", "sum"),
                    p90_medio=("p90_h", "mean"),
                )
                .sort_values("mes")
            )
            meses_nomes = [
                "Jan",
                "Fev",
                "Mar",
                "Abr",
                "Mai",
                "Jun",
                "Jul",
                "Ago",
                "Set",
                "Out",
                "Nov",
                "Dez",
            ]
            df_mes["mes_nome"] = df_mes["mes"].apply(lambda m: meses_nomes[m - 1])

            fig_saz = make_subplots(specs=[[{"secondary_y": True}]])
            fig_saz.add_trace(
                go.Bar(
                    x=df_mes["mes_nome"],
                    y=df_mes["chi_total"] / 1e6,
                    name="CHI Total (Milhões)",
                    marker_color="#3B82F6",
                ),
                secondary_y=False,
            )
            fig_saz.add_trace(
                go.Scatter(
                    x=df_mes["mes_nome"],
                    y=df_mes["p90_medio"],
                    name="P90 Médio entre Distribuidoras (h)",
                    mode="lines+markers",
                    line=dict(color="#D97706", width=3),
                ),
                secondary_y=True,
            )
            fig_saz.update_yaxes(title_text="CHI Total (Milhões)", secondary_y=False)
            fig_saz.update_yaxes(title_text="Duração P90 (Horas)", secondary_y=True)
            fig_saz.update_layout(
                height=400,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                margin=dict(l=10, r=10, t=30, b=10),
            )
            st.plotly_chart(fig_saz, use_container_width=True)

            st.subheader("Perfil Horário de Ocorrências e Recomposição (Nordeste MT/AT)")
            st.caption(
                "Ocorrências iniciadas entre 11h e 18h sofrem maior congestionamento de equipes de campo "
                "e trânsito urbano, alongando a cauda de restabelecimento (P90 > 20h)."
            )
            st.plotly_chart(build_hourly_chart(df_hora), use_container_width=True)

    # -------------------------------------------------------------------------
    # ABA 4: METODOLOGIA & DATA QUALITY
    # -------------------------------------------------------------------------
    with tab4:
        st.subheader("Arquitetura do Pipeline e Formulação Matemática")
        col_m1, col_m2 = st.columns(2, gap="large")

        with col_m1:
            with st.container(border=True):
                st.markdown("#### 1. Modelagem Estatística Não Paramétrica")
                st.markdown(
                    "As durações de interrupções elétricas apresentam forte **assimetria positiva** "
                    "(cauda longa à direita), invalidando médias e desvios-padrão clássicos:"
                )
                st.markdown(
                    "- **P50 (Mediana):** Tempo típico de atendimento operacional.\n"
                    "- **P90:** Limiar de SLA que cobre 90% das ocorrências não programadas.\n"
                    "- **P99:** Dimensionamento de pior caso para autonomia de bancos de baterias (UPS) e grupos geradores.\n"
                    "- **CHI (Consumidores-Hora Interrompidos):** Impacto sistêmico acumulado na rede."
                )
                st.latex(
                    r"\text{CHI} = \sum \left(N_{\text{consumidores}} \times \Delta t_{\text{horas}}\right)"
                )

        with col_m2:
            with st.container(border=True):
                st.markdown("#### 2. Índice Composto de Resiliência (ICR: 0–100)")
                st.markdown(
                    "Aplicado sobre os **640 conjuntos elétricos** que superaram o corte dinâmico "
                    "**P25 (≥ 2.412 ocorrências)**, com normalização robusta winsorizada (P01–P99):"
                )
                st.markdown(
                    "- **35%** — Velocidade de recomposição `P90` (invertido)\n"
                    "- **25%** — Controle de cauda extrema `P99` (invertido)\n"
                    "- **20%** — Densidade de falhas por 1.000 consumidores (invertido)\n"
                    "- **10%** — Mediana de atendimento `P50` (invertido)\n"
                    "- **10%** — Porte da rede $\\ln(1 + \\text{Consumidores Ativos})$"
                )
                st.latex(
                    r"\text{ICR} = 0{,}35\,S_{P90} + 0{,}25\,S_{P99} + 0{,}20\,S_{\text{freq}} + 0{,}10\,S_{P50} + 0{,}10\,S_{\text{porte}}"
                )

        st.divider()
        st.subheader("Glossário Técnico e Regulatório (ANEEL)")
        with st.container(border=True):
            col_g1, col_g2 = st.columns(2, gap="large")
            with col_g1:
                st.markdown(
                    "- **Siting (Seleção Locacional):** Estudo multicritério de engenharia para escolher o ponto geográfico "
                    "e elétrico ótimo para instalar ativos críticos (data centers, hospitais, indústrias).\n"
                    "- **Conjunto Elétrico:** Subdivisão da área de concessão definida pela ANEEL (geralmente associada a uma "
                    "subestação ou alimentadores próximos) para fiscalização da qualidade do fornecimento.\n"
                    "- **Unidade Consumidora (UC):** Cada ponto de entrega individual com medição (residência, loja, fábrica)."
                )
            with col_g2:
                st.markdown(
                    "- **Interrupção Não Programada:** Desligamento emergencial causado por falhas internas, descargas atmosféricas, "
                    "vegetação ou acidentes — diferente de desligamentos programados para manutenção preventiva.\n"
                    "- **Classes de Tensão:** Baixa Tensão (`< 1 kV`, uso residencial/comercial leve), Média Tensão "
                    "(`1 kV a 69 kV`, indústrias e grandes edifícios) e Alta Tensão (`≥ 69 kV`, subtransmissão e eletrointensivos).\n"
                    "- **Corte Estatístico P25:** Elimina o quartil inferior de conjuntos com baixíssimo volume de registros, "
                    "evitando distorções estatísticas por amostras insuficientes."
                )

        st.divider()
        st.subheader("Auditoria de Qualidade de Dados (Data Quality)")
        st.warning(
            "**Achado na Base Pública ANEEL 2025 (Nordeste):** A coluna `FatGeradorInterrupcao` "
            "(fator gerador / causa raiz) apresenta **100% de valores nulos** nas 1.143.422 ocorrências "
            "não programadas em Média e Alta Tensão, impedindo a desagregação direta entre falhas internas "
            "de equipamento e eventos climáticos externos neste recorte."
        )


if __name__ == "__main__":
    main()