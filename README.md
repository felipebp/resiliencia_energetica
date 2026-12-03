# ⚡ Resiliência Energética no Nordeste (ANEEL 2025)

**Engenharia Analítica, Modelagem Estatística Não Paramétrica e Suporte à Decisão para *Siting* de Infraestruturas Críticas**

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat&logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat&logo=postgresql&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-Analytics_%26_Window_Functions-CC2927?style=flat)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard_Interativa-FF4B4B?style=flat&logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Visualiza%C3%A7%C3%B5es-3F4F75?style=flat&logo=plotly&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Containerized-2496ED?style=flat&logo=docker&logoColor=white)

---

## 1. Visão Geral e Propósito

O Nordeste brasileiro consolidou-se como polo estratégico para a expansão de **data centers de hiperescala, plantas industriais eletrointensivas e complexos hospitalares**, impulsionado pela oferta de energia renovável e conectividade submarina. Contudo, a viabilidade operacional de cargas críticas depende diretamente da confiabilidade da rede de distribuição local e da velocidade de recomposição após falhas.

Nesse sentido, avaliações tradicionais baseadas apenas em médias anuais (como indicadores médios de duração) ocultam eventos extremos de longa duração devido à forte **assimetria positiva** das interrupções elétricas.

Este projeto transforma **~4,45 milhões de registros públicos da ANEEL (ano-base 2025)** nas **10 concessionárias do Nordeste** em um pipeline analítico ponta a ponta para responder a três perguntas de negócio:

1. **Onde instalar?** Quais conjuntos elétricos oferecem o melhor equilíbrio entre velocidade de recomposição, baixa densidade de falhas e escala de rede?
2. **Como dimensionar redundância?** Qual a autonomia mínima exigida para bancos de baterias (UPS) e grupos geradores diesel (GMG) em cenários de pior caso (`P90` e `P99`)?
3. **Quando mitigar riscos operacionais?** Quais meses e faixas horárias concentram o maior volume de ocorrências e a maior degradação no tempo de atendimento das equipes de campo?

🔗 **Aplicação online:** [https://grid.datastats.site](https://grid.datastats.site)

## 2. Impacto e Aplicações Práticas

- **Seleção de Local de Implantação (*Site Selection*):** Classificação objetiva de **640 conjuntos elétricos** por meio do **Índice Composto de Resiliência (`ICR`, escala 0–100)**, reduzindo o risco de escolha de subestações sujeitas a desligamentos recorrentes ou lentidão de recomposição.
- **Engenharia de Confiabilidade e CAPEX/OPEX:** Substituição de estimativas médias por limiares probabilísticos (`P90` para acordos de nível de serviço e `P99` para autonomia máxima de geração própria), evitando subdimensionamento de reservas de combustível e baterias.
- **Planejamento de Manutenção e Operação:** Identificação de janelas críticas sazonais (pico sistêmico em janeiro) e intradiárias (`11h` às `18h`, onde o `P90` ultrapassa `20 horas`), orientando bloqueios de manutenção preventiva e testes de carga.

## 3. Arquitetura do Pipeline e Estrutura do Projeto

O fluxo de dados foi desenhado com separação clara entre persistência relacional, agregação estatística no banco, modelagem multicritério em Python e consumo visual containerizado:

```text
[Dados Abertos ANEEL 2025 — data/]
          │
          ▼  (src/ingest.py)
┌───────────────────────────────────────────┐
│  PostgreSQL — Schema: raw                 │
│  Ingestão bruta (~4,45M registros NE)     │
└───────────────────────────────────────────┘
          │
          ▼  (sql/01_setup_analytics_layer.sql & sql/02_views_analiticas.sql)
┌───────────────────────────────────────────┐
│  PostgreSQL — Schema: aneel_analytics     │
│  • Tabela tratada + tipagem + CHI         │
│  • 5 Views analíticas (PERCENTILE_CONT)   │
└───────────────────────────────────────────┘
          │
          ├──────────────────────────┬──────────────────────────┐
          ▼  (src/scoring.py)        ▼  (src/visualize.py)      ▼  (app.py)
   Modelo ICR (0–100)         4 Gráficos Executivos       Dashboard Interativa
   640 Conjuntos Avaliados    (300 DPI em PNG)            (Streamlit + Plotly)
          │                          │                          │
          └──────► reports/ ◄────────┘                          ▼
                                                      [Dockerfile + Compose]
                                                       Deploy em Produção
```

### Organização dos Diretórios

```text
resiliencia_energetica/
├── app.py                              # Aplicação web interativa (Streamlit + Plotly)
├── Dockerfile                          # Imagem Docker para execução isolada da dashboard
├── docker-compose.yml                  # Orquestração do container, rede, variáveis e porta (8502)
├── data/                               # CSVs brutos da ANEEL (~4,45M registros — ignorado no Git)
├── sql/
│   ├── 01_setup_analytics_layer.sql    # Criação do schema aneel_analytics e limpeza de tipos
│   └── 02_views_analiticas.sql         # 5 views analíticas (distribuidoras, conjuntos, tensão, sazonalidade, hora)
├── src/
│   ├── ingest.py                       # Pipeline de ingestão dos CSVs da ANEEL para o PostgreSQL
│   ├── scoring.py                      # Cálculo do Índice Composto de Resiliência (ICR) e tiers de siting
│   └── visualize.py                    # Geração automatizada das figuras executivas em alta resolução
├── reports/
│   ├── ranking_icr_conjuntos.csv       # Base consolidada dos 640 conjuntos pontuados (fallback da dashboard)
│   └── figures/                        # Gráficos estáticos (300 DPI) renderizados neste README
├── .env                                # Credenciais de acesso ao PostgreSQL (ignorado no Git)
├── .gitignore                          # Exclusão de credenciais (.env), ambientes virtuais, IDE e CSVs brutos
├── .venv/                              # Ambiente virtual Python local (ignorado no Git)
├── .idea/                              # Configurações locais da IDE PyCharm (ignorado no Git)
├── README.md                           # Documentação técnica e executiva do projeto
└── requirements.txt                    # Dependências Python do projeto
```

## 4. Metodologia Técnica e Auditoria de Dados

### 4.1 Estatística Não Paramétrica e Impacto Sistêmico

Para evitar distorções causadas por eventos climáticos severos na cauda da distribuição, todas as análises de duração foram calculadas diretamente no PostgreSQL via `PERCENTILE_CONT`:

- **`P50` (Mediana):** Tempo típico de recomposição operacional.
- **`P90`:** Limiar que cobre 90% das interrupções não programadas (referência de SLA).
- **`P99`:** Limiar de cauda extrema para dimensionamento de autonomia de *backup* (UPS + geradores).
- **`CHI` (Consumidores-Hora Interrompidos):** Pondera a duração da falha pelo alcance populacional/industrial atingido:

```text
CHI = Σ (Unidades Consumidoras Afetadas × Duração da Interrupção em Horas)
```

### 4.2 Auditoria de Qualidade de Dados (*Data Quality*)

Durante a análise exploratória das **1.143.422 ocorrências não programadas em Média e Alta Tensão (`>= 1 kV`)**, identificou-se que a coluna pública `FatGeradorInterrupcao` (causa raiz / fator gerador) apresenta **100% de valores nulos** no recorte de 2025 para o Nordeste.

Em vez de descartar a análise etiológica ou imputar categorias artificiais, a investigação foi redirecionada para a **segmentação por classe de tensão** (`Alta >= 69 kV`, `Média 1–69 kV`, `Baixa < 1 kV`) e **curvas horárias**, permitindo inferir o comportamento operacional da rede sem viés de preenchimento.

### 4.3 Índice Composto de Resiliência (`ICR`, 0–100)

Para evitar que conjuntos elétricos minúsculos com pouquíssimas ocorrências distorcessem o ranking, aplicou-se um **corte estatístico dinâmico no percentil `P25` (`>= 2.412` ocorrências)**, qualificando **640 conjuntos elétricos** relevantes.

As métricas de cada conjunto passam por **winsorização (`P01`–`P99`)** e normalização Min-Max invertida (quanto menor a duração e a taxa de falhas, maior a pontuação), combinadas nos seguintes pesos:

| Dimensão Avaliada | Métrica | Peso | Direção | Justificativa de Engenharia |
| :--- | :--- | :---: | :---: | :--- |
| **SLA Operacional** | Duração `P90` (h) | **35%** | Menor é melhor | Mede a consistência da recomposição em 90% das falhas |
| **Risco de Cauda Extrema** | Duração `P99` (h) | **25%** | Menor é melhor | Penaliza redes sujeitas a apagões prolongados |
| **Confiabilidade Física** | Falhas / 1.000 UC | **20%** | Menor é melhor | Normaliza a frequência de interrupções pelo tamanho da rede |
| **Agilidade Típica** | Duração `P50` (h) | **10%** | Menor é melhor | Avalia o tempo mediano de despacho e manobra |
| **Escala e Robustez** | Porte da rede em escala logarítmica (`ln(1 + UC)`) | **10%** | Maior é melhor | Premia redes de maior porte sem que megacentros urbanos distorçam a nota |

> **Por que usar escala logarítmica (`ln(1 + UC)`)?** Como o número de unidades consumidoras (UC) varia de poucos milhares a centenas de milhares entre conjuntos, o logaritmo natural suaviza a disparidade entre capitais e polos regionais, evitando distorções na normalização de 0 a 100.

Os conjuntos são classificados em três faixas de decisão:

- **Tier 1 — Candidato Prioritário (`ICR >= 75`):** Alta resiliência; apto para cargas críticas com arquitetura padrão de redundância.
- **Tier 2 — Viável com Redundância (`55 <= ICR < 75`):** Exige dupla alimentação em subestações distintas ou maior reserva de geração local.
- **Tier 3 — Risco Elevado (`ICR < 55`):** Alta exposição a interrupções frequentes ou de longa duração.

## 5. Principais Resultados e Insights

### 5.1 Benchmarking entre Distribuidoras

![Benchmarking de Resiliência por Distribuidora](reports/figures/01_benchmarking_distribuidoras.png)

### 5.2 Sazonalidade Mensal e Perfil Horário (Média e Alta Tensão `>= 1 kV`)

- **Contraste Sazonal (3,2x em Impacto Sistêmico):** **Janeiro** concentra o pior cenário do ano (`112,6 milhões` de CHI e `P90` de `22,8 horas`), enquanto **agosto** representa a janela de maior estabilidade (`34,8 milhões` de CHI e `P90` de `12,7 horas`).
- **Descolamento entre Volume e Duração ao Longo do Dia:** O volume de ocorrências atinge o pico às **`08h`** (`82,5 mil` registros), acompanhando a retomada da carga comercial/industrial. Já o tempo de recomposição degrada-se severamente entre **`11h` e `18h`**, mantendo `P90 > 20 horas` (máximo de `20,6 horas` às `12h`).

| Sazonalidade Mensal (MT/AT) | Curva Horária de Risco (MT/AT) |
| :---: | :---: |
| ![Sazonalidade Mensal](reports/figures/02_sazonalidade_mensal_mt_at.png) | ![Curva Horária](reports/figures/03_curva_horaria_mt_at.png) |

### 5.3 Matriz de *Siting* e Líderes por Concessionária

![Matriz de Siting para Infraestruturas Críticas](reports/figures/04_matriz_siting_conjuntos.png)

- **Liderança Geral:** O conjunto **14079** da **COSERN** (RN) ocupa o **1.º lugar no Nordeste** (`ICR = 95,31`), aliando grande porte (`60.541` consumidores ativos), baixa densidade de falhas (`98,58` ocorrências/mil UC) e recomposição rápida (`P90 = 7,13 h`; `P99 = 15,78 h`).
- **Polos de Grande Escala:** Nove das dez distribuidoras possuem representantes em **Tier 1**, destacando-se o conjunto **15504** da **ENEL CE** (`ICR = 90,22`; `50.952` UC; `P90 = 6,91 h`) e o conjunto **16355** da **COELBA** (`ICR = 81,73`; `70.389` UC e a menor taxa de falhas entre os líderes estaduais, com `74,50` falhas/mil UC).
- **Atenção no Piauí:** A **EQUATORIAL PI** não apresenta conjuntos em Tier 1; seu melhor candidato (**17261**, 348.º geral, `ICR = 65,86`) enquadra-se em **Tier 2**, demandando projeto reforçado de autonomia energética.

| Rank Geral | Distribuidora | Conjunto ID | Classificação (*Tier*) | Score ICR | Consumidores Ativos | Falhas / mil UC | P90 (h) | P99 (h) |
| :---: | :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **1.º** | **COSERN** | `14079` | Tier 1 - Candidato Prioritário | **95,31** | 60.541 | 98,58 | 7,13 | 15,78 |
| **3.º** | **ESE** | `16994` | Tier 1 - Candidato Prioritário | **93,10** | 36.141 | 89,21 | 7,55 | 15,25 |
| **6.º** | **SULGIPE** | `15602` | Tier 1 - Candidato Prioritário | **92,43** | 35.915 | 162,88 | 3,27 | 8,28 |
| **8.º** | **NEOENERGIA PE** | `14147` | Tier 1 - Candidato Prioritário | **92,17** | 43.356 | 114,22 | 6,84 | 24,06 |
| **15.º** | **EPB** | `17121` | Tier 1 - Candidato Prioritário | **90,72** | 30.684 | 114,98 | 7,18 | 22,38 |
| **23.º** | **ENEL CE** | `15504` | Tier 1 - Candidato Prioritário | **90,22** | 50.952 | 212,79 | 6,91 | 18,77 |
| **74.º** | **COELBA** | `16355` | Tier 1 - Candidato Prioritário | **81,73** | 70.389 | 74,50 | 16,57 | 25,71 |
| **90.º** | **EQUATORIAL MA** | `15753` | Tier 1 - Candidato Prioritário | **79,90** | 17.916 | 155,73 | 12,43 | 26,16 |
| **119.º** | **EQUATORIAL AL** | `17395` | Tier 1 - Candidato Prioritário | **77,78** | 29.373 | 185,34 | 14,10 | 28,16 |
| **348.º** | **EQUATORIAL PI** | `17261` | Tier 2 - Viável com Redundância | **65,86** | 25.792 | 306,37 | 17,44 | 37,52 |

## 6. Como Executar o Projeto

### Opção A — Execução Rápida da Dashboard (Sem Banco de Dados)

A aplicação `app.py` possui fallback automático para `reports/ranking_icr_conjuntos.csv`, permitindo explorar a matriz de *siting*, filtrar os 640 conjuntos e exportar recortes imediatamente após clonar o repositório:

```bash
# 1. Clonar o repositório
git clone [https://github.com/felipebp/resiliencia_energetica.git](https://github.com/felipebp/resiliencia_energetica.git)
cd resiliencia_energetica

# 2. Criar e ativar ambiente virtual
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# 3. Instalar dependências e iniciar a dashboard
pip install -r requirements.txt
streamlit run app.py
```

### Opção B — Reprodução Completa do Pipeline (PostgreSQL + ETL + Modelagem)

1. **Configurar credenciais:** Crie um arquivo `.env` na raiz do projeto e preencha os dados de acesso ao seu servidor PostgreSQL (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`).
2. **Ingestão de dados:** Baixe os arquivos CSV de interrupções de energia elétrica (2025) no [Portal de Dados Abertos da ANEEL](https://dadosabertos.aneel.gov.br/), salve em `data/` e execute:
   ```bash
   python src/ingest.py
   ```
3. **Camada analítica SQL:** Execute sequencialmente os scripts `sql/01_setup_analytics_layer.sql` e `sql/02_views_analiticas.sql` no PostgreSQL.
4. **Pontuação ICR, gráficos e dashboard:**
   ```bash
   python src/scoring.py
   python src/visualize.py
   streamlit run app.py
   ```

### Opção C — Deploy Containerizado via Docker (Produção / Home Lab)

Com o arquivo `.env` configurado na raiz do diretório, execute o *build* e suba o serviço via Docker Compose:

```bash
docker compose up -d --build
```

A aplicação ficará disponível em `http://localhost:8502` (ou no endereço IP do servidor configurado no `docker-compose.yml`).

## 7. Autor

**Felipe Barros Pereira**  
Graduando em Ciência de Dados (UFMS) | Engenharia de Dados, SQL Analítico e Infraestrutura  
[LinkedIn](https://www.linkedin.com/in/phillbp) • [GitHub](https://github.com/felipebp)
