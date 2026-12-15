# Agency Weekly Campaign Reporting: Problem Statement

## Business context

A small digital marketing agency manages several client campaigns across paid search, paid social, display, and email channels. At the end of each week, an account manager needs a consistent view of spend, impressions, clicks, and leads by campaign, plus an overall summary for the reporting period.

## Current manual process

1. Download CSV exports from each advertising or campaign platform.
2. Open the files in spreadsheets and align column names and date formats.
3. Combine the campaign rows into one reporting sheet.
4. Check for missing dates, blank campaign names, invalid spend values, and malformed counts.
5. Calculate total spend, impressions, clicks, and leads.
6. Calculate CTR, CPC, and CPL, taking care not to divide by zero.
7. Group the results by campaign and prepare a client-facing weekly report.
8. Recheck totals and investigate rows that could not be interpreted.

## Problem

The process repeats every reporting period and relies on manual copying, formatting, and formula checks. This creates avoidable effort and increases the risk of duplicated rows, inconsistent calculations, and invalid source data being overlooked. When the source exports are not reconciled, the account manager may not know whether a report is complete.

No time-saving or error-rate claim is made here; those outcomes must be measured during a real pilot.

## Proposed first-stage automation

The Marketing Reporting Automation prototype accepts a campaign CSV export, validates the file and each row, stores accepted and rejected rows in PostgreSQL, prevents the exact same file from being imported twice, calculates overall and campaign-level CTR/CPC/CPL, and exports a CSV or Excel report.

Rejected rows remain traceable through their source row number and validation messages. A report can therefore be reviewed with an explicit understanding of which rows were accepted and rejected.

## Initial scope and boundaries

**In scope**

- One standardised CSV input format.
- Local PostgreSQL persistence.
- Repeatable import behaviour for identical file bytes.
- Row-level validation and rejection reporting.
- Date-range and campaign-level reporting.
- CSV and Excel exports.

**Out of scope for this prototype**

- Direct integrations with advertising-platform APIs.
- Automatic scheduled downloads.
- Client delivery by email.
- Dashboards, AI-generated recommendations, or budget optimisation.
- Multi-client access control and hosted production operations.

## Acceptance checks

- Importing the same file bytes twice does not increase batch, accepted-row, or rejected-row counts.
- Every source data row is accounted for as accepted or rejected.
- Aggregate totals match an independent manual calculation.
- CTR, CPC, and CPL use aggregate totals and handle zero denominators safely.
- The exported report contains an overall summary and campaign-level results.
- A reviewer can identify rejected source rows and their validation reasons.
