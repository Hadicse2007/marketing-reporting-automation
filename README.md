# Marketing Reporting Automation

A Python and PostgreSQL project for importing, validating, storing, and
calculating performance metrics from digital marketing campaign CSV
files.

The current implementation focuses on reliable batch imports, row-level
data-quality reporting, duplicate-file protection, and deterministic
campaign metrics. It uses synthetic campaign data for development and
testing.

## Project Status

The foundation and database-import milestones are implemented.

-   CSV parsing and validation are implemented.
-   Accepted campaign rows and rejected rows are persisted in
    PostgreSQL.
-   Import batches are tracked with a SHA-256 file fingerprint.
-   Re-importing the same file bytes does not insert the batch again.
-   Database writes for a batch are committed or rolled back together.
-   Per-record and aggregate CTR, CPC, and CPL calculations are
    implemented.
-   Automated tests, Ruff checks, Python compilation, and dependency
    checks have been run successfully in the current development
    environment.

**Current local verification:** the latest terminal output shared for
this project reported `43 passed`, Ruff reported `All checks passed!`,
`compileall` completed without errors, and `pip check` reported no
broken requirements.

The project does not yet include a dashboard, scheduled imports, a
report-file exporter, a web API, or automated delivery of reports.
Metrics are currently calculated in Python; the database schema does not
define SQL reporting views.

## What the Project Does

1.  Reads campaign CSV files.
2.  Checks the CSV header and validates each data row.
3.  Separates valid campaign records from rejected rows.
4.  Calculates a SHA-256 fingerprint for the source file.
5.  Creates an import-batch record in PostgreSQL unless the same file
    has already been imported.
6.  Stores accepted rows and rejected-row details in the same database
    transaction.
7.  Retrieves accepted records and calculates campaign metrics.

## Input CSV Format

The CSV must contain these six columns. The columns may appear in a
different order, but their names must match:

  -----------------------------------------------------------------------
  Column                  Description             Validation
  ----------------------- ----------------------- -----------------------
  `date`                  Campaign reporting date Required; exact
                                                  `YYYY-MM-DD` format

  `campaign`              Campaign name           Required; cannot be
                                                  blank

  `spend`                 Advertising cost        Finite, non-negative
                                                  decimal

  `impressions`           Number of impressions   Non-negative integer

  `clicks`                Number of clicks        Non-negative integer

  `leads`                 Number of generated     Non-negative integer
                          leads
  -----------------------------------------------------------------------

Example only (synthetic data):

``` csv
date,campaign,spend,impressions,clicks,leads
2026-01-01,Example Search Campaign,125.50,10000,250,12
2026-01-01,Example Social Campaign,80.00,7500,180,9
```

The importer reads UTF-8 files, including UTF-8 files with a byte-order
mark (BOM).

### File-level validation

The import is stopped if the file is missing, is not a regular file, is
empty or has no header, has blank or duplicate column names, has missing
or unexpected columns, contains malformed CSV syntax, or cannot be
decoded as UTF-8.

### Row-level validation

Each data row is checked independently. The importer records validation
errors for rows with missing values, invalid dates, blank campaign
names, invalid or negative spend, invalid or negative counts, or more
values than the header defines.

A rejected row is retained with its source row number, raw field values,
and one or more error messages. Invalid rows are not silently discarded.

## Import and Persistence Design

The import flow is:

``` text
Campaign CSV
    |
    v
Header and file validation
    |
    v
Row-level validation
    |
    +--------------------------+
    |                          |
    v                          v
Accepted CampaignRecord    RejectedRow
    |                          |
    +------------+-------------+
                 |
                 v
        SHA-256 file fingerprint
                 |
                 v
       PostgreSQL transaction
                 |
       +---------+----------+
       |         |          |
       v         v          v
     Batch    Accepted   Rejections
     record    records    and errors
       |         |          |
       +---------+----------+
                 |
                 v
        Import outcome summary
```

### Duplicate-file protection

The importer calculates SHA-256 from the source file bytes in chunks,
rather than loading the entire file into memory for hashing.

The `file_sha256` column in `campaign_import_batches` has a unique
constraint. The repository inserts a batch using
`ON CONFLICT (file_sha256) DO NOTHING`. If the same file bytes have
already been imported, the service returns the existing batch details
with `is_duplicate=True` and does not insert another set of campaign or
rejection rows.

This is file-level idempotency: files with identical bytes are treated
as duplicates. Files that contain equivalent campaign data but differ in
their bytes (for example, because of different line endings or encoding)
have different hashes.

### Transaction handling

CSV parsing and validation happen before the database transaction
begins. Once validation is complete, the service uses one PostgreSQL
connection context for the batch record, accepted campaign rows, and
rejected-row details.

The service checks that the inserted accepted and rejected row counts
match the validation results. If a database write or reconciliation
check raises an exception, the transaction is rolled back. A successful
connection context exit commits the transaction.

The import outcome includes:

  Field               Meaning
  ------------------- ---------------------------------------------
  `batch_id`          Database ID of the import batch
  `file_sha256`       SHA-256 fingerprint of the source file
  `source_filename`   Original filename
  `total_rows`        Number of data rows processed
  `accepted_rows`     Number of valid rows persisted
  `rejected_rows`     Number of invalid rows persisted
  `is_duplicate`      Whether this file had already been imported

The row-count reconciliation rule is:

``` text
total_rows = accepted_rows + rejected_rows
```

## PostgreSQL Schema

The schema is maintained in `sql/schema.sql`.

  -----------------------------------------------------------------------
  Table                               Purpose
  ----------------------------------- -----------------------------------
  `campaign_import_batches`           Source filename, SHA-256
                                      fingerprint, import timestamp, and
                                      total/accepted/rejected counts

  `campaign_records`                  Validated campaign rows, linked to
                                      their import batch

  `campaign_import_rejections`        Rejected source rows, original
                                      values in JSONB, and validation
                                      messages
  -----------------------------------------------------------------------

Database safeguards include:

-   A unique SHA-256 fingerprint for each import batch.
-   A check constraint reconciling total, accepted, and rejected row
    counts.
-   Non-negative constraints for spend, impressions, clicks, and leads.
-   A unique `(import_batch_id, source_row_number)` constraint for
    accepted rows and rejected rows.
-   Foreign keys from campaign and rejection rows to their import batch.
-   Indexes on campaign date and on campaign name plus date.

Deleting an import batch cascades to its accepted and rejected rows.

## Performance Metrics

Metrics are implemented in `src/marketing_reporting/metrics.py` and use
Python's `Decimal` for monetary and ratio calculations.

  --------------------------------------------------------------------------------
  Metric                  Formula                          Result
  ----------------------- -------------------------------- -----------------------
  Click-through rate      `(clicks / impressions) × 100`   Percentage
  (CTR)

  Cost per click (CPC)    `spend / clicks`                 Spend per click

  Cost per lead (CPL)     `spend / leads`                  Spend per lead
  --------------------------------------------------------------------------------

A metric is returned as `None` when its denominator is zero. It is not
reported as zero.

Two calculation levels are available:

-   `calculate_campaign_metrics(record)` calculates metrics for one
    `CampaignRecord`.
-   `summarize_campaigns(records)` totals spend, impressions, clicks,
    and leads across the supplied records, then calculates CTR, CPC, and
    CPL from those totals.

The aggregate metrics are calculated from the combined totals, not by
taking a simple average of each row's ratios.
`CampaignSummary.campaign_count` is the number of records processed by
the function; it is not a distinct count of campaign names.

## Requirements

-   Python environment compatible with the configured Python 3.14 Ruff
    target.
-   PostgreSQL.
-   `psql` command-line client for applying the schema (or another
    PostgreSQL client).
-   Dependencies listed in `requirements.txt`.

Main dependencies:

  Package             Purpose
  ------------------- -------------------------------------
  `psycopg[binary]`   PostgreSQL connectivity
  `python-dotenv`     Loading local environment variables
  `pytest`            Automated tests
  `ruff`              Linting and import checks

## Local Setup (PowerShell)

Run the following commands from the repository root.

### 1. Create and activate a virtual environment

``` powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If the Python launcher does not expose `-3.14` on your machine, use the
Python version installed for your development environment.

### 2. Configure environment variables

Create a local `.env` file from the example:

``` powershell
Copy-Item .env.example .env
```

Edit `.env` and set the real PostgreSQL credentials. The example file
contains:

``` dotenv
DATABASE_URL=postgresql://marketing_reporting_user:replace_with_password@localhost:5432/marketing_reporting_db
TEST_DATABASE_URL=postgresql://marketing_reporting_user:replace_with_password@localhost:5432/marketing_reporting_test_db
```

Use separate development and test databases. Do not point
`TEST_DATABASE_URL` at a development or production database. The
integration-test fixture explicitly checks that the connected database
is named `marketing_reporting_test_db`.

Do not commit `.env` or real credentials.

### 3. Create the PostgreSQL role and databases

Using a PostgreSQL administrator account, create the application role
and the two databases. Replace the example password with a secure local
password:

``` sql
CREATE ROLE marketing_reporting_user
    WITH LOGIN PASSWORD 'replace_with_password';

CREATE DATABASE marketing_reporting_db
    OWNER marketing_reporting_user;

CREATE DATABASE marketing_reporting_test_db
    OWNER marketing_reporting_user;
```

If the role or databases already exist, do not run the corresponding
`CREATE` statement again; use the existing local setup or create a
dedicated test database with the expected name.

### 4. Apply the schema to both databases

The test fixture checks that the required tables already exist; it does
not create them. Apply the schema to the development database and the
dedicated test database.

``` powershell
psql "postgresql://marketing_reporting_user:YOUR_PASSWORD@localhost:5432/marketing_reporting_db" -f sql/schema.sql

psql "postgresql://marketing_reporting_user:YOUR_PASSWORD@localhost:5432/marketing_reporting_test_db" -f sql/schema.sql
```

Replace `YOUR_PASSWORD` with the password used for the PostgreSQL role.
These connection strings are examples; use the host, port, username, and
password configured for your PostgreSQL installation.

## Import a CSV File

The repository uses a `src/` layout. For direct local execution from
PowerShell, set `PYTHONPATH` to `src`:

``` powershell
$env:PYTHONPATH = "src"
```

Then run the import service with the path to your CSV file:

``` powershell
python -c "from marketing_reporting.import_service import CampaignImportService; print(CampaignImportService().import_file('path/to/campaigns.csv'))"
```

Replace `path/to/campaigns.csv` with the actual path to your input file.

A successful first import returns an outcome with `is_duplicate=False`.
Importing the exact same file bytes again returns the existing batch
with `is_duplicate=True`.

## Calculate Metrics for an Imported Batch

The repository can retrieve accepted records for a batch. The metrics
module can then calculate the aggregate summary:

``` python
from marketing_reporting.database import get_connection
from marketing_reporting.import_service import CampaignImportService
from marketing_reporting.metrics import summarize_campaigns
from marketing_reporting.repositories import CampaignRepository

outcome = CampaignImportService().import_file("path/to/campaigns.csv")

with get_connection() as connection:
    records = CampaignRepository.list_by_batch(
        connection,
        outcome.batch_id,
    )

summary = summarize_campaigns(records)
print(summary)
```

Run this snippet from the repository root with `PYTHONPATH=src` set, and
with `.env` configured. It prints the Python summary object; it does not
create a formatted report file.

## Automated Tests and Quality Checks

The project uses pytest. Database-backed tests require a running
PostgreSQL server, a correctly configured `TEST_DATABASE_URL`, and the
schema applied to the dedicated test database.

Run the test suite:

``` powershell
python -m pytest -v
```

Run Ruff:

``` powershell
python -m ruff check src tests
```

Compile the source and tests:

``` powershell
python -m compileall -q src tests
```

Check installed dependency compatibility:

``` powershell
python -m pip check
```

The database fixture:

-   Loads the project-root `.env` file.
-   Requires `TEST_DATABASE_URL`.
-   Verifies the configured database name is
    `marketing_reporting_test_db`.
-   Verifies the required import tables exist.
-   Wraps each database test in a transaction and rolls it back during
    cleanup.

The latest local verification shared for this project reported 43
passing tests and successful Ruff, compilation, and dependency checks.
Re-run the commands above after making changes.

## Project Structure

``` text
.
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
├── sql/
│   └── schema.sql
├── src/
│   └── marketing_reporting/
│       ├── csv_importer.py
│       ├── database.py
│       ├── import_service.py
│       ├── metrics.py
│       └── repositories.py
└── tests/
    ├── conftest.py
    ├── test_csv_importer.py
    ├── test_database.py
    ├── test_import_service.py
    ├── test_import_service_integration.py
    └── test_repositories.py
```

## Current Scope and Next Steps

Implemented:

-   CSV file and row validation.
-   PostgreSQL connection configuration.
-   Import-batch, accepted-row, and rejected-row repositories.
-   Atomic CSV import persistence.
-   SHA-256 duplicate-file detection.
-   Per-record and aggregate marketing metrics.
-   Unit and database integration tests.

Not yet implemented:

-   A command-line interface with argument parsing.
-   A formatted CSV, Excel, PDF, or HTML report exporter.
-   SQL reporting views or materialized views.
-   Scheduled imports or workflow orchestration.
-   A dashboard or web API.
-   Automated report delivery and approval.

These are potential future milestones; they should not be described as
current capabilities until implemented and tested.

## Data Disclaimer

The project is developed with synthetic campaign data. Example campaign
names, dates, and figures in this README are illustrative only and are
not actual client, advertising-platform, or business-performance data.
Use only data you are authorized to process.
