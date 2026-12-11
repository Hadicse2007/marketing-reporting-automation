
# Marketing Reporting Automation

A Python and PostgreSQL project for importing, validating, and analyzing digital marketing campaign data.

The goal is to turn campaign CSV exports into reliable performance reports using repeatable data processing and SQL calculations.

## Project Goals

- Import campaign data from CSV files.
- Validate campaign records before database insertion.
- Store valid campaign data in PostgreSQL.
- Calculate marketing performance metrics.
- Prevent duplicate imports from changing report totals.
- Report invalid records with clear error reasons.
- Generate simple campaign performance reports.

## Campaign Data

The project uses synthetic campaign data for development and testing.

The CSV input contains:

| Field | Description |
|---|---|
| date | Campaign reporting date |
| campaign | Campaign name |
| spend | Advertising cost |
| impressions | Total impressions |
| clicks | Total clicks |
| leads | Total generated leads |

## Performance Metrics

**Click-Through Rate (CTR)**

CTR = (Clicks / Impressions) × 100

**Cost Per Click (CPC)**

CPC = Spend / Clicks

**Cost Per Lead (CPL)**

CPL = Spend / Leads

Metrics with a zero denominator will be reported as unavailable rather than treated as zero.

## Data Quality Rules

- Required fields must be present.
- Dates must follow the expected format.
- Spend must be a valid non-negative amount.
- Impressions, clicks, and leads must be non-negative integers.
- Invalid records must be reported rather than silently discarded.
- Re-importing the same data must not increase report totals.

## Planned Processing Flow

CSV Import → Validation → PostgreSQL Storage → SQL Calculations → Marketing Report

## Project Structure

```text
data/
sql/
src/marketing_reporting/
tests/
```

## Project Status

Initial project setup is in progress.

Database schema, import functionality, validation, reporting logic, and automated tests will be added in subsequent development milestones.

## Data Disclaimer

All included campaign records are synthetic and are not actual client or advertising platform data.
