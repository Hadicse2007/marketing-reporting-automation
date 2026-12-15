# Marketing Reporting Automation

A Python and PostgreSQL application that imports marketing campaign CSV exports, validates source data, stores accepted and rejected records, prevents duplicate-file imports, calculates campaign performance metrics, and generates CSV and Excel reports.

This repository represents the **campaign reporting project** in the Week 5 AI Automation Engineer Career Roadmap. It uses synthetic campaign data for development, testing, and demonstration.

## Project Status

The campaign reporting prototype is implemented and locally verified.

### Implemented features

- CSV file-level and row-level validation.
- PostgreSQL persistence for import batches, accepted campaign records, and rejected rows.
- SHA-256 file fingerprinting for duplicate-import protection.
- Database-level uniqueness constraints for import batches.
- Atomic database transactions with rollback on persistence failures.
- Import row-count reconciliation.
- Overall and campaign-level CTR, CPC, and CPL calculations.
- CLI commands for importing campaign CSV files and generating reports.
- CSV and formatted Excel report exports.
- Rejected-row reporting with source row numbers and validation errors.
- Environment-based application configuration.
- Rotating application logs and sensitive-information redaction.
- Unit, database integration, and end-to-end pipeline tests.
- GitHub Actions CI workflow with a PostgreSQL service.

### Latest local verification

The Week 5 reporting update was verified locally on Windows with Python 3.14.6.

| Check | Result |
|---|---|
| Pytest | 74 passed |
| Ruff | All checks passed |
| Python compilation | Successful |
| Pip dependency check | No broken requirements |

These results reflect the local verification performed after the Week 5 reporting update. GitHub Actions verification should be checked separately on the corresponding pull request.

## What the Application Does

The application processes campaign CSV files through the following workflow:

```text
Campaign CSV
     |
     v
File and header validation
     |
     v
Row-level validation
     |
     +-----------------------------+
     |                             |
     v                             v
Accepted campaign rows       Rejected source rows
     |                             |
     +--------------+--------------+
                    |
                    v
           SHA-256 file fingerprint
                    |
                    v
           PostgreSQL transaction
                    |
           +--------+---------+
           |        |         |
           v        v         v
         Batch   Accepted  Rejections
         record   records   and reasons
                    |
                    v
             Import summary
                    |
                    v
          Date-range reporting
                    |
                    v
             CSV or Excel
                 export
```

A successfully processed file can contain both accepted and rejected rows.

Rejected rows are stored with their original values, source row numbers, and validation messages. Invalid rows are never silently discarded.

The import summary reports:

- Total rows processed.
- Accepted rows.
- Rejected rows.
- Import batch ID.
- Whether the file was imported or identified as a duplicate.

Campaign performance reports use accepted records only. Review the import summary and rejected-row details before distributing a report.

## Input CSV Format

The source CSV must contain the following six columns. Column order may vary, but column names must match.

| Column | Description | Validation |
|---|---|---|
| `date` | Campaign reporting date | Required; exact `YYYY-MM-DD` format |
| `campaign` | Campaign name | Required; cannot be blank |
| `spend` | Advertising cost | Finite, non-negative decimal |
| `impressions` | Number of impressions | Non-negative integer |
| `clicks` | Number of clicks | Non-negative integer |
| `leads` | Number of generated leads | Non-negative integer |

The importer accepts UTF-8 CSV files, including UTF-8 files with a byte-order mark (BOM).

### File-Level Validation

Importing stops if the source file:

- Does not exist.
- Is not a regular file.
- Is empty or has no header.
- Contains blank or duplicate column names.
- Has missing or unexpected columns.
- Contains malformed CSV syntax.
- Cannot be decoded as UTF-8.

### Row-Level Validation

Individual rows are rejected when they contain:

- Missing values.
- Invalid dates.
- Blank campaign names.
- Invalid or negative advertising spend.
- Invalid or negative impression, click, or lead counts.
- More values than the header defines.

Each rejected row retains:

- Its original source row number.
- The values read from the CSV.
- One or more validation error messages.

The import process enforces the following reconciliation rule:

```text
total_rows = accepted_rows + rejected_rows
```

## Database Design

The PostgreSQL schema is maintained in:

`sql/schema.sql`

The application uses three main tables.

| Table | Purpose |
|---|---|
| `campaign_import_batches` | Stores source filename, SHA-256 fingerprint, import timestamp, and row counts |
| `campaign_records` | Stores validated campaign records linked to their import batch |
| `campaign_import_rejections` | Stores rejected rows, original values in JSONB, and validation messages |

### Important Database Constraints

- Each import batch has a unique SHA-256 fingerprint.
- Total rows must equal accepted rows plus rejected rows.
- Advertising spend cannot be negative or non-finite.
- Impressions, clicks, and leads cannot be negative.
- Accepted records have unique `(import_batch_id, source_row_number)` pairs.
- Rejected records have unique `(import_batch_id, source_row_number)` pairs.
- Accepted and rejected records reference their parent import batch through foreign keys.
- Deleting an import batch cascades to its associated records.

Indexes support campaign-date and campaign-name/date reporting queries.

### Duplicate-File Protection

The importer calculates a SHA-256 hash from the original source file bytes.

The database enforces uniqueness on this hash.

If the exact same file bytes are imported again:

- The existing import batch is returned.
- No new import batch is created.
- No additional accepted records are inserted.
- No additional rejected records are inserted.

This is **file-level idempotency**.

Two files containing equivalent campaign values but different bytes, such as different line endings or encoding, have different hashes and are treated as separate imports.

### Transaction Management

The CSV is validated before database persistence begins.

The following operations are performed within one database transaction:

1. Create the import batch.
2. Insert accepted campaign records.
3. Insert rejected campaign records.
4. Verify row-count reconciliation.
5. Commit the transaction.

If persistence fails or inserted row counts do not match the validated counts, the transaction is rolled back.

This prevents partially persisted imports.

## Campaign Performance Metrics

The application calculates metrics from aggregate campaign totals rather than averaging individual record ratios.

| Metric | Formula | Zero Denominator |
|---|---|---|
| CTR (%) | `clicks / impressions * 100` | N/A |
| CPC | `spend / clicks` | N/A |
| CPL | `spend / leads` | N/A |

Definitions:

- **CTR:** Click-through rate.
- **CPC:** Cost per click.
- **CPL:** Cost per lead.

Python's `Decimal` type is used for monetary calculations and ratios.

When a denominator is zero, the corresponding metric is represented as `None`, rather than incorrectly reporting zero.

CSV export values are rounded to two decimal places.

Excel reports contain two worksheets:

- `Summary`: Overall campaign performance.
- `Campaigns`: Individual campaign performance.

## Sample Data and Manual Calculation

The repository includes:

`data/week5_sample_campaigns.csv`

This file contains six synthetic campaign records covering 1–3 November 2026.

The independently calculated expected totals are:

| Metric | Expected Value |
|---|---:|
| Total Spend | 561.75 |
| Total Impressions | 27,700 |
| Total Clicks | 1,215 |
| Total Leads | 105 |
| CTR | 4.39% |
| CPC | 0.46 |
| CPL | 5.35 |

The calculations are:

```text
CTR = (1,215 / 27,700) * 100
    = 4.39%

CPC = 561.75 / 1,215
    = 0.46

CPL = 561.75 / 105
    = 5.35
```

The automated sample-data tests verify these expected totals and the rounded CSV export values.

## Local Setup (Windows PowerShell)

Run all commands from the repository root.

### 1. Create and Activate a Virtual Environment

```powershell
py -3.14 -m venv .venv

.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip

python -m pip install -e . -r requirements.txt
```

### 2. Configure Environment Variables

Create a local environment file:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and replace the placeholder password with your local PostgreSQL password.

Example configuration:

```dotenv
DATABASE_URL=postgresql://marketing_reporting_user:YOUR_PASSWORD@localhost:5432/marketing_reporting_db

TEST_DATABASE_URL=postgresql://marketing_reporting_user:YOUR_PASSWORD@localhost:5432/marketing_reporting_test_db

APP_ENV=development

LOG_LEVEL=INFO

LOG_FILE=logs/marketing_reporting.log
```

Keep development and test databases separate.

The integration-test fixture requires `TEST_DATABASE_URL` to point to:

`marketing_reporting_test_db`

Never commit `.env` or real database credentials.

### 3. Create the PostgreSQL Role and Databases

Using a PostgreSQL administrator account, run the following SQL once.

Choose a secure local password.

```sql
CREATE ROLE marketing_reporting_user
    WITH LOGIN PASSWORD 'YOUR_PASSWORD';

CREATE DATABASE marketing_reporting_db
    OWNER marketing_reporting_user;

CREATE DATABASE marketing_reporting_test_db
    OWNER marketing_reporting_user;
```

If the role or databases already exist, do not run the corresponding `CREATE` statements again.

### 4. Apply the Database Schema

Apply the schema to both databases:

```powershell
psql "postgresql://marketing_reporting_user:YOUR_PASSWORD@localhost:5432/marketing_reporting_db" -f sql/schema.sql

psql "postgresql://marketing_reporting_user:YOUR_PASSWORD@localhost:5432/marketing_reporting_test_db" -f sql/schema.sql
```

Replace `YOUR_PASSWORD` with the password configured for your PostgreSQL role.

## Run the Application

The package is installed in editable mode. Commands can be executed from the repository root.

### View Available Commands

```powershell
python -m marketing_reporting --help
```

### Import Campaign Data

Import a CSV file:

```powershell
python -m marketing_reporting import data/week5_sample_campaigns.csv
```

To display rejected source row numbers and validation reasons:

```powershell
python -m marketing_reporting import data/week5_sample_campaigns.csv --show-rejections
```

The import summary displays the batch ID, total rows, accepted rows, and rejected rows.

If the same file bytes have already been imported, the application reports that the existing batch was reused.

**Important:** If your development database already contains previously imported sample data, do not repeatedly import a different sample file into that database without checking its SHA-256 fingerprint and the expected reporting totals.

Use a separate empty development database for a fresh demonstration when necessary.

### Generate a CSV Report

```powershell
python -m marketing_reporting report `
    --start-date 2026-11-01 `
    --end-date 2026-11-03 `
    --format csv `
    --output reports/sample_campaign_report.csv
```

### Generate an Excel Report

```powershell
python -m marketing_reporting report `
    --start-date 2026-11-01 `
    --end-date 2026-11-03 `
    --format excel `
    --output reports/sample_campaign_report.xlsx
```

If `--output` is omitted, the report is saved under `reports/` using a date-based filename.

The generated `reports/` directory and application logs are excluded from Git through `.gitignore`.

## Week 5 SQL Practice: JOIN and GROUP BY

The repository includes:

`sql/week5_reporting_practice.sql`

Run the queries after applying `sql/schema.sql` and importing the sample campaign CSV.

### JOIN

The first query joins:

- `campaign_records`
- `campaign_import_batches`

The relationship is:

```sql
campaign_records.import_batch_id =
campaign_import_batches.id
```

This allows campaign records to be retrieved together with their original import batch information.

### GROUP BY

The second query groups campaign records by `campaign_name`.

It calculates:

- Record count.
- Total spend.
- Total impressions.
- Total clicks.
- Total leads.
- CTR.
- CPC.
- CPL.

`SUM()` calculates aggregate values, while `COUNT()` counts records.

`NULLIF()` prevents division-by-zero errors.

### JOIN and GROUP BY Together

The third query combines both operations to calculate accepted campaign totals by their source import batch.

### Learning Exercise

Practise explaining these concepts without referring to the SQL file:

1. What is the purpose of a JOIN?
2. Why do we join `campaign_records` with `campaign_import_batches`?
3. What is the relationship between the two tables?
4. What does GROUP BY do?
5. Why do we use SUM() and COUNT()?
6. Why is NULLIF() important in performance metric calculations?

## Quality Checks and Testing

A local PostgreSQL server must be running.

The project-root `.env` must contain a valid `TEST_DATABASE_URL`, and the test database must have the required schema applied before running database integration tests.

Run the complete test suite:

```powershell
python -m pytest -v
```

Run Ruff:

```powershell
python -m ruff check src tests
```

Compile Python source and test files:

```powershell
python -m compileall -q src tests
```

Check installed dependencies:

```powershell
python -m pip check
```

### Latest Verified Results

The Week 5 reporting update was locally verified with the following results:

```text
74 passed

All checks passed!

No broken requirements found.
```

Python compilation also completed successfully.

These are local verification results. GitHub Actions results should be reviewed independently on the corresponding pull request.

### GitHub Actions CI

The repository includes:

`.github/workflows/ci.yml`

The workflow is configured to run on pushes and pull requests targeting `main`.

It performs the following steps:

1. Checks out the repository.
2. Sets up Python 3.14.6.
3. Starts a PostgreSQL 16 service.
4. Installs application and testing dependencies.
5. Initializes the test database schema.
6. Checks installed dependencies.
7. Compiles Python files.
8. Runs Ruff.
9. Executes the pytest suite.

The PostgreSQL service allows database integration tests to run in the CI environment without relying on a developer's local database.

### Database Test Isolation

The database test fixture:

- Loads the project-root `.env`.
- Requires `TEST_DATABASE_URL`.
- Verifies the expected test database name.
- Checks that the required tables exist.
- Opens a PostgreSQL transaction for each test.
- Rolls back the transaction during cleanup.

Development database access is not permitted through the integration-test fixture.

## Project Structure

```text
marketing-reporting-automation/
|
├── .github/
│   └── workflows/
│       └── ci.yml
|
├── data/
│   └── week5_sample_campaigns.csv
|
├── docs/
│   ├── agency_reporting_problem_statement.md
│   └── week5_completion_checklist.md
|
├── sql/
│   ├── schema.sql
│   └── week5_reporting_practice.sql
|
├── src/
│   └── marketing_reporting/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── config.py
│       ├── csv_importer.py
│       ├── database.py
│       ├── import_service.py
│       ├── logging_config.py
│       ├── metrics.py
│       ├── report_exporter.py
│       ├── reporting.py
│       └── repositories.py
|
├── tests/
│   ├── conftest.py
│   ├── test_cli.py
│   ├── test_config.py
│   ├── test_csv_importer.py
│   ├── test_database.py
│   ├── test_full_pipeline.py
│   ├── test_import_service.py
│   ├── test_import_service_integration.py
│   ├── test_logging_config.py
│   ├── test_metrics.py
│   ├── test_report_exporter.py
│   ├── test_reporting.py
│   ├── test_repositories.py
│   └── test_sample_campaigns.py
|
├── .env.example
├── .gitignore
├── pyproject.toml
├── README.md
└── requirements.txt
```

## Week 5 Deliverables

This repository is the campaign-reporting workstream of Week 5.

Supporting documentation:

- [Agency Reporting Problem Statement](docs/agency_reporting_problem_statement.md)
- [Week 5 Completion Checklist](docs/week5_completion_checklist.md)
- [SQL JOIN and GROUP BY Practice](sql/week5_reporting_practice.sql)

The Week 5 roadmap also includes a separate lead-event tracking workstream. That work belongs to the lead-management project and is not implemented in this campaign-reporting repository.

## Scope and Limitations

This repository focuses on importing, validating, storing, analysing, and exporting marketing campaign performance data.

The following features are outside the current implementation scope:

- Advertising-platform API integrations.
- Automatic campaign data downloads.
- A web dashboard or REST API.
- Scheduled report generation.
- Email notifications and automated report delivery.
- Approval workflows.
- AI-generated campaign explanations or optimisation recommendations.
- Hosted production deployment.
- Cloud database operations.

These features should only be described as implemented after they have been developed and tested.

The current reporting prototype is designed for local development, testing, and portfolio demonstration.

## Data and Security

All included campaign records are synthetic.

They do not represent actual client data or live advertising-platform exports.

Use only data you are authorised to process.

Security practices:

- Keep database credentials in `.env` or an approved secrets manager.
- Never commit real credentials.
- Do not expose database URLs or API keys in logs.
- Avoid sharing sensitive information in screenshots or demonstrations.
- Keep development and test databases separate.

---

**Project:** Marketing Reporting Automation

**Technology:** Python, PostgreSQL, Psycopg, pytest, Ruff, openpyxl, GitHub Actions

**Roadmap:** AI Automation Engineer Career Roadmap — Week 5

**Project Type:** Campaign Reporting Automation Prototype
