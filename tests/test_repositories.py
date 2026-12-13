
from datetime import date
from decimal import Decimal
from hashlib import sha256

import pytest
from psycopg import Connection

from marketing_reporting.csv_importer import (
    CampaignRecord,
    RejectedRow,
)
from marketing_reporting.repositories import (
    CampaignRepository,
    ImportBatch,
    ImportBatchRepository,
    RejectionRepository,
)


def create_batch(
    conn: Connection,
    file_sha256: str,
    *,
    total_rows: int = 3,
    accepted_rows: int = 2,
    rejected_rows: int = 1,
) -> int:
    batch_id = ImportBatchRepository.create(
        conn,
        file_sha256=file_sha256,
        source_filename="campaigns.csv",
        total_rows=total_rows,
        accepted_rows=accepted_rows,
        rejected_rows=rejected_rows,
    )

    assert batch_id is not None
    return batch_id


def test_creates_and_retrieves_import_batch(
    db_connection: Connection,
) -> None:
    file_hash = sha256(b"repository-batch-test").hexdigest()

    batch_id = create_batch(db_connection, file_hash)

    result = ImportBatchRepository.find_by_sha256(
        db_connection,
        file_hash,
    )

    assert result == ImportBatch(
        id=batch_id,
        file_sha256=file_hash,
        source_filename="campaigns.csv",
        total_rows=3,
        accepted_rows=2,
        rejected_rows=1,
    )


def test_prevents_duplicate_import_batch(
    db_connection: Connection,
) -> None:
    file_hash = sha256(b"duplicate-batch-test").hexdigest()

    first_id = create_batch(db_connection, file_hash)

    duplicate_id = ImportBatchRepository.create(
        db_connection,
        file_sha256=file_hash,
        source_filename="campaigns-copy.csv",
        total_rows=3,
        accepted_rows=2,
        rejected_rows=1,
    )

    assert duplicate_id is None

    existing = ImportBatchRepository.find_by_sha256(
        db_connection,
        file_hash,
    )

    assert existing is not None
    assert existing.id == first_id
    assert existing.source_filename == "campaigns.csv"


def test_inserts_and_retrieves_campaign_records(
    db_connection: Connection,
) -> None:
    file_hash = sha256(b"campaign-record-test").hexdigest()

    batch_id = create_batch(
        db_connection,
        file_hash,
        total_rows=2,
        accepted_rows=2,
        rejected_rows=0,
    )

    records = (
        CampaignRecord(
            date=date(2026, 12, 1),
            campaign="Winter Campaign",
            spend=Decimal("125.50"),
            impressions=5000,
            clicks=250,
            leads=35,
            source_row_number=2,
        ),
        CampaignRecord(
            date=date(2026, 12, 2),
            campaign="Holiday Campaign",
            spend=Decimal("200.00"),
            impressions=8000,
            clicks=400,
            leads=60,
            source_row_number=3,
        ),
    )

    inserted_count = CampaignRepository.insert_many(
        db_connection,
        batch_id,
        records,
    )

    retrieved_records = CampaignRepository.list_by_batch(
        db_connection,
        batch_id,
    )

    assert inserted_count == 2
    assert retrieved_records == records


def test_empty_campaign_records_return_zero(
    db_connection: Connection,
) -> None:
    batch_id = create_batch(
        db_connection,
        sha256(b"empty-campaign-test").hexdigest(),
        total_rows=0,
        accepted_rows=0,
        rejected_rows=0,
    )

    result = CampaignRepository.insert_many(
        db_connection,
        batch_id,
        (),
    )

    assert result == 0

    assert CampaignRepository.list_by_batch(
        db_connection,
        batch_id,
    ) == ()


def test_rejects_campaign_without_source_row_number(
    db_connection: Connection,
) -> None:
    batch_id = create_batch(
        db_connection,
        sha256(b"missing-source-row-test").hexdigest(),
        total_rows=0,
        accepted_rows=0,
        rejected_rows=0,
    )

    record = CampaignRecord(
        date=date(2026, 12, 1),
        campaign="Test Campaign",
        spend=Decimal("100.00"),
        impressions=1000,
        clicks=100,
        leads=10,
    )

    with pytest.raises(
        ValueError,
        match="source_row_number",
    ):
        CampaignRepository.insert_many(
            db_connection,
            batch_id,
            (record,),
        )


def test_inserts_and_retrieves_rejected_rows(
    db_connection: Connection,
) -> None:
    batch_id = create_batch(
        db_connection,
        sha256(b"rejected-row-test").hexdigest(),
        total_rows=1,
        accepted_rows=0,
        rejected_rows=1,
    )

    rejected_rows = (
        RejectedRow(
            row_number=3,
            values={
                "date": "invalid-date",
                "campaign": "Invalid Campaign",
                "spend": "-100",
                "impressions": "1000",
                "clicks": "100",
                "leads": "10",
            },
            errors=(
                "date must use YYYY-MM-DD format.",
                "spend cannot be negative.",
            ),
        ),
    )

    inserted_count = RejectionRepository.insert_many(
        db_connection,
        batch_id,
        rejected_rows,
    )

    retrieved_rows = RejectionRepository.list_by_batch(
        db_connection,
        batch_id,
    )

    assert inserted_count == 1
    assert retrieved_rows == rejected_rows


def test_empty_rejected_rows_return_zero(
    db_connection: Connection,
) -> None:
    batch_id = create_batch(
        db_connection,
        sha256(b"empty-rejection-test").hexdigest(),
        total_rows=0,
        accepted_rows=0,
        rejected_rows=0,
    )

    result = RejectionRepository.insert_many(
        db_connection,
        batch_id,
        (),
    )

    assert result == 0

    assert RejectionRepository.list_by_batch(
        db_connection,
        batch_id,
    ) == ()


def test_lists_campaign_records_across_batches_for_date_range(
    db_connection: Connection,
) -> None:
    first_batch = create_batch(
        db_connection,
        sha256(b"reporting-range-batch-one").hexdigest(),
        total_rows=2,
        accepted_rows=2,
        rejected_rows=0,
    )

    second_batch = create_batch(
        db_connection,
        sha256(b"reporting-range-batch-two").hexdigest(),
        total_rows=1,
        accepted_rows=1,
        rejected_rows=0,
    )

    early_record = CampaignRecord(
        date=date(2026, 12, 1),
        campaign="Alpha",
        spend=Decimal("10.00"),
        impressions=100,
        clicks=10,
        leads=1,
        source_row_number=2,
    )

    first_expected = CampaignRecord(
        date=date(2026, 12, 2),
        campaign="Beta",
        spend=Decimal("20.00"),
        impressions=200,
        clicks=20,
        leads=2,
        source_row_number=3,
    )

    second_expected = CampaignRecord(
        date=date(2026, 12, 3),
        campaign="Gamma",
        spend=Decimal("30.00"),
        impressions=300,
        clicks=30,
        leads=3,
        source_row_number=2,
    )

    CampaignRepository.insert_many(
        db_connection,
        first_batch,
        (early_record, first_expected),
    )

    CampaignRepository.insert_many(
        db_connection,
        second_batch,
        (second_expected,),
    )

    result = CampaignRepository.list_by_date_range(
        db_connection,
        date(2026, 12, 2),
        date(2026, 12, 3),
    )

    assert result == (first_expected, second_expected)


def test_rejects_invalid_reporting_date_range(
    db_connection: Connection,
) -> None:
    with pytest.raises(
        ValueError,
        match="start_date cannot be after end_date",
    ):
        CampaignRepository.list_by_date_range(
            db_connection,
            date(2026, 12, 31),
            date(2026, 12, 1),
        )
