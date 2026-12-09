import datetime as dt
import os
from pathlib import Path

import pyarrow.parquet as pq

from google.cloud import bigquery

EXTRACT_DIR = Path("extract")

SQL_DIR = Path(__file__).parent / "sql" / "bigquery" / "extraction"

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
    """
    return [
        bigquery.ScalarQueryParameter("start_date", "TIMESTAMP", start_date),
        bigquery.ScalarQueryParameter("end_date", "TIMESTAMP", end_date)
    ]


def estimate_queries_cost(client, sql, params):
    """
    Estimates the data processed by a query in bytes.
    """
    config = bigquery.QueryJobConfig(
        query_parameters=params,
        dry_run=True,
        use_query_cache=False,
    )
    job = client.query(sql, job_config=config)

    return job.total_bytes_processed


def extract_table(client, table, sql, params, start_date, end_date):
    """Executes a query and saves its results as a Parquet file inside 'extract/'."""
    
    config = bigquery.QueryJobConfig(
        query_parameters=params,
        use_query_cache=False,
    )

    job = client.query(sql, job_config=config)
    result = job.to_arrow()

    filename = f"{table}_{start_date.strftime('%Y-%m-%d')}_{end_date.strftime('%Y-%m-%d')}.parquet"
    output_path = EXTRACT_DIR / filename
    pq.write_table(result, output_path)

    print(f"{table}: saved {result.num_rows} rows to {output_path}.")
    


def extract(client, start_date, end_date, dry_run, max_gb):
    """
    Estimates query costs and extracts BigQuery tables to Parquet files.
    """
    params = get_date_parameters(start_date, end_date)

    query_costs = {}
    total_bytes = 0

    for table, sql_file in EXTRACT_QUERIES.items():
        sql = (SQL_DIR / sql_file).read_text()
        bytes_processed = estimate_queries_cost(client, sql, params)

        query_costs[table] = bytes_processed
        total_bytes += bytes_processed
    
    total_gb = total_bytes / 1e9

    if total_gb > max_gb:
        raise ValueError(
            f"Estimated {total_gb:.3f} GB exceeds the "
            f"maximum allowed {max_gb:.3f} GB."
        )

    if dry_run:
        return query_costs, total_gb

    EXTRACT_DIR.mkdir(parents=True, exist_ok=True)

    for table, sql_file in EXTRACT_QUERIES.items():
        sql = (SQL_DIR / sql_file).read_text()
        extract_table(client, table, sql, params, start_date, end_date)

    return query_costs, total_gb
