import csv
from io import StringIO
import os
from pathlib import Path
import time
import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from dotenv import load_dotenv

project_root = Path(__file__).resolve().parents[1]
load_dotenv(project_root / ".env")

CSV_PATH = os.getenv("CSV_PATH")
password = (
    os.getenv("DB_PASSWORD")
    or os.getenv("DB_PASS")
    or os.getenv("POSTGRES_PASSWORD")
    or os.getenv("PGPASSWORD")
)

database_url = URL.create(
    drivername="postgresql+psycopg2",
    username=os.getenv("DB_USER") or os.getenv("POSTGRES_USER") or "postgres",
    password=password,
    host=os.getenv("DB_HOST") or os.getenv("POSTGRES_HOST") or "localhost",
    port=int(os.getenv("DB_PORT") or os.getenv("POSTGRES_PORT") or "5432"),
    database=os.getenv("DB_NAME") or os.getenv("POSTGRES_DB") or "postgres",
)
engine = create_engine(database_url)

# As 10 distribuidoras da região Nordeste (padronizadas em maiúsculo)
DISTRIBUIDORAS_NE = {
    "COELBA",
    "COSERN",
    "ENEL CE",
    "EPB",
    "EQUATORIAL AL",
    "EQUATORIAL MA",
    "EQUATORIAL PI",
    "ESE",
    "NEOENERGIA PE",
    "SULGIPE",
}

# Mapeamento: Dicionário ANEEL -> Colunas PostgreSQL (snake_case)
MAPEAMENTO_COLUNAS = {
    "DatGeracaoConjuntoDados": "dat_geracao_conjunto_dados",
    "IdeConjuntoUnidadeConsumidora": "ide_conjunto_unidade_consumidora",
    "DscAlimentadorSubestacao": "dsc_alimentador_subestacao",
    "DscSubestacaoDistribuicao": "dsc_subestacao_distribuicao",
    "NumOrdemInterrupcao": "num_ordem_interrupcao",
    "DscTipoInterrupcao": "dsc_tipo_interrupcao",
    "IdeMotivoExpurgo": "ide_motivo_expurgo",
    "DatInicioInterrupcao": "dat_inicio_interrupcao",
    "DatFimInterrupcao": "dat_fim_interrupcao",
    "FatGeradorInterrupcao": "fat_gerador_interrupcao",
    "NumNivelTensao": "num_nivel_tensao",
    "NumUnidadeConsumidora": "num_unidade_consumidora",
    "NumConsumidorConjunto": "num_consumidor_conjunto",
    "NumAno": "num_ano",
    "NomAgenteRegulado": "nom_agente_regulado",
    "SigAgente": "sig_agente",
    "NumCPFCNPJ": "num_cpf_cnpj",
}


def psql_insert_copy(table, conn, keys, data_iter):
    """Insere dados em lote no PostgreSQL usando COPY FROM STDIN."""
    dbapi_conn = conn.connection
    with dbapi_conn.cursor() as cur:
        s_buf = StringIO()
        writer = csv.writer(s_buf, quoting=csv.QUOTE_MINIMAL)
        writer.writerows(data_iter)
        s_buf.seek(0)

        colunas = ", ".join(f'"{k}"' for k in keys)
        tabela = f"{table.schema}.{table.name}" if table.schema else table.name
        sql = f"COPY {tabela} ({colunas}) FROM STDIN WITH (FORMAT CSV)"
        cur.copy_expert(sql=sql, file=s_buf)


def ingerir_dados():
    inicio = time.time()
    chunk_size = 100_000
    total_lidas = 0
    total_inseridas = 0

    print(f"Iniciando leitura do arquivo: {CSV_PATH}")

    # dtype=str evita que colunas inteiras com vazios virem float (.0)
    leitor_csv = pd.read_csv(
        CSV_PATH,
        sep=";",
        encoding="utf-8-sig",
        chunksize=chunk_size,
        dtype=str,
        low_memory=False,
    )

    for i, chunk in enumerate(leitor_csv, start=1):
        total_lidas += len(chunk)

        # Limpa espaços, padroniza em maiúsculo e filtra apenas o Nordeste
        chunk["SigAgente"] = chunk["SigAgente"].fillna("").str.strip().str.upper()
        df_ne = chunk[chunk["SigAgente"].isin(DISTRIBUIDORAS_NE)].copy()

        if not df_ne.empty:
            # Renomeia colunas para bater com a tabela do Postgres
            df_ne = df_ne.rename(columns=MAPEAMENTO_COLUNAS)

            # Garante que apenas as colunas mapeadas sejam enviadas
            colunas_validas = [c for c in MAPEAMENTO_COLUNAS.values() if c in df_ne.columns]
            df_ne = df_ne[colunas_validas]

            # Remove espaços extras, caracteres nulos (\x00) e converte strings vazias em None (NULL no Postgres)
            for col in df_ne.columns:
                df_ne[col] = (
                    df_ne[col]
                    .str.strip()
                    .str.replace("\x00", "", regex=False)
                    .replace({"": None, "nan": None, "NaN": None, "None": None})
                )

            # Converte colunas de data para evitar erros de parsing no Postgres
            df_ne["dat_geracao_conjunto_dados"] = pd.to_datetime(
                df_ne["dat_geracao_conjunto_dados"], errors="coerce"
            ).dt.date
            df_ne["dat_inicio_interrupcao"] = pd.to_datetime(
                df_ne["dat_inicio_interrupcao"], errors="coerce"
            )
            df_ne["dat_fim_interrupcao"] = pd.to_datetime(
                df_ne["dat_fim_interrupcao"], errors="coerce"
            )

            # Envia o lote inteiro via COPY nativo
            df_ne.to_sql(
                name="interrupcoes_ne",
                schema="raw",
                con=engine,
                if_exists="append",
                index=False,
                method=psql_insert_copy,
            )
            total_inseridas += len(df_ne)

        print(f"Lote {i:03d} | Lidas: {total_lidas:,} | Inseridas (NE): {total_inseridas:,}")

    tempo_total = time.time() - inicio
    print(f"\nConcluído em {tempo_total:.2f} segundos! Total de registros do Nordeste inseridos: {total_inseridas:,}")


if __name__ == "__main__":
    ingerir_dados()