from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from psycopg import Connection

from marketing_reporting.import_service import CampaignImportService
from marketing_reporting.reporting import generate_campaign_report
from marketing_reporting.repositories import (
    CampaignRepository,
    ImportBatchRepository,
    RejectionRepository,
)

CSV_CONTENT = (
    "date,campaign,spend,impressions,clicks,leads\n"
    "2026-11-30,Outside Range,999.00,1000,100,10\n"
    "2026-12-01,Alpha Search,100.00,1000,100,10\n"
    "2026-12-02,Alpha Search,20.00,500,50,5\n"
    "2026-12-03,Beta Social,30.00,1500,150,15\n"
    "invalid-date,Rejected Campaign,-10.00,500,25,2\n"
)


class SavepointConnection:
    """Run service writes in a savepoint inside the fixture transaction."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection
        self._transaction: Any = None

    def __enter__(self) -> Connection:
        self._transaction = self._connection.transaction()
        self._transaction.__enter__()
        return self._connection

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ) -> bool | None:
        assert self._transaction is not None
        return self._transaction.__exit__(
            exc_type,
            exc_value,
            traceback,
        )


def _decimal(value: object) -> Decimal:
    return Decimal(str(value))


def test_full_pipeline_imports_reports_and_exports(
    db_connection: Connection,
    tmp_path: Path,
) -> None:
    source = tmp_path / "campaigns.csv"
    source.write_text(CSV_CONTENT, encoding="utf-8")

    service = CampaignImportService(
        connection_factory=lambda: SavepointConnection(db_connection),
    )

    first_outcome = service.import_file(source)
    duplicate_outcome = service.import_file(source)

    assert first_outcome.total_rows == 5
    assert first_outcome.accepted_rows == 4
    assert first_outcome.rejected_rows == 1
    assert first_outcome.is_duplicate is False

    assert duplicate_outcome.is_duplicate is True
    assert duplicate_outcome.batch_id == first_outcome.batch_id
    assert duplicate_outcome.file_sha256 == first_outcome.file_sha256

    batch = ImportBatchRepository.find_by_sha256(
        db_connection,
        first_outcome.file_sha256,
    )
    assert batch is not None
    assert batch.total_rows == batch.accepted_rows + batch.rejected_rows
    assert batch.accepted_rows == 4
    assert batch.rejected_rows == 1

    accepted = CampaignRepository.list_by_batch(
        db_connection,
        first_outcome.batch_id,
    )
    rejected = RejectionRepository.list_by_batch(
        db_connection,
        first_outcome.batch_id,
    )
    assert len(accepted) == 4
    assert len(rejected) == 1
    assert rejected[0].row_number == 6
    assert "date must use YYYY-MM-DD format." in rejected[0].errors
    assert "spend cannot be negative." in rejected[0].errors

    report_start = date(2026, 12, 1)
    report_end = date(2026, 12, 3)
    report = generate_campaign_report(
        db_connection,
        report_start,
        report_end,
    )

    overall = report.overall_summary
    assert overall.campaign_count == 3
    assert overall.total_spend == Decimal("150.00")
    assert overall.total_impressions == 3000
    assert overall.total_clicks == 300
    assert overall.total_leads == 30
    assert overall.ctr_percent == Decimal("10")
    assert overall.cpc == Decimal("0.5")
    assert overall.cpl == Decimal("5")

    {item.campaign: item.summary for item in report.campaigns}