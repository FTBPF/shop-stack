import datetime as dt
import os
from pathlib import Path

import pyarrow.parquet as pq
from google.cloud import bigquery

EXTRACT_DIR = Path("extract")

SQL_DIR = Path(__file__).parent / "sql" / "bigquery" / "extract"

EXTRACT_QUERIES = {
    "users": "users.sql",
    "products": "products.sql",
    "orders": "orders.sql",
    "order_items": "order_items.sql",
    "events": "events.sql",
}

def get_client():
    """Creates and Returns a BigQuery client."""
    project = os.environ.get("SHOP_BQ_PROJECT")

    if not project:
        raise ValueError("SHOP_BQ_PROJECT environment variable is missing")

    return bigquery.Client(project=project)


def get_date_parameters(start_date, end_date):
    """
    Returns BigQuery parameters for the start and end dates.
    The end date is increased by one day to make the range inclusive.
    N ADICONAR UM DIA, DIZER NO README QUE O DIA FINAL N É INCLUÍDO
    """
    end_date += dt.timedelta(days=1)

    return [
        bigquery.ScalarQueryParameter("start_date", "TIMESTAMP", start_date),
        bigquery.ScalarQueryParameter("end_date", "TIMESTAMP", end_date)
    ]


def estimate_queries_cost(client, params):
    """
    Estimates the total data processed by all queries in GB.
    EXPECIFICAR NO README O USO DE 1000**3 ou 1024**3
    N FAZER TANTAS DIVISOES NEM PRINTS DENTRO DA FUNCAO
    """
    total_bytes = 0

    for table, sql_file in EXTRACT_QUERIES.items():
        sql = (SQL_DIR / sql_file).read_text()
        config = bigquery.QueryJobConfig(
            query_parameters=params,
            dry_run=True,
            use_query_cache=False,
        )

        job = client.query(sql, job_config=config)
        bytes_processed = job.total_bytes_processed

        print(f"{table}: {bytes_processed / 1e9:.3f} GB")
        total_bytes += bytes_processed

    total_gb = total_bytes / 1e9
    print(f"Total estimated: {total_gb:.3f} GB")

    return total_gb


def extract_table(client, table, sql, params, start_date, end_date):
    """Executes a query and saves its results as a Parquet file inside 'extract/'."""
    
    config = bigquery.QueryJobConfig(
        query_parameters=params,
        use_query_cache=False,
    )

    job = client.query(sql, job_config=config)
    result = job.to_arrow()

    filename = f"{table}_{start_date.strftime('%Y-%m-%d')}-{end_date.strftime('%Y-%m-%d')}.parquet"
    output_path = EXTRACT_DIR / filename
    pq.write_table(result, output_path)

    print(f"{table}: saved {result.num_rows} rows to {output_path}.")
    


def extract(start_date, end_date, dry_run, max_gb):
    """
    Estimates query costs and extracts BigQuery tables to Parquet files.
    PASSAR O CLIENT NO INIT, FICA MAIS FACIL DE TESTAR E VALIDAR
    """
    client = get_client()

    params = get_date_parameters(start_date, end_date)

    total_gb = estimate_queries_cost(client, params)

    if total_gb > max_gb:
        raise ValueError(
            f"Estimated {total_gb:.3f} GB exceeds the "
            f"maximum allowed {max_gb:.3f} GB."
        )

    if dry_run:
        print("\nDry-run complete. No files were extracted.")
        return

    EXTRACT_DIR.mkdir(parents=True, exist_ok=True)

    for table, sql_file in EXTRACT_QUERIES.items():
        sql = (SQL_DIR / sql_file).read_text()
        extract_table(client, table, sql, params, start_date, end_date)
