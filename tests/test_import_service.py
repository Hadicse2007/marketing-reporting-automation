
import logging
from datetime import date
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

import marketing_reporting.import_service as import_service
from marketing_reporting.csv_importer import (
    CampaignRecord,
    ImportResult,
    RejectedRow,
)


class FakeConnection:
    """Simulate transaction commit and rollback."""

    def __init__(self) -> None:
        self.exit_exception = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.exit_exception = exc_type
        return False


def create_import_result(source: Path) -> ImportResult:
    valid_record = CampaignRecord(
        date=date(2026, 12, 1),
        campaign="Winter Campaign",
        spend=Decimal("100.50"),
        impressions=1000,
        clicks=100,
        leads=20,
        source_row_number=2,
    )

    rejected_row = RejectedRow(
        row_number=3,
        values={
            "date": "invalid-date",
            "campaign": "Invalid Campaign",
            "spend": "-50",
            "impressions": "500",
            "clicks": "50",
            "leads": "10",
        },
        errors=(
            "date must use YYYY-MM-DD format.",
            "spend cannot be negative.",
        ),
    )

    return ImportResult(
        source=source,
        total_rows=2,
        valid_records=(valid_record,),
        rejected_rows=(rejected_row,),
    )


def test_successful_import_persists_all_rows(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    source = tmp_path / "campaigns.csv"
    source.write_text("sample", encoding="utf-8")

    result = create_import_result(source)
    connection = FakeConnection()

    monkeypatch.setattr(
        import_service,
        "read_campaign_csv",
        lambda path: result,
    )

    monkeypatch.setattr(
        import_service.ImportBatchRepository,
        "create",
        staticmethod(lambda conn, **kwargs: 101),
    )

    monkeypatch.setattr(
        import_service.CampaignRepository,
        "insert_many",
        staticmethod(lambda conn, batch_id, records: len(records)),
    )

    monkeypatch.setattr(
        import_service.RejectionRepository,
        "insert_many",
        staticmethod(lambda conn, batch_id, rows: len(rows)),
    )

    service = import_service.CampaignImportService(
        connection_factory=lambda: connection,
    )

    caplog.set_level(
    logging.INFO,
    logger=import_service.logger.name,
    )
    outcome = service.import_file(source)

    assert outcome.batch_id == 101
    assert outcome.file_sha256 == sha256(b"sample").hexdigest()
    assert outcome.total_rows == 2
    assert outcome.accepted_rows == 1
    assert outcome.rejected_rows == 1
    assert outcome.is_duplicate is False

    assert connection.exit_exception is None
    assert "Starting campaign CSV import" in caplog.text
    assert "Campaign CSV validated" in caplog.text
    assert "Campaign CSV import completed" in caplog.text
    assert "accepted_rows=1" in caplog.text
    assert "rejected_rows=1" in caplog.text


def test_duplicate_import_does_not_insert_records(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    source = tmp_path / "duplicate.csv"
    source.write_text("duplicate", encoding="utf-8")

    result = create_import_result(source)

    monkeypatch.setattr(
        import_service,
        "read_campaign_csv",
        lambda path: result,
    )

    monkeypatch.setattr(
        import_service.ImportBatchRepository,
        "create",
        staticmethod(lambda conn, **kwargs: None),
    )

    existing_batch = SimpleNamespace(
        id=55,
        file_sha256=sha256(b"duplicate").hexdigest(),
        source_filename="original.csv",
        total_rows=2,
        accepted_rows=1,
        rejected_rows=1,
    )

    monkeypatch.setattr(
        import_service.ImportBatchRepository,
        "find_by_sha256",
        staticmethod(lambda conn, file_hash: existing_batch),
    )

    monkeypatch.setattr(
        import_service.CampaignRepository,
        "insert_many",
        staticmethod(
            lambda *args: pytest.fail(
                "Duplicate import must not insert campaigns."
            )
        ),
    )

    monkeypatch.setattr(
        import_service.RejectionRepository,
        "insert_many",
        staticmethod(
            lambda *args: pytest.fail(
                "Duplicate import must not insert rejections."
            )
        ),
    )

    service = import_service.CampaignImportService(
        connection_factory=FakeConnection,
    )

    caplog.set_level(
    logging.WARNING,
    logger=import_service.logger.name,
    )
    outcome = service.import_file(source)

    assert outcome.batch_id == 55
    assert outcome.source_filename == "original.csv"
    assert outcome.is_duplicate is True
    assert "Duplicate campaign CSV import skipped" in caplog.text
    assert "batch_id=55" in caplog.text


def test_rejects_unreconciled_row_counts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    source = tmp_path / "invalid-counts.csv"

    valid_record = CampaignRecord(
        date=date(2026, 12, 1),
        campaign="Test Campaign",
        spend=Decimal("100"),
        impressions=1000,
        clicks=100,
        leads=10,
        source_row_number=2,
    )

    result = ImportResult(
        source=source,
        total_rows=3,
        valid_records=(valid_record,),
        rejected_rows=(),
    )

    monkeypatch.setattr(
        import_service,
        "read_campaign_csv",
        lambda path: result,
    )

    def unexpected_connection():
        pytest.fail(
            "Database must not be accessed when row counts mismatch."
        )

    service = import_service.CampaignImportService(
        connection_factory=unexpected_connection,
    )

    caplog.set_level(
    logging.ERROR,
    logger=import_service.logger.name,
    )
    with pytest.raises(
        ValueError,
        match="do not reconcile",
    ):
        service.import_file(source)

    assert "do not reconcile" in caplog.text
    assert "total_rows=3" in caplog.text


def test_rolls_back_when_rejection_insert_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    source = tmp_path / "rollback.csv"
    source.write_text("rollback", encoding="utf-8")

    result = create_import_result(source)
    connection = FakeConnection()

    monkeypatch.setattr(
        import_service,
        "read_campaign_csv",
        lambda path: result,
    )

    monkeypatch.setattr(
        import_service.ImportBatchRepository,
        "create",
        staticmethod(lambda conn, **kwargs: 101),
    )

    monkeypatch.setattr(
        import_service.CampaignRepository,
        "insert_many",
        staticmethod(lambda conn, batch_id, records: len(records)),
    )

    def fail_rejection_insert(conn, batch_id, rows):
        raise RuntimeError("Simulated database failure")

    monkeypatch.setattr(
        import_service.RejectionRepository,
        "insert_many",
        staticmethod(fail_rejection_insert),
    )

    service = import_service.CampaignImportService(
        connection_factory=lambda: connection,
    )

    caplog.set_level(
    logging.ERROR,
    logger=import_service.logger.name,
    )
    with pytest.raises(
        RuntimeError,
        match="Simulated database failure",
    ):
        service.import_file(source)

    assert connection.exit_exception is RuntimeError
    assert connection.exit_exception is RuntimeError

    assert "Campaign database import failed" in caplog.text
    assert "transaction rolled back" in caplog.text
    assert "Simulated database failure" in caplog.text
