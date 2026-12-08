import datetime as dt
import os
from pathlib import Path

import pyarrow.parquet as pq
from google.cloud import bigquery

EXTRACT_DIR = Path("extract")

EXTRACT_QUERIES = {
    "users": """
        SELECT
            id,
            first_name,
            country,
            traffic_source,
            created_at
        FROM `bigquery-public-data.thelook_ecommerce.users`
    """,

    "products": """
        SELECT
            id,
            name,
            category,
            brand,
            department,
            cost,
            retail_price
        FROM `bigquery-public-data.thelook_ecommerce.products`
    """,

    "orders": """
        SELECT
            order_id,
            user_id,
            status,
            created_at
        FROM `bigquery-public-data.thelook_ecommerce.orders`
        WHERE created_at >= @start_date AND created_at < @end_date
    """,

    "order_items": """
        SELECT
            oi.id,
            oi.order_id,
            oi.product_id,
            oi.status,
            oi.created_at,
            oi.sale_price
        FROM `bigquery-public-data.thelook_ecommerce.order_items` AS oi
        JOIN `bigquery-public-data.thelook_ecommerce.orders` AS o ON oi.order_id = o.order_id
        WHERE o.created_at >= @start_date AND o.created_at < @end_date
    """,

    "events": """
        SELECT
            id,
            user_id,
            session_id,
            sequence_number,
            created_at,
            event_type
        FROM `bigquery-public-data.thelook_ecommerce.events`
        WHERE created_at >= @start_date AND created_at < @end_date
    """,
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

    for table, sql in EXTRACT_QUERIES.items():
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

    filename = f"{table}_{start_date.strftime("%Y-%m-%d")}-{end_date.strftime("%Y-%m-%d")}.parquet"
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

    for table, sql in EXTRACT_QUERIES.items():
        extract_table(client, table, sql, params, start_date, end_date)
