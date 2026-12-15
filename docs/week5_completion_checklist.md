# Week 5 Completion Checklist

This roadmap week has two separate project workstreams. Keep their databases and repositories separate.

## A. Lead project: durable lead and event tracking (Days 1–3)

The separately supplied lead-related source files show:

- A `create_lead_with_event` service that inserts a lead and its first event within one database transaction.
- Duplicate `event_id` handling that returns the existing lead and does not create another event.
- A lead processing status field and an `external_crm_id` field read by the repository.
- Repository and service tests for event creation, lookup, duplicate event replay, and rollback if event insertion fails.

**Not verified from the supplied files:**

- The matching lead-project SQL schema and constraints were not included with the current Marketing Reporting Automation archive.
- The test fixture used by the lead repository tests was not included as a matching lead-project fixture.
- A repository method to persist/update `external_crm_id` was not present in the supplied `lead_repository.py`.

Do not mark the lead-project workstream fully complete until its own complete repository, schema, and database-backed tests are checked. It is intentionally not merged into the campaign reporting schema.

## B. Marketing reporting project (Days 4–6)

- [x] Import the sample campaign CSV.
- [x] Validate dates, required fields, numeric values, and row shape.
- [x] Persist accepted and rejected rows with source-row references.
- [x] Reconcile total, accepted, and rejected row counts.
- [x] Prevent identical file bytes from creating another import batch.
- [x] Calculate overall and campaign-level spend, impressions, clicks, leads, CTR, CPC, and CPL.
- [x] Export CSV and Excel reports.
- [x] Add a repeat-import integration assertion that database counts remain unchanged.
- [x] Add an automated test for the sample dataset's independently calculated totals.
- [x] Add a CLI import summary and optional rejected-row details.
- [x] Document the schema and local setup.

## C. SQL practice and career task (Day 7)

- [x] Add executable examples for JOIN and GROUP BY in `sql/week5_reporting_practice.sql`.
- [x] Add a short agency weekly-reporting problem statement.
- [ ] Explain, without notes, the join key and what one result row represents.
- [ ] Explain, without notes, how GROUP BY changes the result grain and why `NULLIF` is used for zero denominators.

## Final verification still required on the learner's Windows/PostgreSQL environment

Run the full local test suite, Ruff, compilation, dependency checks, and the two CLI commands in the README. The database-backed end-to-end test must run against the dedicated `marketing_reporting_test_db`.

The supplied archive could not be fully re-run in this environment because it did not include `.env`, a PostgreSQL server, or the installed Psycopg/Ruff packages. Static compilation and the isolated non-database tests were run separately; do not interpret that as a full database/CI pass.
