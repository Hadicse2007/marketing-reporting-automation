
from __future__ import annotations

import hashlib
from typing import Any

import pytest
from psycopg import Connection

import marketing_reporting.import_service as import_service
from marketing_reporting.repositories import (
    CampaignRepository,
    ImportBatchRepository,
    RejectionRepository,
)

CSV_CONTENT = (
    "date,campaign,spend,impressions,clicks,leads\n"
    "2026-12-01,Winter Campaign,125.50,5000,250,35\n"
    "invalid-date,Invalid Campaign,-10,1000,50,5\n"
)


class SavepointConnection:
    """Provide a nested transaction without closing the test connection."""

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


def create_campaign_csv(tmp_path) -> object:
    """Create a CSV containing one valid and one invalid row."""

    source = tmp_path / "campaigns.csv"
    source.write_text(CSV_CONTENT, encoding="utf-8")

    return source


def create_service(
    db_connection: Connection,
) -> import_service.CampaignImportService:
    """Build the service using the isolated test connection."""

    return import_service.CampaignImportService(
        connection_factory=lambda: SavepointConnection(
            db_connection
        ),
    )


def test_import_persists_accepted_and_rejected_rows(
    db_connection: Connection,
    tmp_path,
) -> None:
    source = create_campaign_csv(tmp_path)

    service = create_service(db_connection)

    outcome = service.import_file(source)

    expected_hash = hashlib.sha256(
        source.read_bytes()
    ).hexdigest()

    assert outcome.file_sha256 == expected_hash
    assert outcome.source_filename == "campaigns.csv"
    assert outcome.total_rows == 2
    assert outcome.accepted_rows == 1
    assert outcome.rejected_rows == 1
    assert outcome.is_duplicate is False

    batch = ImportBatchRepository.find_by_sha256(
        db_connection,
        expected_hash,
    )

    assert batch is not None
    assert batch.id == outcome.batch_id
    assert batch.total_rows == 2
    assert batch.accepted_rows == 1
    assert batch.rejected_rows == 1

    campaigns = CampaignRepository.list_by_batch(
        db_connection,
        outcome.batch_id,
    )

    assert len(campaigns) == 1
    assert campaigns[0].campaign == "Winter Campaign"
    assert campaigns[0].source_row_number == 2

    rejections = RejectionRepository.list_by_batch(
        db_connection,
        outcome.batch_id,
    )

    assert len(rejections) == 1
    assert rejections[0].row_number == 3

    assert (
        "date must use YYYY-MM-DD format."
        in rejections[0].errors
    )

    assert "spend cannot be negative." in rejections[0].errors


def test_import_is_idempotent_for_identical_file_content(
    db_connection: Connection,
    tmp_path,
) -> None:
    first_source = create_campaign_csv(tmp_path)

    second_source = tmp_path / "renamed_campaigns.csv"
    second_source.write_bytes(first_source.read_bytes())

    service = create_service(db_connection)

    first_outcome = service.import_file(first_source)
    second_outcome = service.import_file(second_source)

    assert first_outcome.is_duplicate is False
    assert second_outcome.is_duplicate is True

    assert first_outcome.batch_id == second_outcome.batch_id

    assert (
        second_outcome.file_sha256
        == first_outcome.file_sha256
    )

    assert second_outcome.source_filename == "campaigns.csv"

    batch_count = db_connection.execute(
        """
        SELECT COUNT(*)
        FROM campaign_import_batches
        WHERE file_sha256 = %s
        """,
        (first_outcome.file_sha256,),
    ).fetchone()[0]

    assert batch_count == 1

    campaigns = CampaignRepository.list_by_batch(
        db_connection,
        first_outcome.batch_id,
    )

    rejections = RejectionRepository.list_by_batch(
        db_connection,
        first_outcome.batch_id,
    )

    assert len(campaigns) == 1
    assert len(rejections) == 1


def test_database_failure_rolls_back_entire_import(
    db_connection: Connection,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = create_campaign_csv(tmp_path)

    expected_hash = hashlib.sha256(
        source.read_bytes()
    ).hexdigest()

    def fail_rejection_insert(
        conn,
        batch_id,
        rejected_rows,
    ) -> int:
        raise RuntimeError(
            "Simulated PostgreSQL persistence failure."
        )

    monkeypatch.setattr(
        import_service.RejectionRepository,
        "insert_many",
        staticmethod(fail_rejection_insert),
    )

    service = create_service(db_connection)

    with pytest.raises(
        RuntimeError,
        match="Simulated PostgreSQL persistence failure",
    ):
        service.import_file(source)

    batch = ImportBatchRepository.find_by_sha256(
        db_connection,
        expected_hash,
    )

    assert batch is None

    campaign_count = db_connection.execute(
        """
        SELECT COUNT(*)
        FROM campaign_records AS records
        JOIN campaign_import_batches AS batches
            ON batches.id = records.import_batch_id
        WHERE batches.file_sha256 = %s
        """,
        (expected_hash,),
    ).fetchone()[0]

    assert campaign_count == 0

    rejection_count = db_connection.execute(
        """
        SELECT COUNT(*)
        FROM campaign_import_rejections AS rejections
        JOIN campaign_import_batches AS batches
            ON batches.id = rejections.import_batch_id
        WHERE batches.file_sha256 = %s
        """,
        (expected_hash,),
    ).fetchone()[0]

    assert rejection_count == 0
