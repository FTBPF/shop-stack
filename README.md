  # Shop Stack

  Shop Stack is a Python-based ETL project that extracts data from Google BigQuery into Parquet files, loads it into a PostgreSQL database using SQLAlchemy, builds a DuckDB data warehouse, and provides analytical reports through a command-line interface (CLI).

  For a detailed explanation of the project's technical decisions and implementation choices, see `project/DECISIONS.md`.

  ## Requirements

  - Python 3.14+
  - [PostgreSQL](https://www.postgresql.org/)
  - [uv](https://docs.astral.sh/uv/)
  - Google Cloud project with access to BigQuery (for BigQuery extraction)

  ## Installation

  Clone the repository:

  ```bash
  git clone git@github.com:FTBPF/shop-stack.git
  cd shop-stack
  ```

  Install the project and its dependencies:

  ```bash
  uv sync
  ```

  ## Database Configuration

  Shop Stack uses PostgreSQL for data storage. The connection is configured through PostgreSQL environment variables.

  Configure the following variables according to your PostgreSQL setup:

  ```bash
  export PGHOST=
  export PGPORT=
  export PGUSER=
  export PGPASSWORD=
  export PGDATABASE=
  ```

  These variables are used by Shop Stack to determine where to connect and which credentials to use.

  For a complete list of available PostgreSQL environment variables and their descriptions, refer to the [PostgreSQL documentation - Environment Variables](https://www.postgresql.org/docs/current/libpq-envars.html).

  ## BigQuery Connection

  The `shop extract` command reads from the public dataset `bigquery-public-data.thelook_ecommerce`. The dataset is free to access, but query costs are billed to your own Google Cloud project, so you need a project with the BigQuery API enabled.

  1. Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install).

  2. Authenticate with Application Default Credentials, which the BigQuery Python client uses automatically:

     ```bash
     gcloud auth application-default login
     ```

  3. Set the project that will be billed for the queries:

     ```bash
     export SHOP_BQ_PROJECT=<your-gcp-project-id>
     ```

  If `SHOP_BQ_PROJECT` is not set, the extraction fails before any query is run.

  Before extracting, Shop Stack runs a dry run of each query to estimate how much data it will process. Estimates are reported in decimal gigabytes (1 GB = 10^9 bytes), the same unit BigQuery uses for billing. Run `shop extract --dry-run` to see the estimate without extracting anything.

  ## CLI Commands

  All commands can be executed using `uv run shop`, which runs the CLI within the project's virtual environment.
  It is also possible to activate first the virtual environment and then running the commands with `shop`.

  ### `shop db init`

  Creates the PostgreSQL database schema required by Shop Stack.

  ```bash
  uv run shop db init
  ```

  This command initializes the database tables and their constraints. It is intended to be used when setting up the database for the first time.

  ### `shop db drop`

  Drops the PostgreSQL database schema created by Shop Stack.

  ```bash
  uv run shop db drop
  ```

  This command removes the project tables from the database. Existing data stored in those tables will be lost.


  ### `shop extract`

  Extracts data from Google BigQuery and saves it as Parquet files inside the `extract/` directory

  ```bash
  uv run shop extract --from <start_date> --to <end_date>
  ```

  The extraction date range includes the start date (`--from`) but excludes the end date (`--to`). For example, to extract all data from January 2025, use `--from 2025-01-01 --to 2025-02-01`.

  #### Options

  | Option | Required | Description |
  |---|---|---|
  | `--from` | Yes | Start date of the extraction period. Must follow the YYYY-MM-DD format (e.g. 2025-01-01). |
  | `--to` | Yes | End date of the extraction period. Must follow the YYYY-MM-DD format (e.g. 2025-12-01). |
  | `--dry-run` | No | Estimates the extraction cost without creating any files. |
  | `--max-gb` | No | Maximum allowed estimated data processing in GB. Default is 5GB. | 

  The date range is inclusive of both the start and end dates.

  Before extracting data, the command estimates the amount of data processed by all BigQuery queries.
  
  The estimate is displayed in GB for each table, followed by the total estimated amount. GB is calculated using the decimal convention:
  
   - 1 GB = 1,000,000,000 bytes (1000**3).

  The dry run estimates the data processed without executing the queries or extracting the data.
  If the estimated amount exceeds `--max-gb`, the extraction is stopped.

  The extraction process:

  1. Connects to Google BigQuery.
  2. Estimates the amount of data processed by each query.
  3. Checks whether the estimated cost exceeds the configured maximum.
  4. Executes the extraction queries.
  5. Saves the results as Parquet files in the `extract/` directory.

  The generated filenames include the table name and extraction date range, for example:
   - users_2025-01-01_2025-12-31.parquet
   - orders_2025-01-01_2025-12-31.parquet
   - events_2025-01-01_2025-12-31.parquet

  ### `shop load`

  Loads the data into the PostgreSQL database.

  ```bash
  uv run shop load --source <source-directory>
  ```

  By default, the command reads the files from the `extract/` directory, which contains the Parquet files generated during the BigQuery extraction process.

  #### Options

  | Option | Required | Description |
  |---|---|---|
  | `--source` | No | Path to the directory containing the source files to be loaded. |

  #### Example

  Load data from the default `extract/` directory:

  ```bash
  uv run shop load 
  ```

  Load data from a different directory:

  ```bash
  uv run shop load --source fixtures/
  ```

  The loading process:

  1. Creates a load batch to track the execution.
  2. Reads matching CSV and Parquet files from the source directory.
  3. Loads the data into PostgreSQL using SQL MERGE statements (inserts new records and updates existing ones).
  4. Reports the number of records read, inserted and updated for each table.
  5. Marks the load batch as successful when the process completes.

  The loader identifies which database table each file belongs to through its filename prefix. For each target table, it searches for files following the naming convention `{table_name}*.csv` or `{table_name}*.parquet`.

  For example:

  - `users.csv` or `users.parquet` → loaded into the `users` table.
  - `products.csv` or `products.parquet` → loaded into the `products` table.
  - `orders.csv` or `orders.parquet` → loaded into the `orders` table.
  - `order_items.csv` or `order_items.parquet` → loaded into the `order_items` table.
  - `events.csv` or `events.parquet` → loaded into the `events` table.

  The `*` wildcard allows additional text in the filename, such as `users-2026-10-01.csv` or `users_part1.parquet`.

  The loader supports both CSV and Parquet formats. Files that do not match one of the expected table prefixes are ignored.

  The loader processes tables in a predefined order to respect foreign key dependencies between them. Parent tables must be loaded before the tables that reference them; otherwise, foreign key constraint violations may occur.

  The loading process supports the following tables:

  - `users`
  - `products`
  - `orders`
  - `order_items`
  - `events`

  This order is defined internally by the loader, so files do not need to be manually ordered in the source directory.
  
  The loader uses a single database transaction so that changes are rolled back if the loading process fails.


  ### `shop build`

  Builds the DuckDB data warehouse using the data stored in PostgreSQL.

  ```bash
  uv run shop build
  ```

  #### Options

  | Option | Required | Description |
  |---|---|---|
  | `--warehouse` | No | Name of the warehouse to create/rebuild. |

  The command creates or rebuilds the **warehouse.duckdb** database.

  The warehouse follows a star schema and contains the following tables:

   - dim_customer
   - dim_product
   - dim_date
   - fact_order_items
   - fact_events

  The build process:
  1. Attaches the PostgreSQL database to DuckDB.
  2. Creates the dimension and fact tables in DuckDB from PostgreSQL data.

  The warehouse is rebuilt from the data currently stored in PostgreSQL. Therefore, run `shop load` before `shop build` whenever new source data has been extracted.


  ### `shop report`

  Runs analytical reports against the DuckDB data warehouse.

  ```bash
  uv run shop report <report-name>
  ```

  #### Available reports

  | Report | Description |
  |---|---|
  | `revenue` | Monthly revenue. |
  | `margin` | Profit margin analysis. |
  | `returns` | Returned items by product category. |
  | `sources` | Analysis of traffic sources. |
  | `funnel` | Number of sessions reaching each shopping funnel stage and their conversion percentages. |
  | `retention` | Customer retention by acquisition cohort and subsequent months. |

  #### Options

  | Option | Required | Description |
  |---|---|---|
  | `--warehouse` | No | Path to the DuckDB warehouse. |

  Reports are executed using SQL queries stored in `sql/reports/`. Results are returned as pandas DataFrames and displayed in the terminal.

  ## Testing
  Database integration tests require a dedicated test database configured via `SHOP_TEST_DB_URL` (tables in this database will be dropped and recreated during test runs)
  
  Run the tests using pytest:

  ```bash
  export SHOP_TEST_DB_URL="postgresql+psycopg://user:password@localhost:5432/shop_stack_test"
  uv run pytest
  ```

  Tests cover the database operations, data loading, database constraints and expected failure scenarios.

  ## Project Structure

  ```text
  shop-stack/
  ├── src/
  │   └── shop_stack/
  │   │   ├── sql/
  │   │   ├── bigquery/
  │   │   │   └── extract/
  │   │   ├── postgres/
  │   │   │   ├── schema/
  │   │   │   └── merge/
  │   │   └── duckdb/
  │   │       ├── reports/
  │   │       └── warehouse.sql
  │   ├── db.py
  │   ├── extract.py
  │   ├── loading.py
  │   ├── reports.py
  │   ├── warehouse.py
  │   └── __init__.py
  ├── tests/
  ├── project/
  │   └── DECISIONS.md
  ├── extract/
  ├── fixtures/
  ├── pyproject.toml
  └── README.md
  ```

  - `sql/` – Contains SQL queries organized by database system and purpose: BigQuery extraction queries, PostgreSQL schema and merge scripts, and DuckDB warehouse and analytical report queries.
  - `db.py` – Database connection and schema management.
  - `extract.py` – BigQuery extraction and Parquet file generation.
  - `loading.py` – Data loading and ETL logic.
  - `warehouse.py` – Builds the DuckDB data warehouse by extracting and transforming data from PostgreSQL into a star schema.
  - `reports.py` – Executes analytical SQL reports against the DuckDB warehouse and returns the results.
  - `tests/` – Automated tests.
  - `project/DECISIONS.md` – Documents the technical decisions and implementation choices made throughout the project.
  - `extract/` – Parquet files generated during the extraction process.
  - `fixtures/` – Sample data files used for testing.

  ---
  Created by Francisco Figueiredo, 2026
